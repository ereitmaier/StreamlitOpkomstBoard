from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class StatusOption:
    code: str
    label: str
    sort_order: int

    def __str__(self) -> str:
        return self.label


STATUS_OPTIONS: List[StatusOption] = [
    StatusOption("B",       "🟢 Bevestigd (B)", 1),
    StatusOption("X",       "🟢 Werkelijk aanwezig (X)", 2),
    StatusOption("S1",      "🔵 Geselecteerd Vr1 (S1)", 3),
    StatusOption("S2",      "🟡 Geselecteerd Vr2 (S2)", 4),
    StatusOption("S1 / S2", "🔵🟡 Geselecteerd Vr1 & Vr2 (S1 / S2)", 5),
    StatusOption("T",       "🟠 Twijfel (T)", 6),
    StatusOption("W",       "💼 Werk / School (W)", 7),
    StatusOption("Z",       "🤒 Ziek (Z)", 8),
    StatusOption("V",       "✈️ Vakantie (V)", 9),
    StatusOption("G",       "🏥 Geblesseerd (G)", 10),
    StatusOption("ZW",      "🤰 Zwanger (ZW)", 11),
    StatusOption("A",       "❌ Afwezig (A)", 12),
    StatusOption("O",       "❓ Onbekend / Niet ingevuld (O)", 13),
    StatusOption("H",       "🩹 Herstel", 14),
]

STATUS_MAP: Dict[str, StatusOption] = {opt.code: opt for opt in STATUS_OPTIONS}
LABEL_TO_CODE: Dict[str, str] = {opt.label: opt.code for opt in STATUS_OPTIONS}


def status_from_code(code: str | None) -> StatusOption:
    if not code:
        return STATUS_MAP["O"]
    normalized = code.strip()
    if normalized.upper() == "S1/S2":
        normalized = "S1 / S2"
    return STATUS_MAP.get(normalized, STATUS_MAP["O"])
