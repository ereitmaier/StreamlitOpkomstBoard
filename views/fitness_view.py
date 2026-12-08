from datetime import date
from typing import List

import plotly.graph_objects as go
import streamlit as st

from calculators import GroupFitnessReport, calculate_fitness
from database import TrainingHistoryData

PERIOD_COLORS = ["#a6cee3", "#1f78b4", "#b2df8a", "#33a02c", "#fb9a99", "#e31a1c"]


def render_fitness_charts_view(history_data: TrainingHistoryData, up_to_date: date):
    if not history_data or not history_data.training_dates:
        st.info("Geen trainingen gevonden tot en met deze datum.")
        return

    c1, c2, _ = st.columns([1.2, 1.2, 3])
    last_n = c1.number_input("Laatste N trainingen:", min_value=1, max_value=30, value=8, step=1)
    period_size = c2.number_input("Periodegrootte (P):", min_value=2, max_value=12, value=4, step=1)

    reports = calculate_fitness(history_data, int(last_n), int(period_size))

    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 1. Geblokte Aanwezigheid",
        f"📈 2. Histogram Laatste {last_n}",
        "📉 3. Gewogen Scoreverloop",
        "🧱 4. Gestapelde Fitheidsscore",
    ])

    with tab1:
        _render_blocked_attendance_tab(reports)

    with tab2:
        _render_histogram_tab(reports)

    with tab3:
        _render_weighted_line_tab(reports)

    with tab4:
        _render_stacked_score_tab(reports)


def _render_blocked_attendance_tab(reports: List[GroupFitnessReport]):
    for rep in reports:
        total_season = max(1, rep.total_season_trainings)
        last_n = rep.effective_last_n
        # Omgekeerde volgorde zodat eerste speler bovenaan staat in Plotly horizontal bar
        players = list(reversed(rep.players))

        st.subheader(f"Aanwezigheid — Groep {rep.group_id} (Totaal trainingen: {rep.total_season_trainings})")

        fig = go.Figure()

        # Blauwe hoofdbalk (totaal aanwezig)
        names = [p.first_name for p in players]
        presents = [p.total_present for p in players]
        labels = [
            f"{p.total_present}/{p.total_possible}" if p.total_possible < total_season else str(p.total_present)
            for p in players
        ]

        fig.add_trace(
            go.Bar(
                y=names,
                x=presents,
                orientation="h",
                name="Totaal aanwezig",
                marker_color="#2b66f6",
                text=labels,
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>Aanwezig: %{text}<extra></extra>",
            )
        )

        # Gele blokjes links voor de laatste N trainingen (als shape-overlay zoals op het JavaFX Canvas)
        shapes = []
        for idx, p in enumerate(players):
            for j, is_present in enumerate(p.last_n_flags):
                if is_present:
                    shapes.append(
                        dict(
                            type="rect",
                            xref="x",
                            yref="y",
                            x0=j,
                            x1=j + 1,
                            y0=idx - 0.35,
                            y1=idx + 0.35,
                            fillcolor="#f3c642",
                            line=dict(color="#2b66f6", width=1),
                        )
                    )

        # Scheidingslijn na Laatste N
        shapes.append(
            dict(
                type="line",
                xref="x",
                yref="paper",
                x0=last_n,
                x1=last_n,
                y0=0,
                y1=1,
                line=dict(color="black", width=2),
            )
        )

        # 50% en 80% normlijnen
        norm50 = 0.50 * total_season
        norm80 = 0.80 * total_season
        fig.add_vline(
            x=norm50,
            line_dash="dash",
            line_color="#ff7f0e",
            line_width=2,
            annotation_text=f"50% ({norm50:.1f})",
            annotation_position="top",
        )
        fig.add_vline(
            x=norm80,
            line_dash="dash",
            line_color="#2ca02c",
            line_width=2,
            annotation_text=f"80% ({norm80:.1f})",
            annotation_position="top",
        )

        fig.update_layout(
            shapes=shapes,
            xaxis=dict(
                range=[0, total_season + 1.5],
                title=f"Aantal trainingen (Geel = laatste {last_n} trainingen | Totaal = {total_season})",
                dtick=max(1, total_season // 10),
            ),
            yaxis=dict(title=""),
            height=max(320, 90 + len(players) * 28),
            margin=dict(l=110, r=40, t=45, b=45),
            showlegend=False,
            plot_bgcolor="white",
        )

        st.plotly_chart(fig, use_container_width=True)
        st.info(
            f"**Statistieken Groep {rep.group_id} ({len(rep.players)} speelsters):**   "
            f"🟢 ≥ 80% aanwezig: **{rep.count_above_80}**   |   "
            f"🟠 ≥ 50% aanwezig: **{rep.count_above_50}**   |   "
            f"🔴 < 50% aanwezig: **{rep.count_below_50}**"
        )


def _render_histogram_tab(reports: List[GroupFitnessReport]):
    cols = st.columns(max(1, len(reports)))
    bar_colors = ["#2b66f6", "#2ca02c"]

    for idx, rep in enumerate(reports):
        with cols[idx]:
            last_n = rep.effective_last_n
            x_vals = [f"{k}/{last_n}" for k in range(last_n + 1)]
            y_vals = [sum(1 for p in rep.players if p.last_n_present == k) for k in range(last_n + 1)]

            fig = go.Figure(
                go.Bar(
                    x=x_vals,
                    y=y_vals,
                    marker_color=bar_colors[idx % len(bar_colors)],
                    text=y_vals,
                    textposition="auto",
                )
            )
            fig.update_layout(
                title=f"Groep {rep.group_id} ({len(rep.players)} speelsters)",
                xaxis_title=f"Aantal bezochte trainingen (van laatste {last_n})",
                yaxis_title="Aantal speelsters",
                yaxis=dict(dtick=1),
                height=420,
                plot_bgcolor="white",
            )
            st.plotly_chart(fig, use_container_width=True)

            avg = (sum(p.last_n_present for p in rep.players) / len(rep.players)) if rep.players else 0.0
            range_str = (
                f" ({rep.last_n_dates[0].strftime('%d-%m')} t/m {rep.last_n_dates[-1].strftime('%d-%m')})"
                if rep.last_n_dates
                else ""
            )
            st.markdown(f"**Gemiddelde Groep {rep.group_id}: :orange[{avg:.1f} / {last_n}]{range_str}**")


def _render_weighted_line_tab(reports: List[GroupFitnessReport]):
    for rep in reports:
        if rep.num_periods == 0:
            st.warning(f"Te weinig trainingen voor periodeblokken in Groep {rep.group_id}")
            continue

        fig = go.Figure()
        x_labels = ["Start"] + [f"P{i + 1} (×{rep.weights[i]})" for i in range(rep.num_periods)]

        # Ideaallijn
        ideal_y = [0.0]
        running_ideal = 0.0
        for w in rep.weights:
            running_ideal += w
            ideal_y.append(running_ideal)

        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=ideal_y,
                mode="lines+markers",
                name="Ideaal (100%)",
                line=dict(color="black", width=3, dash="dash"),
            )
        )

        sorted_players = sorted(rep.players, key=lambda p: p.total_weighted_score, reverse=True)
        for p in sorted_players:
            fig.add_trace(
                go.Scatter(
                    x=x_labels,
                    y=[0.0] + p.cumulative_scores,
                    mode="lines+markers",
                    name=f"{p.first_name} ({p.weighted_pct:.0f}%)",
                )
            )

        fig.update_layout(
            title=f"Cumulatief Gewogen Scoreverloop — Groep {rep.group_id}",
            xaxis_title="Trainingsperiode",
            yaxis_title=f"Cumulatieve Score (Max = {int(rep.max_weighted_score)})",
            height=480,
            plot_bgcolor="white",
        )
        st.plotly_chart(fig, use_container_width=True)


def _render_stacked_score_tab(reports: List[GroupFitnessReport]):
    cols = st.columns(max(1, len(reports)))

    for idx, rep in enumerate(reports):
        with cols[idx]:
            if rep.num_periods == 0:
                st.warning(f"Te weinig trainingen voor Groep {rep.group_id}")
                continue

            sorted_players = sorted(rep.players, key=lambda p: p.total_weighted_score)
            names = [p.first_name for p in sorted_players]

            fig = go.Figure()
            for p_idx in range(rep.num_periods):
                fig.add_trace(
                    go.Bar(
                        y=names,
                        x=[p.period_scores[p_idx] for p in sorted_players],
                        name=f"P{p_idx + 1} (×{rep.weights[p_idx]})",
                        orientation="h",
                        marker_color=PERIOD_COLORS[p_idx % len(PERIOD_COLORS)],
                    )
                )

            # Percentage-labels rechts naast de gestapelde balk
            fig.add_trace(
                go.Scatter(
                    y=names,
                    x=[p.total_weighted_score for p in sorted_players],
                    mode="text",
                    text=[f" {p.weighted_pct:.1f}%" for p in sorted_players],
                    textposition="middle right",
                    showlegend=False,
                    hoverinfo="skip",
                )
            )

            fig.add_vline(
                x=0.8 * rep.max_weighted_score,
                line_dash="dash",
                line_color="green",
                line_width=1.5,
                annotation_text="Norm 80%",
                annotation_position="top",
            )

            fig.update_layout(
                title=f"Gestapelde Fitheidsscore — Groep {rep.group_id}",
                barmode="stack",
                xaxis=dict(range=[0, rep.max_weighted_score * 1.15], title="Gewogen Score"),
                height=max(360, 110 + len(sorted_players) * 28),
                legend=dict(orientation="h", yanchor="bottom", y=-0.25, xanchor="left", x=0),
                plot_bgcolor="white",
            )
            st.plotly_chart(fig, use_container_width=True)
