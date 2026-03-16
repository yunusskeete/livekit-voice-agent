"""
tools/directory.py — Staff directory, host notification, and meeting schedule.

This module provides the three tools that drive the core reception flow:
  - lookup_contact:         find a member of staff by name
  - notify_host:            alert a host that their visitor has arrived
  - check_meeting_schedule: check whether a host is free or tied up

MOCKED FOR DEMO:
  - The staff directory (_DIRECTORY) is a hardcoded list of fictional contacts.
    It covers a range of statuses and includes a deliberate name collision
    (Sarah Mitchell / James Mitchell) to exercise the disambiguation path.
  - notify_host returns a deterministic response keyed to each contact's id,
    rather than sending a real Teams or Slack message.
  - check_meeting_schedule returns fixed schedule data rather than querying
    a live calendar.

IN PRODUCTION, replace with:
  - lookup_contact:         call a people-directory API (e.g. Microsoft 365
                            People API, Workday, or a building-management system)
  - notify_host:            send a webhook to Teams, Slack, or a building intercom
                            system; poll for a real acknowledgement response
  - check_meeting_schedule: query the host's calendar via Microsoft Graph or
                            Google Calendar API for live meeting data
"""

import difflib
from dataclasses import dataclass
from enum import Enum

# ---------------------------------------------------------------------------
# Mock staff directory
# ---------------------------------------------------------------------------


class ContactStatus(Enum):
    AVAILABLE = "available"
    IN_MEETING = "in_meeting"
    REMOTE = "remote"
    OUT_OF_OFFICE = "out_of_office"


_AVAILABILITY_NOTES: dict[ContactStatus, str] = {
    ContactStatus.AVAILABLE: "at their desk in the building",
    ContactStatus.IN_MEETING: "currently in a meeting in the building — likely available shortly",
    ContactStatus.REMOTE: "working remotely today and not in the building",
    ContactStatus.OUT_OF_OFFICE: "out of the office today and may not be reachable",
}


@dataclass
class Contact:
    id: str
    full_name: str
    company: str
    floor: int
    desk_zone: str
    status: ContactStatus
    expecting_visitors: bool

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "company": self.company,
            "floor": self.floor,
            "desk_zone": self.desk_zone,
            "status": self.status.value,
            "availability_note": _AVAILABILITY_NOTES[self.status],
            "expecting_visitors": self.expecting_visitors,
        }


# Fictional contacts only. Covers a range of statuses and includes one
# deliberate name collision (Sarah Mitchell / James Mitchell) to test
# disambiguation logic.
_DIRECTORY: list[Contact] = [
    Contact(
        id="emp_001",
        full_name="Sarah Mitchell",
        company="Teneo",
        floor=23,
        desk_zone="South Wing",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=True,
    ),
    Contact(
        id="emp_002",
        full_name="James Mitchell",
        company="Kinly",
        floor=17,
        desk_zone="East Wing",
        status=ContactStatus.IN_MEETING,
        expecting_visitors=False,
    ),
    Contact(
        id="emp_003",
        full_name="Priya Sharma",
        company="Keltbray",
        floor=31,
        desk_zone="North Suite",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=True,
    ),
    Contact(
        id="emp_004",
        full_name="David Chen",
        company="Shangri-La Hotel",
        floor=35,
        desk_zone="Hotel Exec",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=False,
    ),
    Contact(
        id="emp_005",
        full_name="Emma Holloway",
        company="WSP",
        floor=14,
        desk_zone="West Wing",
        status=ContactStatus.REMOTE,
        expecting_visitors=False,
    ),
    Contact(
        id="emp_006",
        full_name="Marcus Webb",
        company="TripAdvisor",
        floor=26,
        desk_zone="Open Plan",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=True,
    ),
    Contact(
        id="emp_007",
        full_name="Aisha Okafor",
        company="Cushman & Wakefield",
        floor=9,
        desk_zone="South Suite",
        status=ContactStatus.OUT_OF_OFFICE,
        expecting_visitors=False,
    ),
    Contact(
        id="emp_008",
        full_name="Tom Hargreaves",
        company="Oblix",
        floor=32,
        desk_zone="Restaurant",
        status=ContactStatus.IN_MEETING,
        expecting_visitors=True,
    ),
    Contact(
        id="emp_009",
        full_name="Fiona Blackwell",
        company="RPC",
        floor=20,
        desk_zone="North Wing",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=True,
    ),
    Contact(
        id="emp_010",
        full_name="Daniel Reeves",
        company="Lockton",
        floor=11,
        desk_zone="East Suite",
        status=ContactStatus.AVAILABLE,
        expecting_visitors=False,
    ),
    Contact(
        id="emp_011",
        full_name="Yasmin Al-Rashid",
        company="Al Bahar Associates",
        floor=38,
        desk_zone="Penthouse",
        status=ContactStatus.REMOTE,
        expecting_visitors=False,
    ),
]

# Index by id - simulate database with id lookup.
_BY_ID: dict[str, Contact] = {c.id: c for c in _DIRECTORY}


# ---------------------------------------------------------------------------
# Deterministic mock responses for notify_host, keyed by contact id.
# Using fixed responses per contact lets tests assert predictable outcomes.
# ---------------------------------------------------------------------------


class NotificationMethod(Enum):
    TEAMS_MESSAGE = "teams_message"
    SLACK_MESSAGE = "slack_message"
    EMAIL = "email"


_NOTIFY_RESPONSES: dict[str, dict] = {
    "emp_001": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "on_my_way",
        "estimated_wait_minutes": 3,
    },
    "emp_002": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "please_wait",
        "estimated_wait_minutes": 10,
    },
    "emp_003": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "send_up",
        "estimated_wait_minutes": 0,
    },
    "emp_004": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "on_my_way",
        "estimated_wait_minutes": 5,
    },
    "emp_005": {
        "notified": False,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "no_response",
        "estimated_wait_minutes": None,
    },
    "emp_006": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "send_up",
        "estimated_wait_minutes": 0,
    },
    "emp_007": {
        "notified": False,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "no_response",
        "estimated_wait_minutes": None,
    },
    "emp_008": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "please_wait",
        "estimated_wait_minutes": 25,
    },
    "emp_009": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "on_my_way",
        "estimated_wait_minutes": 2,
    },
    "emp_010": {
        "notified": True,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "on_my_way",
        "estimated_wait_minutes": 4,
    },
    "emp_011": {
        "notified": False,
        "method": NotificationMethod.TEAMS_MESSAGE.value,
        "host_response": "no_response",
        "estimated_wait_minutes": None,
    },
}

_MEETING_SCHEDULES: dict[str, dict] = {
    "emp_002": {
        "currently_in_meeting": True,
        "meeting_ends_at": "14:30",
        "next_available_slot": "14:35",
        "visitor_booked_in": False,
    },
    "emp_008": {
        "currently_in_meeting": True,
        "meeting_ends_at": "15:00",
        "next_available_slot": "15:05",
        "visitor_booked_in": True,
    },
}


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


def lookup_contact(name: str) -> dict:
    """Search the staff directory for a person by name.

    Uses fuzzy matching so partial names and minor misspellings still resolve.
    Returns the contact record on a confident match, a list of suggestions on
    a near-miss, or a not-found result if no reasonable match exists.

    Args:
        name: Name as provided by the visitor (may be partial or misspelled).

    Returns:
        On match:       {"found": True, "contacts": [<contact dict>]}
        On ambiguity:   {"found": True, "contacts": [<contact dict>, ...]}
        On near-miss:   {"found": False, "suggestions": ["Name A", "Name B"]}
        On no match:    {"found": False, "suggestions": []}
    """
    query = name.strip().lower()
    all_names = [c.full_name for c in _DIRECTORY]

    # Priority 1: exact case-insensitive match — return immediately.
    exact = [c for c in _DIRECTORY if c.full_name.lower() == query]
    if len(exact) == 1:
        contact = exact[0]
        return {"found": True, "contacts": [contact.to_dict()]}

    # Priority 2: fuzzy full-name match (handles misspellings like "Sara Mitchel").
    all_names_lower = [n.lower() for n in all_names]
    close = difflib.get_close_matches(query, all_names_lower, n=5, cutoff=0.6)

    # Priority 3: any query word appears in a contact's name
    # — handles single-word queries like "Mitchell" matching both Mitchells.
    if not close:
        query_words = set(query.split())
        close = [
            c.full_name.lower()
            for c in _DIRECTORY
            if query_words & set(c.full_name.lower().split())
        ]

    if not close:
        return {"found": False, "suggestions": []}

    # Map matched lowercase names back to Contact objects.
    matched: list[Contact] = [c for c in _DIRECTORY if c.full_name.lower() in close]

    if not matched:
        suggestions = [n for n in all_names if n.lower() in close]
        return {"found": False, "suggestions": suggestions}

    # Multiple matches — return all so the agent can disambiguate.
    return {"found": True, "contacts": [c.to_dict() for c in matched]}


def notify_host(contact_id: str, visitor_name: str) -> dict:
    """Notify a host that their visitor has arrived.

    In production this would send a Teams or Slack message. Here it returns
    a deterministic mock response based on the contact's id, so behaviour is
    predictable in tests.

    Args:
        contact_id: The id from a lookup_contact result.
        visitor_name: The visitor's name, included in the notification.

    Returns:
        dict with keys: notified, method, host_response, estimated_wait_minutes.
        host_response is one of: "on_my_way", "send_up", "please_wait", "no_response".
    """
    if contact_id not in _BY_ID:
        return {
            "notified": False,
            "method": None,
            "host_response": "no_response",
            "estimated_wait_minutes": None,
        }

    return dict(_NOTIFY_RESPONSES[contact_id])


def check_meeting_schedule(contact_id: str) -> dict:
    """Check whether a host is currently in a meeting and when they are free.

    Should only be called when notify_host returns "please_wait" or "no_response".

    Args:
        contact_id: The id from a lookup_contact result.

    Returns:
        dict with: currently_in_meeting, meeting_ends_at, next_available_slot,
        visitor_booked_in. Returns sensible defaults if no schedule is on record.
    """
    if contact_id in _MEETING_SCHEDULES:
        # In a real implementation this would query the host's calendar for real-time data.
        return _MEETING_SCHEDULES[contact_id]

    else:
        # Return default values if no schedule is recorded for this contact
        return {
            "currently_in_meeting": False,
            "meeting_ends_at": None,
            "next_available_slot": None,
            "visitor_booked_in": False,
        }
