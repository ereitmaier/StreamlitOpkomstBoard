import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

import psycopg2
import psycopg2.extras
import streamlit as st


@dataclass
class PlayerHistory:
    id: int
    first_name: str
    group_id: int
    status_by_date: Dict[date, str]


@dataclass
class TrainingHistoryData:
    training_dates: List[date]
    players: List[PlayerHistory]


@dataclass
class AttendanceChange:
    id: int
    player_id: int
    first_name: str
    group_id: int
    activity_date: date
    activity_type: str
    status: str
    recorded_at: Optional[datetime]
    comment: Optional[str]


@dataclass
class AttendanceChangeStat:
    player_id: int
    first_name: str
    group_id: int
    total_changes: int
    changes_to_absent: int
    last_minute_24h: int
    avg_hours_after_initial: float
    max_hours_after_initial: float
    avg_hours_between_changes: Optional[float]


def _load_properties_file() -> Dict[str, str]:
    props_path = Path.home() / "opkomst_dashboard.properties"
    result: Dict[str, str] = {}
    if props_path.exists():
        for line in props_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            result[k.strip()] = v.strip()
    return result


def get_db_config() -> Dict[str, str | int]:
    props = _load_properties_file()

    def get_val(prop_key: str, env_key: str, secret_key: str, default: str) -> str:
        env_val = os.getenv(env_key)
        if env_val and env_val.strip():
            return env_val.strip()
        try:
            if "postgres" in st.secrets and secret_key in st.secrets["postgres"]:
                return str(st.secrets["postgres"][secret_key]).strip()
        except Exception:
            pass
        if prop_key in props and props[prop_key]:
            return props[prop_key]
        return default

    return {
        "host": get_val("db.host", "HJO_DB_HOST", "host", "192.168.2.46"),
        "port": int(get_val("db.port", "HJO_DB_PORT", "port", "5432")),
        "dbname": get_val("db.name", "HJO_DB_NAME", "dbname", "hjodb"),
        "schema": get_val("db.schema", "HJO_DB_SCHEMA", "schema", "hjo"),
        "user": get_val("db.user", "HJO_DB_USER", "user", "postgres"),
        "password": get_val("db.pass", "HJO_DB_PASS", "password", "adminpass"),
        "connect_timeout": int(get_val("db.connectTimeout", "HJO_DB_CONNECT_TIMEOUT", "connect_timeout", "5")),
    }


def get_connection():
    cfg = get_db_config()
    schema = cfg["schema"]
    conn = psycopg2.connect(
        host=cfg["host"],
        port=cfg["port"],
        dbname=cfg["dbname"],
        user=cfg["user"],
        password=cfg["password"],
        connect_timeout=cfg["connect_timeout"],
        options=f"-c search_path={schema},public",
    )
    return conn, schema


@st.cache_data(ttl=60, show_spinner=False)
def load_activities() -> Dict[date, str]:
    conn, schema = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT activity_date, activity_type FROM {schema}.activities ORDER BY activity_date")
            return {row[0]: row[1] for row in cur.fetchall()}
    finally:
        conn.close()


@st.cache_data(ttl=30, show_spinner=False)
def load_attendance(selected_date: date) -> List[Dict]:
    conn, schema = get_connection()
    sql = f"""
        SELECT p.id, p.first_name, p.group_id, COALESCE(a.status, 'O') AS status
        FROM {schema}.players p
        LEFT JOIN {schema}.v_current_attendance a ON p.id = a.player_id AND a.activity_date = %s
        ORDER BY p.group_id, p.first_name
    """
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, (selected_date,))
            rows = []
            for r in cur.fetchall():
                rows.append({
                    "id": int(r["id"]),
                    "first_name": (r["first_name"] or "").strip(),
                    "group_id": int(r["group_id"]),
                    "status_code": (r["status"] or "O").strip(),
                })
            return rows
    finally:
        conn.close()


@st.cache_data(ttl=60, show_spinner=False)
def load_training_history(up_to_date: date) -> TrainingHistoryData:
    conn, schema = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT activity_date
                FROM {schema}.activities
                WHERE activity_type = 'T' AND activity_date <= %s
                ORDER BY activity_date ASC
                """,
                (up_to_date,),
            )
            training_dates = [row[0] for row in cur.fetchall()]

            cur.execute(
                f"""
                SELECT id, first_name, group_id
                FROM {schema}.players
                WHERE group_id IN (1, 2)
                ORDER BY group_id, first_name
                """
            )
            player_map: Dict[int, PlayerHistory] = {}
            for pid, fname, grp in cur.fetchall():
                player_map[int(pid)] = PlayerHistory(
                    id=int(pid),
                    first_name=(fname or "").strip(),
                    group_id=int(grp),
                    status_by_date={},
                )

            if training_dates and player_map:
                cur.execute(
                    f"""
                    SELECT a.player_id, a.activity_date, COALESCE(a.status, 'O') AS status
                    FROM {schema}.v_current_attendance a
                    JOIN {schema}.activities act ON a.activity_date = act.activity_date
                    WHERE act.activity_type = 'T' AND a.activity_date <= %s
                    """,
                    (up_to_date,),
                )
                for pid, dt, st_code in cur.fetchall():
                    ph = player_map.get(int(pid))
                    if ph is not None:
                        ph.status_by_date[dt] = (st_code or "O").strip().upper()

            return TrainingHistoryData(training_dates=training_dates, players=list(player_map.values()))
    finally:
        conn.close()


def save_attendance(selected_date: date, players: List[Dict], reason: Optional[str] = None) -> int:
    """
    Append-only opslaan: voegt alleen een record toe als het nieuw is ('initieel')
    of als de status daadwerkelijk is gewijzigd t.o.v. v_current_attendance.
    """
    conn, schema = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT player_id, status FROM {schema}.v_current_attendance WHERE activity_date = %s",
                    (selected_date,),
                )
                current_status_map = {int(pid): (st or "").strip().upper() for pid, st in cur.fetchall()}

                inserts = []
                for p in players:
                    new_status = p["status_code"].strip().upper()
                    old_status = current_status_map.get(int(p["id"]))

                    if old_status is None:
                        inserts.append((int(p["id"]), selected_date, new_status, "initieel"))
                    elif old_status != new_status:
                        comment = f"gewijzigd van '{old_status}' naar '{new_status}'"
                        if reason and reason.strip():
                            comment += f" - {reason.strip()}"
                        inserts.append((int(p["id"]), selected_date, new_status, comment))

                if inserts:
                    psycopg2.extras.execute_batch(
                        cur,
                        f"""
                        INSERT INTO {schema}.attendance (player_id, activity_date, status, comment)
                        VALUES (%s, %s, %s, %s)
                        """,
                        inserts,
                    )
                return len(inserts)
    finally:
        conn.close()


@st.cache_data(ttl=30, show_spinner=False)
def load_attendance_changes() -> List[AttendanceChange]:
    conn, schema = get_connection()
    sql = f"""
        SELECT a.id, a.player_id, p.first_name, p.group_id,
               a.activity_date, act.activity_type, a.status,
               a.recorded_at, a.comment
        FROM {schema}.attendance a
        JOIN {schema}.players p ON a.player_id = p.id
        JOIN {schema}.activities act ON a.activity_date = act.activity_date
        WHERE a.comment IS DISTINCT FROM 'initieel'
        ORDER BY a.recorded_at DESC, a.id DESC
    """
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [
                AttendanceChange(
                    id=int(r["id"]),
                    player_id=int(r["player_id"]),
                    first_name=(r["first_name"] or "").strip(),
                    group_id=int(r["group_id"]),
                    activity_date=r["activity_date"],
                    activity_type=r["activity_type"],
                    status=r["status"],
                    recorded_at=r["recorded_at"],
                    comment=r["comment"],
                )
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


@st.cache_data(ttl=30, show_spinner=False)
def load_attendance_change_stats() -> List[AttendanceChangeStat]:
    conn, schema = get_connection()
    sql = f"""
        SELECT player_id, speelster, groep, aantal_wijzigingen,
               wijzigingen_naar_afwezig, last_minute_24u,
               gem_uren_na_initieel, max_uren_na_initieel,
               gem_uren_tussen_wijzigingen
        FROM {schema}.v_attendance_change_stats
        ORDER BY groep, aantal_wijzigingen DESC, last_minute_24u DESC, speelster
    """
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [
                AttendanceChangeStat(
                    player_id=int(r["player_id"]),
                    first_name=(r["speelster"] or "").strip(),
                    group_id=int(r["groep"]),
                    total_changes=int(r["aantal_wijzigingen"]),
                    changes_to_absent=int(r["wijzigingen_naar_afwezig"]),
                    last_minute_24h=int(r["last_minute_24u"]),
                    avg_hours_after_initial=float(r["gem_uren_na_initieel"] or 0.0),
                    max_hours_after_initial=float(r["max_uren_na_initieel"] or 0.0),
                    avg_hours_between_changes=(
                        float(r["gem_uren_tussen_wijzigingen"])
                        if r["gem_uren_tussen_wijzigingen"] is not None
                        else None
                    ),
                )
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
