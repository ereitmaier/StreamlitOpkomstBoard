from collections import defaultdict
from datetime import date
from typing import Dict, List

import streamlit as st

from models import status_from_code


def _format_player_display_name(p: Dict) -> str:
    if p["status_code"] == "S1 / S2":
        return f"{p['first_name']} *"
    return p["first_name"]


def _filter_by_codes(players: List[Dict], *codes: str) -> List[Dict]:
    code_set = set(codes)
    filtered = [p for p in players if p["status_code"] in code_set]
    return sorted(filtered, key=lambda p: p["first_name"].lower())


def render_standard_view(players: List[Dict], selected_date: date, match_type: str):
    is_past = selected_date < date.today()
    dt_str = selected_date.strftime("%d-%m-%Y")

    if match_type == "T":
        target_code = "X" if is_past else "B"
        title = "Aanwezige Spelers ('X')" if is_past else "Bevestigde Spelers ('B')"
        filtered = [p for p in players if p["status_code"] == target_code]

        st.subheader(f"📋 {title} — {len(filtered)}")
        if not filtered:
            st.info(f"Geen spelers met status '{target_code}' voor deze training.")
            return

        by_group: Dict[int, List[Dict]] = defaultdict(list)
        for p in filtered:
            by_group[p["group_id"]].append(p)

        cols = st.columns(max(1, len(by_group)))
        for idx, grp_id in enumerate(sorted(by_group.keys())):
            grp_list = by_group[grp_id]
            with cols[idx]:
                st.markdown(f"**Groep {grp_id} - {len(grp_list)}**")
                for p in grp_list:
                    st.markdown(f"• {p['first_name']}")
    else:
        s1 = _filter_by_codes(players, "S1", "S1 / S2")
        s2 = _filter_by_codes(players, "S2", "S1 / S2")
        b = _filter_by_codes(players, "B")

        unique_total = sum(1 for p in players if p["status_code"] in {"S1", "S2", "S1 / S2", "B"})
        st.subheader(f"📋 Geselecteerde / Bevestigde Spelers — {unique_total}")

        with st.expander("📋 WhatsApp Selectieteksten (Vr1 & Vr2)", expanded=False):
            c_wa1, c_wa2 = st.columns(2)
            with c_wa1:
                vr1_header = f"*Selectie Vr1 ({dt_str}) - {len(s1)} speelsters*"
                vr1_lines = "\n".join(f"• {_format_player_display_name(p)}" for p in s1)
                st.caption("🔵 Selectie Vr1 (klik rechtsboven in het vak om te kopiëren)")
                st.code(f"{vr1_header}\n{vr1_lines}" if s1 else "Geen selectie Vr1", language=None)
            with c_wa2:
                vr2_header = f"*Selectie Vr2 ({dt_str}) - {len(s2)} speelsters*"
                vr2_lines = "\n".join(f"• {_format_player_display_name(p)}" for p in s2)
                st.caption("🟡 Selectie Vr2 (klik rechtsboven in het vak om te kopiëren)")
                st.code(f"{vr2_header}\n{vr2_lines}" if s2 else "Geen selectie Vr2", language=None)

        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown(f"#### 🔵 Vr1 (S1) - {len(s1)}")
            if not s1:
                st.caption("Geen spelers geselecteerd voor Vr1")
            else:
                for p in s1:
                    st.markdown(f"• {_format_player_display_name(p)}")

        with col2:
            st.markdown(f"#### 🟡 Vr2 (S2) - {len(s2)}")
            if not s2:
                st.caption("Geen spelers geselecteerd voor Vr2")
            else:
                for p in s2:
                    st.markdown(f"• {_format_player_display_name(p)}")

        with col3:
            st.markdown(f"#### 🟢 Bevestigd (B) - {len(b)}")
            if not b:
                st.caption("Geen spelers met status 'B'")
            else:
                by_group_b: Dict[int, List[Dict]] = defaultdict(list)
                for p in b:
                    by_group_b[p["group_id"]].append(p)
                for grp_id in sorted(by_group_b.keys()):
                    grp_list = by_group_b[grp_id]
                    st.markdown(f"**Groep {grp_id} ({len(grp_list)})**")
                    for p in grp_list:
                        st.markdown(f"• {p['first_name']}")


def render_unfiltered_view(players: List[Dict]):
    by_group: Dict[int, List[Dict]] = defaultdict(list)
    for p in players:
        by_group[p["group_id"]].append(p)

    # Bouw WhatsApp-tekst op zoals in UnfilteredView.java
    wa_lines: List[str] = []
    for grp_id in sorted(by_group.keys()):
        grp_players = by_group[grp_id]
        wa_lines.append(f"📌 *Groep {grp_id}* — Totaal: {len(grp_players)}")
        by_status = defaultdict(list)
        for p in grp_players:
            by_status[status_from_code(p["status_code"])].append(p)
        for st_opt in sorted(by_status.keys(), key=lambda o: o.sort_order):
            st_players = by_status[st_opt]
            wa_lines.append(f"  {st_opt.label} - {len(st_players)}")
            for p in st_players:
                wa_lines.append(f"    • {p['first_name']}")
        wa_lines.append("")

    with st.expander("📋 Kopieer overzicht voor WhatsApp / klembord", expanded=False):
        st.code("\n".join(wa_lines).strip(), language=None)

    cols = st.columns(max(1, len(by_group)))
    for idx, grp_id in enumerate(sorted(by_group.keys())):
        grp_players = by_group[grp_id]
        with cols[idx]:
            st.subheader(f"📌 Groep {grp_id} — Totaal: {len(grp_players)}")
            by_status = defaultdict(list)
            for p in grp_players:
                by_status[status_from_code(p["status_code"])].append(p)

            for st_opt in sorted(by_status.keys(), key=lambda o: o.sort_order):
                st_players = by_status[st_opt]
                st.markdown(f"**{st_opt.label} - {len(st_players)}**")
                for p in st_players:
                    st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;• {p['first_name']}")
