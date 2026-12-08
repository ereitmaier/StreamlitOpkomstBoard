from collections import defaultdict
from datetime import date
from typing import Dict, List

import pandas as pd
import streamlit as st

from database import save_attendance
from models import LABEL_TO_CODE, STATUS_OPTIONS, status_from_code


def render_quick_input_view(players: List[Dict], selected_date: date, on_saved_callback):
    by_group: Dict[int, List[Dict]] = defaultdict(list)
    for p in players:
        by_group[p["group_id"]].append(p)

    sorted_groups = sorted(by_group.keys())
    if not sorted_groups:
        st.warning("Geen speelsters gevonden.")
        return

    option_labels = [opt.label for opt in STATUS_OPTIONS]
    tabs = st.tabs([f"📌 Groep {grp_id} ({len(by_group[grp_id])})" for grp_id in sorted_groups])

    updated_selections: Dict[int, str] = {}

    for tab, grp_id in zip(tabs, sorted_groups):
        with tab:
            grp_players = by_group[grp_id]
            for i in range(0, len(grp_players), 2):
                cols = st.columns([1.2, 2.2, 0.3, 1.2, 2.2])
                # Linker speelster
                p1 = grp_players[i]
                cur_label_1 = status_from_code(p1["status_code"]).label
                cols[0].markdown(f"<div style='padding-top: 8px; font-weight: bold;'>{p1['first_name']}</div>", unsafe_allow_html=True)
                chosen_1 = cols[1].selectbox(
                    label=p1["first_name"],
                    options=option_labels,
                    index=option_labels.index(cur_label_1),
                    key=f"quick_{selected_date}_{p1['id']}",
                    label_visibility="collapsed",
                )
                updated_selections[p1["id"]] = LABEL_TO_CODE[chosen_1]

                # Rechter speelster (indien aanwezig)
                if i + 1 < len(grp_players):
                    p2 = grp_players[i + 1]
                    cur_label_2 = status_from_code(p2["status_code"]).label
                    cols[3].markdown(f"<div style='padding-top: 8px; font-weight: bold;'>{p2['first_name']}</div>", unsafe_allow_html=True)
                    chosen_2 = cols[4].selectbox(
                        label=p2["first_name"],
                        options=option_labels,
                        index=option_labels.index(cur_label_2),
                        key=f"quick_{selected_date}_{p2['id']}",
                        label_visibility="collapsed",
                    )
                    updated_selections[p2["id"]] = LABEL_TO_CODE[chosen_2]

    st.divider()
    reason = st.text_input(
        "Optionele reden bij statuswijzigingen (wordt opgeslagen in audit-log):",
        key=f"quick_reason_{selected_date}",
        placeholder="Bijv. afgemeld via WhatsApp i.v.m. werk",
    )

    if st.button("💾 Opslaan", type="primary", key=f"save_quick_{selected_date}"):
        payload = [
            {**p, "status_code": updated_selections.get(p["id"], p["status_code"])}
            for p in players
        ]
        try:
            count = save_attendance(selected_date, payload, reason=reason)
            st.success(f"✅ Opkomst succesvol opgeslagen! ({count} nieuwe/gewijzigde regel(s))")
            on_saved_callback()
        except Exception as ex:
            st.error(f"Fout bij opslaan: {ex}")


def render_advanced_editor_view(players: List[Dict], selected_date: date, on_saved_callback):
    st.caption("Klik op een statuscel in de tabel om deze aan te passen.")

    option_labels = [opt.label for opt in STATUS_OPTIONS]
    df = pd.DataFrame(
        [
            {
                "id": p["id"],
                "Speelster": p["first_name"],
                "Groep": f"Groep {p['group_id']}",
                "Status": status_from_code(p["status_code"]).label,
            }
            for p in players
        ]
    )

    edited_df = st.data_editor(
        df,
        column_config={
            "id": None,  # Verborgen kolom voor mapping
            "Speelster": st.column_config.TextColumn("Speelster", disabled=True),
            "Groep": st.column_config.TextColumn("Groep", disabled=True),
            "Status": st.column_config.SelectboxColumn(
                "Status (Klik om te wijzigen)",
                options=option_labels,
                required=True,
                width="large",
            ),
        },
        hide_index=True,
        use_container_width=True,
        height=min(650, 45 + len(df) * 35),
        key=f"adv_editor_{selected_date}",
    )

    reason = st.text_input(
        "Optionele reden bij statuswijzigingen:",
        key=f"adv_reason_{selected_date}",
        placeholder="Bijv. last-minute ziek gemeld",
    )

    if st.button("💾 Opslaan", type="primary", key=f"save_adv_{selected_date}"):
        code_by_id = {
            int(row["id"]): LABEL_TO_CODE[row["Status"]]
            for _, row in edited_df.iterrows()
        }
        payload = [
            {**p, "status_code": code_by_id.get(p["id"], p["status_code"])}
            for p in players
        ]
        try:
            count = save_attendance(selected_date, payload, reason=reason)
            st.success(f"✅ Opkomst succesvol opgeslagen! ({count} nieuwe/gewijzigde regel(s))")
            on_saved_callback()
        except Exception as ex:
            st.error(f"Fout bij opslaan: {ex}")
