from collections import defaultdict
from datetime import date
from typing import List

import pandas as pd
import streamlit as st

from database import AttendanceChange, AttendanceChangeStat


def _format_hours(hours: float) -> str:
    if hours < 24.0:
        return f"{hours:.1f} uur"
    days = hours / 24.0
    return f"{days:.1f} dgn ({hours:.0f} u)"


def render_changes_overview_view(
    all_changes: List[AttendanceChange],
    change_stats: List[AttendanceChangeStat],
    selected_date: date,
):
    dt_str = selected_date.strftime("%d-%m-%Y")

    c1, c2 = st.columns([2.2, 1.3])
    scope = c1.radio(
        "Weergave:",
        options=[f"Alleen {dt_str}", "Alle datums", "📊 Statistieken per speelster"],
        horizontal=True,
    )
    query = c2.text_input("Filter:", placeholder="Zoek speelster of reden...").strip().lower()

    if scope == "📊 Statistieken per speelster":
        filtered_stats = [
            s for s in change_stats
            if not query or query in s.first_name.lower()
        ]
        st.caption(f"Totaaloverzicht wijzigingsgedrag per speelster  •  {len(filtered_stats)} speelster(s) met wijzigingen")

        # WhatsApp export
        wa_lines = ["📊 *Statistieken opkomstwijzigingen*", ""]
        if not filtered_stats:
            wa_lines.append("Geen statistieken beschikbaar.")
        else:
            by_grp = defaultdict(list)
            for s in filtered_stats:
                by_grp[s.group_id].append(s)
            for grp_id in sorted(by_grp.keys()):
                wa_lines.append(f"📌 *Groep {grp_id}*")
                for s in by_grp[grp_id]:
                    wa_lines.append(
                        f"• *{s.first_name}* — {s.total_changes}× gewijzigd (waarvan "
                        f"{s.changes_to_absent}× A/Z, {s.last_minute_24h}× <24u) | Gem. na initieel: "
                        f"{_format_hours(s.avg_hours_after_initial)}"
                    )
                wa_lines.append("")

        with st.expander("📋 Kopieer voor WhatsApp", expanded=False):
            st.code("\n".join(wa_lines).strip(), language=None)

        if not filtered_stats:
            st.success("✅ Geen wijzigingsstatistieken beschikbaar.")
            return

        by_grp = defaultdict(list)
        for s in filtered_stats:
            by_grp[s.group_id].append(s)

        for grp_id in sorted(by_grp.keys()):
            stats_list = by_grp[grp_id]
            st.subheader(f"📊 Groep {grp_id} — {len(stats_list)} speelster(s)")
            df = pd.DataFrame(
                [
                    {
                        "Speelster": s.first_name,
                        "Aantal wijzigingen": s.total_changes,
                        "Naar A / Z": s.changes_to_absent,
                        "Last-minute (< 24u)": s.last_minute_24h,
                        "Gem. tijd na initieel": _format_hours(s.avg_hours_after_initial),
                        "Max. tijd na initieel": _format_hours(s.max_hours_after_initial),
                        "Gem. tussen wijzigingen": (
                            _format_hours(s.avg_hours_between_changes)
                            if s.avg_hours_between_changes is not None
                            else "-"
                        ),
                    }
                    for s in stats_list
                ]
            )
            st.dataframe(df, hide_index=True, use_container_width=True)

    else:
        only_selected = scope.startswith("Alleen ")
        filtered_changes = [
            c for c in all_changes
            if (not only_selected or c.activity_date == selected_date)
            and (
                not query
                or query in c.first_name.lower()
                or (c.comment and query in c.comment.lower())
            )
        ]

        scope_text = f"Activiteit op {dt_str}" if only_selected else "Alle activiteiten in de database"
        st.caption(f"{scope_text}  •  Aantal last-minute wijzigingen: {len(filtered_changes)}")

        # WhatsApp export
        wa_lines = ["📝 *Last-minute wijzigingen*"]
        wa_lines.append("_Overzicht alle datums_\n" if not only_selected else f"_Activiteit: {dt_str}_\n")
        if not filtered_changes:
            wa_lines.append("Geen last-minute wijzigingen.")
        else:
            by_grp = defaultdict(list)
            for c in filtered_changes:
                by_grp[c.group_id].append(c)
            for grp_id in sorted(by_grp.keys()):
                changes = by_grp[grp_id]
                wa_lines.append(f"📌 *Groep {grp_id}* ({len(changes)})")
                for c in changes:
                    date_prefix = f"[{c.activity_date.strftime('%d-%m-%Y')}] " if not only_selected else ""
                    detail = c.comment if c.comment else f"status: {c.status}"
                    wa_lines.append(f"• *{c.first_name}* — {date_prefix}{detail}")
                wa_lines.append("")

        with st.expander("📋 Kopieer voor WhatsApp", expanded=False):
            st.code("\n".join(wa_lines).strip(), language=None)

        if not filtered_changes:
            st.success("✅ Geen last-minute wijzigingen gevonden voor deze selectie.")
            return

        by_grp = defaultdict(list)
        for c in filtered_changes:
            by_grp[c.group_id].append(c)

        for grp_id in sorted(by_grp.keys()):
            changes = by_grp[grp_id]
            st.subheader(f"📝 Groep {grp_id} — {len(changes)} wijziging(en)")
            rows = []
            for c in changes:
                row = {"Speelster": c.first_name}
                if not only_selected:
                    act_lbl = "W" if c.activity_type == "W" else "T"
                    row["Activiteit"] = f"{c.activity_date.strftime('%d-%m-%Y')} ({act_lbl})"
                row["Nieuwe status"] = c.status
                row["Wijziging & Reden"] = c.comment if c.comment else "-"
                row["Gewijzigd op"] = (
                    c.recorded_at.astimezone().strftime("%d-%m-%Y %H:%M")
                    if c.recorded_at
                    else "-"
                )
                rows.append(row)
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
