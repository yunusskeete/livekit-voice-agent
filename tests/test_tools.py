"""
tests/test_tools.py — Unit tests for all tool functions.

No LLM or network access is required. All tests use the deterministic mock
data embedded in each tool module, or mock httpx for the external tools.

Coverage:
  - lookup_contact:         exact match, fuzzy misspelling, surname disambiguation, no match
  - notify_host:            on_my_way / no_response responses, unknown contact fallback
  - check_meeting_schedule: in-meeting data, unknown contact defaults
  - register_visitor:       pass number format and uniqueness
  - log_visitor_message:    reference uniqueness and content echo
  - get_facility_info:      keyword routing across all facility categories, no match
  - get_transport_status:   disruption flag, failed station silently omitted
  - get_weather:            missing API key fallback, successful response parsing

Run:

    uv run pytest tests/test_tools.py -v
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tools.directory import check_meeting_schedule, lookup_contact, notify_host
from tools.external import get_transport_status, get_weather
from tools.facilities import get_facility_info
from tools.visitor import log_visitor_message, register_visitor

# ---------------------------------------------------------------------------
# directory.py — lookup_contact
# ---------------------------------------------------------------------------


class TestLookupContact:
    def test_exact_match(self):
        result = lookup_contact("Sarah Mitchell")
        assert result["found"] is True
        assert result["contacts"][0]["full_name"] == "Sarah Mitchell"

    def test_fuzzy_match_handles_misspelling(self):
        result = lookup_contact("Priya Sharme")
        assert result["found"] is True
        assert result["contacts"][0]["full_name"] == "Priya Sharma"

    def test_bare_surname_returns_all_matches(self):
        """'Mitchell' should return both Sarah and James Mitchell."""
        result = lookup_contact("Mitchell")
        assert result["found"] is True
        ids = {c["id"] for c in result["contacts"]}
        assert {"emp_001", "emp_002"}.issubset(ids)

    def test_no_match_returns_not_found(self):
        result = lookup_contact("Nobody Nowhere")
        assert result["found"] is False
        assert result["suggestions"] == []


# ---------------------------------------------------------------------------
# directory.py — notify_host
# ---------------------------------------------------------------------------


class TestNotifyHost:
    def test_on_my_way_response(self):
        result = notify_host("emp_001", "Test Visitor")
        assert result["notified"] is True
        assert result["host_response"] == "on_my_way"
        assert isinstance(result["estimated_wait_minutes"], int)

    def test_no_response_includes_null_wait_time(self):
        result = notify_host("emp_005", "Test Visitor")
        assert result["notified"] is False
        assert result["host_response"] == "no_response"
        assert result["estimated_wait_minutes"] is None

    def test_unknown_contact_id(self):
        result = notify_host("emp_999", "Test Visitor")
        assert result["notified"] is False
        assert result["host_response"] == "no_response"


# ---------------------------------------------------------------------------
# directory.py — check_meeting_schedule
# ---------------------------------------------------------------------------


class TestCheckMeetingSchedule:
    def test_contact_in_meeting(self):
        result = check_meeting_schedule("emp_002")
        assert result["currently_in_meeting"] is True
        assert result["meeting_ends_at"] == "14:30"

    def test_unknown_contact_returns_safe_defaults(self):
        result = check_meeting_schedule("emp_999")
        assert result["currently_in_meeting"] is False
        assert result["meeting_ends_at"] is None


# ---------------------------------------------------------------------------
# visitor.py — register_visitor
# ---------------------------------------------------------------------------


class TestRegisterVisitor:
    def test_pass_number_format_and_uniqueness(self):
        r1 = register_visitor("Alice Example", "emp_001", 23)
        r2 = register_visitor("Alice Example", "emp_001", 23)
        assert r1["pass_number"].startswith("V-")
        assert r1["pass_number"] != r2["pass_number"]


# ---------------------------------------------------------------------------
# visitor.py — log_visitor_message
# ---------------------------------------------------------------------------


class TestLogVisitorMessage:
    def test_message_logged_with_unique_reference(self):
        msg = "Please call me when you are free."
        r1 = log_visitor_message("emp_005", "Alice Example", msg)
        r2 = log_visitor_message("emp_005", "Alice Example", msg)
        assert r1["logged"] is True
        assert r1["reference"].startswith("MSG-")
        assert r1["reference"] != r2["reference"]
        assert r1["content"] == msg


# ---------------------------------------------------------------------------
# facilities.py — get_facility_info
# ---------------------------------------------------------------------------


class TestGetFacilityInfo:
    @pytest.mark.parametrize(
        "query,expected_facility",
        [
            ("bathroom", "Bathrooms"),
            ("lift", "Lifts"),
            ("wait", "Waiting area"),
            ("coffee", "Café"),
            ("security", "Security desk"),
            ("wheelchair", "Accessible entrance"),
            ("view", "The View from The Shard"),
        ],
    )
    def test_keyword_matches_correct_facility(self, query, expected_facility):
        result = get_facility_info(query)
        assert result["found"] is True
        assert result["facility"] == expected_facility

    def test_no_match_returns_not_found(self):
        result = get_facility_info("xyzzy completely unknown")
        assert result["found"] is False


# ---------------------------------------------------------------------------
# external.py — get_transport_status
# ---------------------------------------------------------------------------


def _station(name: str, disruptions: list[str]) -> dict:
    return {"name": name, "disruptions": disruptions}


class TestGetTransportStatus:
    async def test_disruption_sets_any_disruptions_flag(self):
        side_effects = [
            _station("London Bridge Underground", ["Jubilee line: minor delays"]),
            _station("London Bridge National Rail", []),
            _station("Monument", []),
        ]
        with patch(
            "tools.external._fetch_station_disruptions",
            new=AsyncMock(side_effect=side_effects),
        ):
            result = await get_transport_status()
        assert result["any_disruptions"] is True

    async def test_failed_station_is_silently_omitted(self):
        """A None result from a station fetch should not cause an error."""
        side_effects = [
            _station("London Bridge Underground", []),
            None,
            _station("Monument", []),
        ]
        with patch(
            "tools.external._fetch_station_disruptions",
            new=AsyncMock(side_effect=side_effects),
        ):
            result = await get_transport_status()
        assert len(result["stations"]) == 2


# ---------------------------------------------------------------------------
# external.py — get_weather
# ---------------------------------------------------------------------------


class TestGetWeather:
    async def test_no_api_key_returns_unavailable(self, monkeypatch):
        monkeypatch.delenv("OPENWEATHERMAP_API_KEY", raising=False)
        result = await get_weather()
        assert result["available"] is False

    async def test_successful_response_parsed_correctly(self, monkeypatch):
        monkeypatch.setenv("OPENWEATHERMAP_API_KEY", "test-key")
        mock_data = {
            "weather": [{"description": "overcast clouds"}],
            "main": {"temp": 11.3, "feels_like": 8.7},
        }
        mock_response = MagicMock()
        mock_response.json.return_value = mock_data
        mock_response.raise_for_status.return_value = None

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_client)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("tools.external.httpx.AsyncClient", return_value=mock_ctx):
            result = await get_weather()

        assert result["available"] is True
        assert result["condition"] == "overcast clouds"
        assert result["temperature_c"] == 11
        assert result["feels_like_c"] == 9
