# Shard Receptionist — Voice AI Agent

A voice AI receptionist for The Shard, London. Built with [LiveKit Agents](https://github.com/livekit/agents) and [LiveKit Cloud](https://cloud.livekit.io/). The agent greets arriving visitors, looks up their host in the staff directory, notifies the host, and issues a visitor pass — all in a natural voice conversation using British English.

---

## Setup

Copy `.env.example` to `.env.local` and fill in the required keys:

| Key | Required | Description |
|-----|----------|-------------|
| `LIVEKIT_URL` | Yes | Your LiveKit Cloud project URL |
| `LIVEKIT_API_KEY` | Yes | LiveKit API key |
| `LIVEKIT_API_SECRET` | Yes | LiveKit API secret |
| `OPENWEATHERMAP_API_KEY` | Optional | Enables live weather responses |

Download required local models (VAD, turn detector):

```console
uv run python src/agent.py download-files
```

Run the agent in your terminal:

```console
uv run python src/agent.py console
```

---

## Code

```
src/
├── agent.py              # LiveKit entrypoint — pipeline config, VAD, noise cancellation
├── agents.py             # ReceptionAgent, WaitingAgent, CollectVisitorName task, system prompts
└── tools/
    ├── directory.py      # lookup_contact, notify_host, check_meeting_schedule
    ├── visitor.py        # register_visitor, log_visitor_message
    ├── facilities.py     # get_facility_info
    └── external.py       # get_transport_status (TfL), get_weather (OpenWeatherMap)
tests/
├── test_tools.py         # Unit tests for all 8 tools
└── test_agent.py         # LLM-judge eval test
notes/
├── agent_grounding.md    # Six grounding issues found in testing, with mitigations
├── spatial_grounding.md  # Broader discussion of spatial reasoning as a known limitation
└── console_test_runs.md  # Seven annotated console sessions used to refine the agent
```

---

## Tools

| Tool | Description | Data source |
|------|-------------|-------------|
| `lookup_contact` | Search the staff directory by name, with fuzzy matching | Mock directory |
| `notify_host` | Alert a host that their visitor has arrived | Mock notification |
| `check_meeting_schedule` | Check whether a host is free or in a meeting | Mock calendar |
| `register_visitor` | Issue a visitor pass with a unique pass number | Mock system |
| `log_visitor_message` | Leave a message for an unreachable host | Mock system |
| `get_facility_info` | Return directions to building facilities (bathrooms, lifts, café, etc.) | Static data |
| `get_transport_status` | Live disruption data for London Bridge and Monument stations | TfL API |
| `get_weather` | Current weather conditions in London | OpenWeatherMap API |

---

## Tests

Unit tests cover all 8 tools and run without credentials:

```console
uv run pytest tests/test_tools.py -v
```

Eval tests use the LiveKit Agents LLM-judge framework and require LiveKit credentials:

```console
env $(grep -v '^#' .env.local | grep -v '^$' | xargs) uv run pytest tests/test_agent.py -v
```

Running `uv run pytest` without credentials runs the unit tests and skips the evals cleanly.

---

## Architecture

The agent is structured as two specialised agents with a focused name-collection task:

`CollectVisitorName` (task) → `ReceptionAgent` → `WaitingAgent` → `ReceptionAgent`

On arrival, `ReceptionAgent` runs `CollectVisitorName` — a short-lived `AgentTask` that greets the visitor and confirms their full name before anything else. Once the name is confirmed, `ReceptionAgent` handles the core check-in: directory lookup, host notification, and pass issuance. If the host is temporarily unavailable, `ReceptionAgent` hands off to `WaitingAgent`, passing the visitor's name and host details. `WaitingAgent` keeps the visitor comfortable with building info, weather, and transport updates, and hands back to a new `ReceptionAgent` when the host is ready — without re-asking for the visitor's name.

---

## Notes

[`notes/agent_grounding.md`](notes/agent_grounding.md) — Six grounding problems that surfaced during console testing (silent hangs, hallucinated capabilities, STT name mishearing, status-inappropriate responses, verbose tool output, prompt branch conflation), with the mitigation applied for each.

[`notes/spatial_grounding.md`](notes/spatial_grounding.md) — A broader discussion of spatial grounding as a known limitation of this demo: why keyword-matched facility data is sufficient for a technical test but breaks down for a physically-deployed assistant that must reason about position and direction.

[`notes/console_test_runs.md`](notes/console_test_runs.md) — Seven console sessions used to refine the agent, with an overview of the four errors they surfaced (STT name mishearing, wait time evasion, facility directions from memory, Monument station misidentified).

---

## Reviewing
The [`console_test_runs.md`](notes/console_test_runs.md) may be a good place to start to get a glimpse of how the agent works.