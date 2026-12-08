from datetime import date

import pandas as pd
import streamlit as st

from database import (
    load_activities,
    load_attendance,
    load_attendance_change_stats,
    load_attendance_changes,
    load_training_history,
)
from models import status_from_code
from views.changes_view import render_changes_overview_view
from views.fitness_view import render_fitness_charts_view
from views.injured_view import render_injured_overview_view
from views.input_views import render_advanced_editor_view, render_quick_input_view
from views.standard_view import render_standard_view

st.set_page_config(
    page_title="⚽ Opkomst Dashboard",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)


def clear_caches_and_rerun():
    st.cache_data.clear()
    st.rerun()


def main():
    try:
        activities = load_activities()
    except Exception as ex:
        st.error(f"Database Fout: Kon activiteiten niet laden.\n\n{ex}")
        st.stop()

    if not activities:
        st.error("Geen activiteiten gevonden in de database.")
        st.stop()

    sorted_dates = sorted(activities.keys())
    today = date.today()

    # Bepaal standaarddatum zoals in OpkomstApp.loadInitialData()
    if "picked_date" not in st.session_state:
        default_date = (
            today
            if today in activities
            else next((d for d in sorted_dates if d >= today), sorted_dates[-1])
        )
        st.session_state["picked_date"] = default_date

    # --- SidebarPane ---
    with st.sidebar:
        st.header("🗓️ Instellingen")
        if st.button("🔄 Data Verversen", use_container_width=True):
            clear_caches_and_rerun()

        st.divider()
        picked_date = st.date_input(
            "Kies een datum:",
            key="picked_date",
            format="DD-MM-YYYY",
        )

        # Controleer of datum een activiteit heeft; zo niet, toon dichtstbijzijnde
        if picked_date in activities:
            selected_date = picked_date
        else:
            selected_date = min(sorted_dates, key=lambda d: abs((d - picked_date).days))
            st.warning(
                f"Geen activiteit op {picked_date.strftime('%d-%m-%Y')}.\n\n"
                f"Dichtstbijzijnde activiteit getoond: **{selected_date.strftime('%d-%m-%Y')}**"
            )

        st.divider()
        mode = st.radio(
            "Weergave:",
            options=[
                "Standaard",
                "Ongefilterd",
                "✏️ Snel Invoeren (per Groep)",
                "⚙️ Geavanceerd Bewerken",
                "📊 Fitheidsgrafieken",
                "🏥 Geblesseerden Overzicht",
                "📝 Wijzigingen Overzicht",
            ],
        )

    # --- Data ophalen voor geselecteerde datum ---
    try:
        current_players = load_attendance(selected_date)
    except Exception as ex:
        st.error(f"Database Fout: Kon opkomst niet laden: {ex}")
        st.stop()

    # --- Header ---
    match_type = activities[selected_date]
    is_past = selected_date < today
    type_text = "Training (T)" if match_type == "T" else "Wedstrijd (W)"
    context_text = "Aanwezigheid (Werkelijk)" if is_past else "Verwachte Opkomst"

    st.title(f"⚽ Opkomst voor {selected_date.strftime('%d-%m-%Y')} — {type_text}")
    st.caption(f"Status context: {context_text}")
    st.divider()

    # --- Hoofdscherm (renderCurrentView) ---
    if mode == "✏️ Snel Invoeren (per Groep)":
        render_quick_input_view(current_players, selected_date, clear_caches_and_rerun)

    elif mode == "⚙️ Geavanceerd Bewerken":
        render_advanced_editor_view(current_players, selected_date, clear_caches_and_rerun)

    elif mode == "Ongefilterd":
        render_standard_view(current_players, selected_date, match_type) if False else None
        from views.standard_view import render_unfiltered_view
        render_unfiltered_view(current_players)

    elif mode == "📊 Fitheidsgrafieken":
        try:
            history = load_training_history(selected_date)
            render_fitness_charts_view(history, selected_date)
        except Exception as ex:
            st.error(f"Database Fout: Kon trainingshistorie niet laden: {ex}")

    elif mode == "🏥 Geblesseerden Overzicht":
        try:
            history = load_training_history(selected_date)
            render_injured_overview_view(history, selected_date)
        except Exception as ex:
            st.error(f"Database Fout: Kon trainingshistorie niet laden: {ex}")

    elif mode == "📝 Wijzigingen Overzicht":
        try:
            changes = load_attendance_changes()
            stats = load_attendance_change_stats()
            render_changes_overview_view(changes, stats, selected_date)
        except Exception as ex:
            st.error(f"Database Fout: Kon wijzigingen niet laden: {ex}")

    else:
        render_standard_view(current_players, selected_date, match_type)

    # --- BottomOverviewPane ---
    st.divider()
    with st.expander("Bekijk volledige statuslijst van alle spelers op deze datum", expanded=False):
        bottom_df = pd.DataFrame(
            [
                {
                    "ID": p["id"],
                    "Voornaam": p["first_name"],
                    "Groep": p["group_id"],
                    "Status": status_from_code(p["status_code"]).label,
                }
                for p in current_players
            ]
        )
        st.dataframe(bottom_df, hide_index=True, use_container_width=True)


if __name__ == "__main__":
    main()
