"""Safe, human-readable *completed* G2 QA SQLite names.

Inputs are verified F1 packet metadata, never a user's local profile name.
Incomplete .pending archives keep the original unique internal filenames.
"""
from datetime import datetime
import re
import unicodedata

# Exact verified 2026 Season Pack circuit IDs; do not infer unknown circuits.
CIRCUITS = {
    0: "Melbourne", 2: "Shanghai", 3: "Bahrain", 4: "Barcelona",
    5: "Monaco", 6: "Montreal", 7: "Silverstone", 9: "Hungaroring",
    10: "Spa", 11: "Monza", 12: "Singapore", 13: "Suzuka",
    14: "AbuDhabi", 15: "Austin", 16: "Interlagos", 17: "Spielberg",
    19: "Mexico", 20: "Baku", 26: "Zandvoort", 27: "Imola",
    29: "Jeddah", 30: "Miami", 31: "LasVegas", 32: "Lusail",
    39: "SilverstoneReverse", 40: "SpielbergReverse",
    41: "ZandvoortReverse", 42: "Madrid",
}
SESSIONS = {
    1: "Practice1", 2: "Practice2", 3: "Practice3",
    4: "PracticeShort", 5: "Qualifying1", 6: "Qualifying2",
    7: "Qualifying3", 8: "QualifyingShort",
    9: "QualifyingOneShot", 10: "SprintQualifying1",
    11: "SprintQualifying2", 12: "SprintQualifying3",
    13: "SprintQualifyingShort", 14: "SprintQualifyingOneShot",
    15: "Race", 16: "Race2", 17: "Race3",
}


def _safe(value, fallback):
    if not isinstance(value, str):
        return fallback
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    clean = re.sub(r"[^A-Za-z0-9-]", "", ascii_text)
    return clean[:40] or fallback


def filename(session_type, circuit_id, player_name, started_wall):
    """E.g. Race_Imola_Verstappen_13.12.2026.sqlite."""
    label = SESSIONS.get(session_type, "Session")
    circuit = CIRCUITS.get(circuit_id, "UnknownTrack")
    # EA Participant name is usually first + surname; the user wants surname.
    parts = player_name.strip().split() if isinstance(player_name, str) else []
    surname = parts[-1] if parts else ""
    driver = _safe(surname, "UnknownDriver")
    date = datetime.fromtimestamp(started_wall).strftime("%d.%m.%Y")
    return f"{label}_{circuit}_{driver}_{date}.sqlite"
