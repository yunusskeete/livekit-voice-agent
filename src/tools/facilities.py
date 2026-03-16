"""
tools/facilities.py — Building facility information and directions.

This module answers visitor questions about The Shard's facilities:
  - get_facility_info: return location and access details for a named facility

The agent should always call this tool for directional questions rather than
answering from memory — the LLM may have seen inaccurate building information
in training data.

MOCKED FOR DEMO:
  - Facility records are hardcoded based on publicly available information
    about The Shard's layout. Locations are realistic but not authoritative.
  - Matching uses keyword scoring rather than semantic or embedding-based
    search. This is a deliberate trade-off: with only 7 facilities and a
    closed set of visitor intents, keyword matching is sufficient. More
    importantly, the LLM acts as the first layer of NLP — by the time this
    tool is called, the model has already interpreted the visitor's intent and
    is passing a reasonably clean query string. The tool just routes it to the
    right record. Embedding-based similarity would add latency, a dependency,
    and a new failure mode for no meaningful accuracy gain at this scale.
    Known limitations: brittle to phrasings with no keyword overlap; ties
    between facilities are resolved by the highest score (arbitrary if equal);
    multi-facility queries return only the best-scoring match.

IN PRODUCTION, replace with:
  - A query to a building-management or facilities API, or a CMS-backed
    knowledge base maintained by the building's facilities team. At that
    point the matching problem moves into the database layer and the
    keyword list becomes unnecessary.
  - More fundamentally, a production deployment requires two things a flat
    knowledge base cannot provide: a structured spatial model of the building
    (encoding position, adjacency, access conditions, and live state such as
    lifts temporarily out of service) and auditable spatial reasoning over that
    model to produce position-relative, accessible responses. Without these, the
    agent may give directions that are structurally correct but spatially wrong
    — a consequential failure in any setting governed by Approved Document M or
    the Equality Act 2010. See notes/spatial_grounding.md for a fuller discussion.
"""

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Facility records
# ---------------------------------------------------------------------------


@dataclass
class Facility:
    name: str
    keywords: list[str]
    location: str
    accessible: bool
    notes: str = ""


# Each facility carries a list of keywords that a visitor might plausibly use.
# Matching is keyword-based so the agent does not need to guess exact names.
_FACILITIES: list[Facility] = [
    Facility(
        name="Bathrooms",
        keywords=[
            "bathroom",
            "bathrooms",
            "toilet",
            "toilets",
            "loo",
            "loos",
            "restroom",
            "restrooms",
            "wash",
            "freshen",
        ],
        location="Ground floor, behind the main reception desk to your left.",
        accessible=True,
        notes="Accessible facilities are also available on level 2.",
    ),
    Facility(
        name="Lifts",
        keywords=[
            "lift",
            "lifts",
            "elevator",
            "elevators",
            "up",
            "upstairs",
            "floor",
            "floors",
        ],
        location="The express lifts are directly behind reception. "
        "Floors 1 to 28 use the lower lift bank; floors 29 to 44 "
        "use the sky lifts on the right-hand side.",
        accessible=True,
        notes="All lifts are step-free. Please let staff know if you need assistance.",
    ),
    Facility(
        name="Waiting area",
        keywords=[
            "wait",
            "waiting",
            "seat",
            "seating",
            "sit",
            "sitting",
            "sofa",
            "lounge",
        ],
        location="The seating area is to your right as you come through the main entrance.",
        accessible=True,
        notes="",
    ),
    Facility(
        name="Café",
        keywords=[
            "cafe",
            "café",
            "coffee",
            "tea",
            "drink",
            "snack",
            "food",
            "eat",
            "lunch",
            "breakfast",
        ],
        location="The café is on level 1, just up the first flight of stairs or via the lift.",
        accessible=True,
        notes="Open Monday to Friday, 7:30 am to 5:00 pm. "
        "A vending machine with hot and cold drinks is available on level 3.",
    ),
    Facility(
        name="Security desk",
        keywords=["security", "guard", "help", "lost", "emergency", "staff"],
        location="The security desk is to the left of the main entrance as you come in.",
        accessible=True,
        notes="Available 24 hours. For emergencies, dial 0 from any internal phone.",
    ),
    Facility(
        name="Accessible entrance",
        keywords=[
            "wheelchair",
            "accessible",
            "ramp",
            "mobility",
            "disabled",
            "accessibility",
        ],
        location="The step-free entrance is on St Thomas Street, to the left of the main doors.",
        accessible=True,
        notes="A member of the security team can assist — please ask at the desk.",
    ),
    # NOTE: Although not a facility per se, the View from The Shard may be a common visitor query - worth including for graceful handling.
    Facility(
        name="The View from The Shard",
        keywords=[
            "view",
            "observation",
            "deck",
            "top",
            "tourist",
            "attraction",
            "sightseeing",
            "tickets",
        ],
        location="The View from The Shard has a separate entrance on Joiner Street, "
        "around the corner from the main lobby.",
        accessible=True,
        notes="Tickets must be booked in advance at theviewfromtheshard.com. "
        "This entrance is not connected to the office floors.",
    ),
]


# ---------------------------------------------------------------------------
# Tool function
# ---------------------------------------------------------------------------


def get_facility_info(query: str) -> dict:
    """Return location and access information for a building facility.

    Matches the visitor's query against known facility keywords. Should be
    called for any directional question — do not answer from memory.

    Args:
        query: Natural language query, e.g. "bathroom", "where's the coffee",
               "how do I get upstairs".

    Returns:
        On match:    {"found": True, "facility": str, "location": str,
                      "accessible": bool, "notes": str}
        On no match: {"found": False, "query": str}
    """
    words = set(query.lower().split())

    # Score each facility by how many of its keywords appear in the query.
    scored: list[tuple[int, Facility]] = []
    for facility in _FACILITIES:
        score = len(words & set(facility.keywords))
        if score > 0:
            scored.append((score, facility))

    if not scored:
        return {"found": False, "query": query}

    # Return the highest-scoring match.
    best = max(scored, key=lambda x: x[0])[1]
    return {
        "found": True,
        "facility": best.name,
        "location": best.location,
        "accessible": best.accessible,
        "notes": best.notes,
    }
