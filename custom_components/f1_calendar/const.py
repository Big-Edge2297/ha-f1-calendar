"""Constants for the F1 Race Calendar integration."""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum
from typing import Final

DOMAIN: Final = "f1_calendar"

CONF_SESSION_TYPES: Final = "session_types"

DEFAULT_NAME: Final = "F1 Calendar"

API_BASE_URL: Final = "https://api.jolpi.ca/ergast/f1"
OPENF1_BASE_URL: Final = "https://api.openf1.org/v1"
API_TIMEOUT: Final = 30
ATTRIBUTION: Final = "Schedule data provided by the Jolpica F1 API and OpenF1"

UPDATE_INTERVAL: Final = timedelta(hours=6)

STORAGE_VERSION: Final = 1


class SessionType(StrEnum):
    """The kinds of sessions a user can choose to show in the calendar."""

    PRACTICE = "practice"
    SPRINT_QUALIFYING = "sprint_qualifying"
    SPRINT = "sprint"
    QUALIFYING = "qualifying"
    RACE = "race"
    TESTING = "testing"


# Order matters: it is the order the options are shown in the config flow.
ALL_SESSION_TYPES: Final[list[str]] = [session.value for session in SessionType]

# What a new calendar starts with. Testing is opt-in, and calendars created
# before it existed keep their own stored selection.
DEFAULT_SESSION_TYPES: Final[list[str]] = [
    session for session in ALL_SESSION_TYPES if session != SessionType.TESTING
]

# Approximate length of each session. The API publishes start times only,
# so these give calendar events a sensible end time.
SESSION_DURATIONS: Final[dict[SessionType, timedelta]] = {
    SessionType.PRACTICE: timedelta(minutes=60),
    SessionType.SPRINT_QUALIFYING: timedelta(minutes=45),
    SessionType.SPRINT: timedelta(minutes=60),
    SessionType.QUALIFYING: timedelta(minutes=60),
    SessionType.RACE: timedelta(hours=2),
    SessionType.TESTING: timedelta(hours=8),
}

# API key -> (session type, display name). "SprintShootout" is what the
# 2023 season called sprint qualifying.
API_SESSION_KEYS: Final[dict[str, tuple[SessionType, str]]] = {
    "FirstPractice": (SessionType.PRACTICE, "Practice 1"),
    "SecondPractice": (SessionType.PRACTICE, "Practice 2"),
    "ThirdPractice": (SessionType.PRACTICE, "Practice 3"),
    "SprintShootout": (SessionType.SPRINT_QUALIFYING, "Sprint Shootout"),
    "SprintQualifying": (SessionType.SPRINT_QUALIFYING, "Sprint Qualifying"),
    "Sprint": (SessionType.SPRINT, "Sprint"),
    "Qualifying": (SessionType.QUALIFYING, "Qualifying"),
}
RACE_SESSION_NAME: Final = "Race"

# OpenF1 session name -> session type, for Grand Prix weekends. Testing days
# ("Day 1", "Day 2", ...) are recognised by their meeting instead.
OPENF1_SESSION_NAMES: Final[dict[str, SessionType]] = {
    "Practice 1": SessionType.PRACTICE,
    "Practice 2": SessionType.PRACTICE,
    "Practice 3": SessionType.PRACTICE,
    "Sprint Shootout": SessionType.SPRINT_QUALIFYING,
    "Sprint Qualifying": SessionType.SPRINT_QUALIFYING,
    "Sprint": SessionType.SPRINT,
    "Qualifying": SessionType.QUALIFYING,
    "Race": SessionType.RACE,
}
