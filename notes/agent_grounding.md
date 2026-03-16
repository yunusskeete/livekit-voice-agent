# Agent Grounding — Issues and Mitigations

Six problems surfaced during console testing. Each is documented with the fix applied.

---

## 1. Silent hangs at transition points

Voice agents have no visual feedback — silence is indistinguishable from a hang. At two points the agent completed a phase but had no instruction to continue: after `CollectVisitorName` returned, and when `WaitingAgent` entered after `start_waiting` was called. Fixed by adding `generate_reply()` calls in `on_enter()` for both `ReceptionAgent` and `WaitingAgent`.

## 2. Hallucinated capabilities

When asked about edge cases (visitor leaving the desk, asking how the agent would reach them elsewhere), the agent invented physical capabilities — escorting visitors, notifying café staff, sending messages to other parts of the building. Each fabrication then required further invention to support itself. Fixed by adding explicit `CAPABILITY LIMITS` sections to both prompts, with scripted fallback lines for the most likely trigger scenarios.

## 3. Low-confidence name transcription

"Yunus Skeete" was transcribed as "Eunice Ski" and accepted without verification, storing the wrong name and undermining downstream lookups. Fixed with two layers in `CollectVisitorName`: a spelling gate for phonetically ambiguous names, and a letter-by-letter confirmation step ("I have J-A-M-E-S, surname H-A-R-R-I-S-O-N — is that right?") before `record_name` is called.

## 4. Status-inappropriate responses

A contact with status `out_of_office` prompted the agent to suggest the visitor "take a seat" and wait for her to "come down" — treating absence as equivalent to being in a meeting. Fixed by adding an `availability_note` field to `lookup_contact` results (a human-readable phrase keyed to each status) and explicit per-status guidance in `_RECEPTION_PROMPT`.

## 5. Verbose tool output

Asking about London Bridge returned disruption data for all three monitored stations and the agent narrated all of it. In a voice context, length is a usability cost. Fixed by adding an optional `station` filter to `get_transport_status` and instructing the agent to relay only the station the visitor asked about, in one or two sentences.

## 6. Prompt branch conflation

The `on_my_way` response (host coming down to reception) was combined with `send_up` navigation instructions in a single reply — a direct contradiction. The two branches share a step (`register_visitor`) but diverge sharply on what the visitor does next, and the LLM borrowed from the wrong branch. Fixed with explicit negative constraints on the `on_my_way` branch and scripted response lines for each case.
