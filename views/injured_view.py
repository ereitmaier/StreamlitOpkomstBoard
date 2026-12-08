from datetime import date

import pandas as pd
import streamlit as st

from calculators import calculate_injuries
from database import TrainingHistoryData


def render_injured_overview_view(history_data: TrainingHistoryData, up_to_date: date):
    dt_str = up_to_date.strftime("%d-%m-%Y")

    if not history_data or not history_data.training_dates:
        st.info(f"Geen trainingshistorie beschikbaar tot en met {dt_str}.")
        return

    c1, c2 = st.columns([1, 2.5])
    min_streak = c1.number_input("Min. reeks 'G':", min_value=1, max_value=20, value=2, step=1)
    view_mode = c2.radio(
        "Weergave:",
        options=["Overzicht", "Detail (opkomst vóór blessure + reeks)"],
        horizontal=True,
    )
    is_detail = view_mode.startswith("Detail")

    dates = history_data.training_dates
    if len(dates) < min_streak:
        st.warning(f"Te weinig trainingen ({len(dates)}) om een reeks van {min_streak} te controleren.")
        return

    first_checked = dates[-min_streak].strftime("%d-%m-%Y")
    last_checked = dates[-1].strftime("%d-%m-%Y")
    st.caption(f"Peildatum t/m {dt_str}  •  Gecontroleerde reeks ({min_streak} trainingen): {first_checked} t/m {last_checked}")

    grouped = calculate_injuries(history_data, int(min_streak))

    # WhatsApp tekst opbouwen
    wa_lines = [
        f"🏥 *Langdurig geblesseerden (≥ {min_streak}× 'G' achtereen)*",
        f"_Peildatum: {dt_str}_",
        "",
    ]
    if not grouped:
        wa_lines.append("Geen langdurig geblesseerde speelsters.")
    else:
        for grp_id, players in grouped.items():
            wa_lines.append(f"📌 *Groep {grp_id}* ({len(players)})")
            for p in players:
                line = f"• *{p.first_name}* — {p.streak_g}× 'G' (sinds {p.since_date.strftime('%d-%m-%Y')})"
                if is_detail:
                    line += (
                        f" | Opkomst vóór: *{p.attendance_before_text}* ({p.attendance_before_pct_text})"
                        f" | `{p.raw_last_8}`"
                    )
                wa_lines.append(line)
            wa_lines.append("")

    with st.expander("📋 Kopieer voor WhatsApp", expanded=False):
        st.code("\n".join(wa_lines).strip(), language=None)

    if not grouped:
        st.success(f"✅ Geen speelsters gevonden met {min_streak} of meer opeenvolgende trainingen status 'G'.")
        return

    for grp_id, players in grouped.items():
        st.subheader(f"🏥 Groep {grp_id} — {len(players)} geblesseerde speelster(s)")
        rows = []
        for p in players:
            row = {
                "Speelster": p.first_name,
                "Reeks 'G'": p.streak_g,
                "Geblesseerd sinds": p.since_date.strftime("%d-%m-%Y"),
            }
            if is_detail:
                row["Opkomst vóór blessure"] = p.attendance_before_text
                row["Opkomst % vóór"] = p.attendance_before_pct_text
                row["Laatste 8 trainingen"] = p.raw_last_8
            row["Totaal 'G' (Seizoen)"] = p.total_g
            rows.append(row)

        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
