from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Dict, List

from database import TrainingHistoryData

INACTIVE_CODES = {"N", "", "NAN", "NONE", "-"}


@dataclass
class PlayerFitnessStats:
    first_name: str
    group_id: int
    total_present: int
    total_possible: int
    last_n_present: int
    last_n_flags: List[bool]
    period_scores: List[float]
    cumulative_scores: List[float]
    total_weighted_score: float
    weighted_pct: float


@dataclass
class GroupFitnessReport:
    group_id: int
    total_season_trainings: int
    effective_last_n: int
    last_n_dates: List[date]
    num_periods: int
    weights: List[int]
    max_weighted_score: float
    players: List[PlayerFitnessStats]
    count_above_80: int
    count_above_50: int
    count_below_50: int


def calculate_fitness(data: TrainingHistoryData, last_n: int, period_size: int) -> List[GroupFitnessReport]:
    all_dates = data.training_dates
    total_season = len(all_dates)
    eff_last_n = min(last_n, total_season)
    last_n_dates = all_dates[total_season - eff_last_n :] if eff_last_n > 0 else []

    num_periods = (total_season // period_size) if period_size > 0 else 0
    periods = [all_dates[i * period_size : (i + 1) * period_size] for i in range(num_periods)]

    weights = [(i + 1) * num_periods for i in range(num_periods)]
    max_weighted_score = float(sum(weights))

    by_group: Dict[int, list] = defaultdict(list)
    for p in data.players:
        by_group[p.group_id].append(p)

    reports: List[GroupFitnessReport] = []
    for grp_id in sorted(by_group.keys()):
        grp_players = by_group[grp_id]
        stats_list: List[PlayerFitnessStats] = []
        above_80 = 0
        above_50 = 0
        below_50 = 0

        for p in grp_players:
            present = 0
            possible = 0
            for d in all_dates:
                st = p.status_by_date.get(d, "O").strip().upper()
                if st == "X":
                    present += 1
                if st not in INACTIVE_CODES:
                    possible += 1

            pct = (present * 100.0 / possible) if possible > 0 else 0.0
            if pct >= 80.0:
                above_80 += 1
            if pct >= 50.0:
                above_50 += 1
            else:
                below_50 += 1

            last_n_flags = [p.status_by_date.get(d, "O").strip().upper() == "X" for d in last_n_dates]
            last_n_count = sum(1 for f in last_n_flags if f)

            p_scores: List[float] = []
            cum_scores: List[float] = []
            running = 0.0
            for i in range(num_periods):
                p_dates = periods[i]
                p_present = sum(1 for d in p_dates if p.status_by_date.get(d, "O").strip().upper() == "X")
                score = (p_present / len(p_dates)) * weights[i]
                p_scores.append(score)
                running += score
                cum_scores.append(running)

            w_pct = (running / max_weighted_score) * 100.0 if max_weighted_score > 0 else 0.0

            stats_list.append(
                PlayerFitnessStats(
                    first_name=p.first_name,
                    group_id=grp_id,
                    total_present=present,
                    total_possible=possible,
                    last_n_present=last_n_count,
                    last_n_flags=last_n_flags,
                    period_scores=p_scores,
                    cumulative_scores=cum_scores,
                    total_weighted_score=running,
                    weighted_pct=w_pct,
                )
            )

        stats_list.sort(key=lambda s: s.first_name.lower())
        reports.append(
            GroupFitnessReport(
                group_id=grp_id,
                total_season_trainings=total_season,
                effective_last_n=eff_last_n,
                last_n_dates=last_n_dates,
                num_periods=num_periods,
                weights=weights,
                max_weighted_score=max_weighted_score,
                players=stats_list,
                count_above_80=above_80,
                count_above_50=above_50,
                count_below_50=below_50,
            )
        )

    return reports


@dataclass
class InjuredPlayerStats:
    group_id: int
    first_name: str
    streak_g: int
    since_date: date
    present_before: int
    possible_before: int
    pct_before: float
    total_g: int
    raw_last_8: str

    @property
    def attendance_before_text(self) -> str:
        return f"{self.present_before}/{self.possible_before}"

    @property
    def attendance_before_pct_text(self) -> str:
        return f"{self.pct_before:.1f}%"


def calculate_injuries(data: TrainingHistoryData, min_streak: int) -> Dict[int, List[InjuredPlayerStats]]:
    all_dates = data.training_dates
    total_trainings = len(all_dates)
    if total_trainings < min_streak:
        return {}

    last_n_check_dates = all_dates[total_trainings - min_streak :]
    last_8_dates = all_dates[max(0, total_trainings - 8) :]

    results: List[InjuredPlayerStats] = []

    for p in data.players:
        if not all(p.status_by_date.get(d, "O").strip().upper() == "G" for d in last_n_check_dates):
            continue

        start_idx = total_trainings
        for i in range(total_trainings - 1, -1, -1):
            st = p.status_by_date.get(all_dates[i], "O").strip().upper()
            if st == "G":
                start_idx = i
            else:
                break

        streak_g = total_trainings - start_idx
        since_date = all_dates[start_idx]

        present_before = 0
        possible_before = 0
        for i in range(start_idx):
            st = p.status_by_date.get(all_dates[i], "O").strip().upper()
            if st not in INACTIVE_CODES:
                possible_before += 1
                if st == "X":
                    present_before += 1

        pct_before = (present_before * 100.0 / possible_before) if possible_before > 0 else 0.0
        total_g = sum(1 for d in all_dates if p.status_by_date.get(d, "O").strip().upper() == "G")

        raw_last_8 = "".join(
            f"[{p.status_by_date.get(d, '').strip().upper() or '-'}]" for d in last_8_dates
        )

        results.append(
            InjuredPlayerStats(
                group_id=p.group_id,
                first_name=p.first_name,
                streak_g=streak_g,
                since_date=since_date,
                present_before=present_before,
                possible_before=possible_before,
                pct_before=pct_before,
                total_g=total_g,
                raw_last_8=raw_last_8,
            )
        )

    results.sort(key=lambda r: (r.group_id, -r.streak_g, -r.pct_before, r.first_name.lower()))

    grouped: Dict[int, List[InjuredPlayerStats]] = defaultdict(list)
    for item in results:
        grouped[item.group_id].append(item)

    return dict(sorted(grouped.items()))
