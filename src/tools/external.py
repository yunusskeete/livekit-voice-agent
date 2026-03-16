"""
tools/external.py — Live external API calls.

This module provides two tools that reach outside the building:
  - get_transport_status: live disruption data for the stations nearest to The Shard
  - get_weather:          current weather in London via OpenWeatherMap

LIVE API CALLS:
  - get_transport_status calls the TfL Unified API — no key required. Covers
    London Bridge Underground, London Bridge National Rail, and Monument.
    All three calls are made in parallel; a failure on one does not suppress
    the others. For questions about a specific line home, the agent should
    direct the visitor to tfl.gov.uk rather than answering from this tool.
  - get_weather requires OPENWEATHERMAP_API_KEY in the environment. If the key
    is absent or the call fails, the tool returns a graceful fallback response.

IN PRODUCTION:
  - get_weather: consider a commercial weather provider with an SLA
  - get_transport_status: consider TfL's push subscription API for real-time
    updates rather than polling on demand
"""

import asyncio
import os

import httpx

# ---------------------------------------------------------------------------
# Transport
# ---------------------------------------------------------------------------

_STATIONS = [
    ("London Bridge Underground", "940GZZLULNB"),
    ("London Bridge National Rail", "9100LNDNBDC"),
    ("Monument", "940GZZLUMMT"),
]

_TFL_BASE = "https://api.tfl.gov.uk/StopPoint/{stop_id}/disruption"


async def _fetch_station_disruptions(
    client: httpx.AsyncClient, name: str, stop_id: str
) -> dict | None:
    """Fetch disruptions for a single stop point. Returns None on failure."""
    try:
        response = await client.get(_TFL_BASE.format(stop_id=stop_id), timeout=5.0)
        response.raise_for_status()
        data = response.json()
        disruptions = [d["description"] for d in data if d.get("description")]
        return {"name": name, "disruptions": disruptions}
    except Exception:
        return None


async def get_transport_status(station: str | None = None) -> dict:
    """Return live disruption information for the stations nearest to The Shard.

    Covers London Bridge Underground, London Bridge National Rail, and Monument.
    Matching stops are queried in parallel. If a single call fails, that station
    is omitted from the result rather than causing an error.

    For questions about a specific line home, direct the visitor to tfl.gov.uk.

    Args:
        station: Optional name filter (e.g. "London Bridge"). Case-insensitive
                 substring match against station names. If omitted, all nearby
                 stations are returned.

    Returns:
        dict with:
          stations:        list of {"name": str, "disruptions": list[str]}
          any_disruptions: bool — True if any station reports at least one disruption
    """
    targets = _STATIONS
    if station:
        targets = [
            (name, stop_id)
            for name, stop_id in _STATIONS
            if station.lower() in name.lower()
        ]
        if not targets:
            targets = _STATIONS  # fall back to all if filter matches nothing

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *[
                _fetch_station_disruptions(client, name, stop_id)
                for name, stop_id in targets
            ]
        )

    stations = [r for r in results if r is not None]
    any_disruptions = any(len(s["disruptions"]) > 0 for s in stations)

    return {
        "stations": stations,
        "any_disruptions": any_disruptions,
    }


# ---------------------------------------------------------------------------
# Weather
# ---------------------------------------------------------------------------

_OPENWEATHERMAP_URL = "https://api.openweathermap.org/data/2.5/weather"


async def get_weather(location: str = "London") -> dict:
    """Return current weather conditions for a location.

    Requires OPENWEATHERMAP_API_KEY in the environment. Returns a graceful
    fallback if the key is absent or the API call fails.

    Args:
        location: City name. Defaults to "London".

    Returns:
        On success: {"available": True, "condition": str, "temperature_c": int,
                     "feels_like_c": int}
        On failure: {"available": False}
    """
    api_key = os.getenv("OPENWEATHERMAP_API_KEY")
    if not api_key:
        return {"available": False}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                _OPENWEATHERMAP_URL,
                params={"q": location, "appid": api_key, "units": "metric"},
                timeout=5.0,
            )
            response.raise_for_status()
            data = response.json()

        return {
            "available": True,
            "condition": data["weather"][0]["description"],
            "temperature_c": round(data["main"]["temp"]),
            "feels_like_c": round(data["main"]["feels_like"]),
        }
    except Exception:
        return {"available": False}
