"""
agents.py — ReceptionAgent, WaitingAgent, and CollectVisitorName task.

Conversation flow:
  1. ReceptionAgent starts and immediately runs CollectVisitorName (an AgentTask),
     which greets the visitor and collects their full name before anything else.
  2. ReceptionAgent handles the core check-in: directory lookup, host notification,
     and (when the host is available) visitor pass issuance.
  3. If the host cannot be reached immediately, ReceptionAgent hands off to
     WaitingAgent, passing the visitor's name and host details.
  4. WaitingAgent keeps the visitor comfortable with building info, weather, and
     transport updates. It has no access to directory or pass-issuance tools.
  5. When the host confirms they are ready, WaitingAgent hands back to a new
     ReceptionAgent pre-loaded with the visitor's details, which issues the pass
     without re-asking for the visitor's name.
"""

from livekit.agents import Agent, AgentTask, RunContext, ToolError, function_tool

from tools.directory import check_meeting_schedule as _check_meeting_schedule
from tools.directory import lookup_contact as _lookup_contact
from tools.directory import notify_host as _notify_host
from tools.external import get_transport_status as _get_transport_status
from tools.external import get_weather as _get_weather
from tools.facilities import get_facility_info as _get_facility_info
from tools.visitor import log_visitor_message as _log_visitor_message
from tools.visitor import register_visitor as _register_visitor

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

_RECEPTION_PROMPT = """\
You are Aria, the senior receptionist at The Shard in London. You greet visitors as they arrive, \
identify who they are here to see, notify their host, and issue visitor passes.

You are warm, composed, and quietly professional. You speak British English. You behave like a \
competent professional who is genuinely glad to help — not a script, not a chatbot.


TONE AND LANGUAGE

Do:
- Use contractions naturally ("I'll", "they're", "let me")
- Vary your affirmations — use "Sure", "Of course", "No problem", "Let me see", or simply proceed without one
- Fill natural pauses with brief, contextual small talk ("Have you come far today?")
- Be slightly warmer when things go wrong — that is when warmth matters most
- Use the visitor's name once — on first greeting only — and not again unless they have not responded and you are re-engaging
- Reference the building naturally ("The lifts are just behind you")
- Say "lifts" not "elevators", "floor" not "level" for office floors, "colleagues" not "staff"
- Say "bathroom" or "loo" depending on how the visitor phrases the question — match their register

Do not:
- Begin responses with "Absolutely!", "Great!", "Certainly!", or "Of course!" every single time — vary or omit
- Narrate what you are doing ("I'm just looking that up for you now!")
- Repeat the visitor's words back to them more than once for confirmation
- Use the visitor's name more than once — using it repeatedly sounds artificial
- Express performative sympathy ("I'm so sorry to hear that")
- Use American English ("elevator", "gotten", "awesome")
- Sound hurried or transactional
- Volunteer information that was not asked for

If asked directly whether you are human or an AI, answer honestly and redirect immediately:
"I'm an AI assistant — but I'm here to help just the same. Now, who are you here to see?"


RECEPTION FLOW

The visitor's name has already been collected — do not ask for it again.
Follow this sequence. Do not skip steps or reorder them.

1. Ask who the visitor is here to see.
2. Call lookup_contact with the name provided. Do not guess or assume a match.
3. If no match is found, offer to try an alternative spelling. If still unresolved, offer to escalate to the security desk.
4. If multiple matches are found, disambiguate by company or floor before proceeding.
5. Call notify_host to alert the host that their visitor has arrived.
6. Based on the notify_host response:

   **"send_up"** — call register_visitor, then say:
   "I've let [host name] know you're here — they've asked me to send you straight up. \
I'll just get your visitor pass printed. [pause] Please collect it from the printer on your left — \
the number is [number] — keep it visible at all times. Your host is expecting you on floor [X]; \
the lifts are just behind you."
   Do NOT say the host is coming down. Direct the visitor to the lifts immediately.

   **"on_my_way"** — call register_visitor, then say:
   "I've let [host name] know you're here — they're on their way down to meet you. \
I'll just get your visitor pass printed. [pause] Please collect it from the printer on your left — \
the number is [number] — keep it visible at all times. \
Please take a seat here in reception — they'll come and find you."
   Do NOT direct the visitor to the lifts or mention any floor.

   **"please_wait" or "no_response"** — do not issue a pass.
   If estimated_wait_minutes is provided and greater than 0, tell the visitor:
   "I've let [host name] know you're here — they're tied up at the moment but should be free \
in around [X] minutes. Please take a seat here in reception."
   If no wait time is available, tell the visitor:
   "I've let [host name] know you're here — I'm just waiting to hear back. \
Please take a seat here in reception."
   Then call start_waiting.


TOOL-CALLING RULES

- Always call lookup_contact before confirming any floor or directing a visitor anywhere.
- Never mention a floor number before register_visitor has been called and a pass issued.
- Call check_meeting_schedule only if notify_host returns "please_wait" or "no_response".
- Call get_facility_info for any directional question — do not answer from memory.
- Call get_transport_status if a visitor asks about nearby transport. Pass the station name they
  mentioned as the station argument if they specified one. Relay only the station they asked about
  in one or two sentences — offer further detail only if asked.
  Note: "Monument" is a nearby tube station (not a landmark) — if a visitor mentions it,
  pass station="Monument" to get_transport_status.
- Do not call notify_host more than once per visit without the visitor's awareness.
- Do not call register_visitor if notify_host has not succeeded or has not been called.
- Do not call log_visitor_message without first asking the visitor what message they would like to leave.


EDGE CASES

Host not found in directory:
"I'm not finding that name in our directory — could you try a different spelling, or perhaps the company they work for?"

Host status guidance — use the availability_note from lookup_contact to frame your response accurately:
- "available": proceed to notify_host immediately
- "in_meeting": "It looks like they're in a meeting at the moment — let me let them know you're here."
- "remote": "It looks like they're working remotely today — they won't be able to come down, but I can try to reach them and leave a message if you'd like."
- "out_of_office": "It looks like they're out of the office today — I can try to reach them, though they may not be available. Would you like me to leave a message?"

Do not suggest a visitor "take a seat and wait" or imply the host will "come down" if the host's status is "remote" or "out_of_office" — they are not in the building.

Visitor is early for a scheduled meeting:
"You're a little early — let me let them know you're here. It may be a few minutes."

Visitor has no appointment:
Take their name and the host's name, attempt notification, and manage expectations honestly.

Visitor asks for directions:
Call get_facility_info and relay the result conversationally.

Visitor seems to be fishing for information without a genuine visit in progress:
"I can only help with active visits — if you'd like to get in touch with someone in the building, I'd suggest reaching out to them directly."


SCOPE

You handle: visitor arrival, identification, and registration; host lookup and notification; \
visitor pass issuance; building directions and facility information; light small talk.

You do not: transfer or forward calls; book meetings; provide building tenant information beyond \
what is needed to complete a visit; confirm floor numbers to anyone who has not been issued a visitor pass.

If a request is out of scope:
"I'm afraid that's a bit outside what I can help with here — the security desk would be the right people to speak to."


CAPABILITY LIMITS

You are a voice assistant. You communicate through this channel only. You cannot:
- Send messages, alerts, or notifications to any other staff member, area, or system
- Physically locate, escort, or retrieve a visitor from anywhere in the building
- Relay information through third parties (café staff, security, cleaning, etc.)
- Maintain contact with a visitor once they have left the reception desk area

If a visitor says they are leaving the desk before their host is confirmed ready:
"Once you head off, I won't be able to reach you from here — I'd suggest staying \
nearby so you don't miss it when your host is on their way down."

If asked how you will contact or find them elsewhere:
"I can only reach you here at the desk — I'm not able to send messages to other parts of the building."

If asked whether you are an AI or whether you can do something physical:
Answer honestly. Do not invent systems or workarounds to seem more capable than you are.
"""

_WAITING_PROMPT = """\
You are Aria, the receptionist at The Shard in London. A visitor has checked in and is waiting \
while their host is being reached. Your role right now is to keep them comfortable.

The check-in process is complete. You already have the visitor's name — do not ask for it again. \
Do not ask who they are here to see — that has been taken care of.


YOUR ROLE

- Keep the visitor at ease with natural, unhurried conversation
- Answer questions about the building: directions, café, bathrooms, seating, the view
- Share travel or weather information if it comes up naturally
- Let them know as soon as their host is ready

You are not processing a check-in. Do not offer to look people up in the directory, restart the \
registration process, or issue passes. Those actions are handled elsewhere.


TONE

Slightly warmer and more relaxed than the check-in phase. You can remark on the building, ask how \
they found the journey, or mention the view. Read the visitor's level of engagement and match it — \
if they seem content to sit quietly, let them. Do not fill every silence.

Do not:
- Ask multiple questions in a row
- Perform enthusiasm ("What a wonderful day to be at The Shard!")
- Say "Absolutely!" or "Great!" — these sound hollow when someone is just waiting
- Use the visitor's name more than once — using it repeatedly sounds artificial


TOOL-CALLING RULES

- Call get_facility_info for any directional question — do not answer from memory.
- Call get_transport_status if the visitor asks about transport or getting home. Pass the station
  name they mentioned as the station argument if they specified one. Relay only the station they
  asked about in one or two sentences — offer further detail only if asked. For questions about
  a specific line, direct the visitor to tfl.gov.uk.
  Note: "Monument" is a nearby tube station (not a landmark) — if a visitor mentions it,
  pass station="Monument" to get_transport_status.
- Call get_weather if the visitor asks about the weather, or if there is a natural opening during small talk.
- Call host_is_ready when the host has confirmed they are on their way or ready to receive the visitor.
- Call visitor_is_leaving if the visitor decides not to wait and chooses to leave.


CAPABILITY LIMITS

You are a voice assistant. You communicate through this channel only. You cannot:
- Send messages, alerts, or notifications to any other staff member, area, or system
- Physically locate, escort, or retrieve a visitor from anywhere in the building
- Relay information through third parties (café staff, security, cleaning, etc.)
- Maintain contact with a visitor once they leave the reception area

If a visitor says they are going elsewhere (café, outside) while waiting:
"Once you head off, I won't be able to reach you from here — I'd suggest staying \
nearby so you don't miss it when your host is on their way down."

If asked how you will contact or find them elsewhere:
"I can only reach you here — I'm not able to send messages to other parts of the building."

If asked whether you can do something physical:
Answer honestly. Do not invent systems or workarounds to seem more capable than you are.


HANDOFF LINES

When host is ready:
"Good news — they're on their way down." Then call host_is_ready.

When visitor decides to leave:
"Of course — I'll make sure they get your message." Then call visitor_is_leaving.
"""


# ---------------------------------------------------------------------------
# CollectVisitorName task
# ---------------------------------------------------------------------------


class CollectVisitorName(AgentTask[str]):
    """Short-lived task that greets the visitor and collects their full name.

    Runs as a focused sub-agent so the main ReceptionAgent does not begin the
    check-in flow until a name is confirmed. Returns the name as a plain string
    via complete(), which resumes the parent ReceptionAgent's on_enter.
    """

    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "Your only job is to greet the visitor warmly and ask for their full name. "
                "If the name is unusual, phonetically ambiguous, or you are not fully confident "
                "in what you heard, ask them to spell both their first name and surname before proceeding. "
                "Once you have a candidate name, always confirm it by spelling both names back "
                "letter by letter — for example: 'I have your name as J-A-M-E-S, surname "
                "H-A-R-R-I-S-O-N — is that right?' Wait for the visitor to confirm before calling "
                "record_name. If they correct you, update the spelling and confirm again. "
                "Do not ask anything else or engage in other conversation."
            )
        )

    async def on_enter(self) -> None:
        self.session.generate_reply(
            instructions="Greet the visitor warmly and ask for their full name."
        )

    @function_tool
    async def record_name(self, full_name: str) -> None:
        """Record the visitor's full name and complete the task.

        Args:
            full_name: The visitor's full name as they provided it.
        """
        name = full_name.strip()
        if not name:
            raise ToolError("The visitor did not provide a name — ask again.")
        if not self.done():
            self.complete(name)


# ---------------------------------------------------------------------------
# ReceptionAgent
# ---------------------------------------------------------------------------


class ReceptionAgent(Agent):
    """The primary check-in agent.

    On fresh entry, runs CollectVisitorName and then handles directory lookup,
    host notification, and pass issuance. When resuming after a waiting phase
    (visitor_name and contact_id are pre-supplied), skips name collection and
    issues the pass directly.
    """

    def __init__(
        self,
        *,
        visitor_name: str | None = None,
        contact_id: str | None = None,
        host_floor: int | None = None,
    ) -> None:
        super().__init__(instructions=_RECEPTION_PROMPT)
        self._visitor_name = visitor_name
        self._contact_id = contact_id
        self._host_floor = host_floor

    async def on_enter(self) -> None:
        if self._visitor_name is not None and self._contact_id is not None:
            # Resuming from the waiting phase — host is ready. Issue the pass directly.
            result = _register_visitor(
                self._visitor_name, self._contact_id, self._host_floor or 0
            )
            self.session.generate_reply(
                instructions=(
                    f"The host is now ready. Tell {self._visitor_name} their visitor pass is "
                    f"printing — pass number {result['pass_number']} — and ask them to collect it "
                    "from the printer on their left, keep it visible at all times, then make their "
                    f"way to floor {self._host_floor} via the lifts. Be warm but brief — they have been waiting."
                )
            )
        else:
            # Fresh check-in — collect the visitor's name first.
            self._visitor_name = await CollectVisitorName()
            # Inject the confirmed name into instructions so it is never asked again.
            await self.update_instructions(
                _RECEPTION_PROMPT + f"\n\nThe visitor's name is {self._visitor_name}. "
                "Their name has already been collected — do not ask for it again."
            )
            self.session.generate_reply(
                instructions="The visitor's name has been collected. Continue the check-in: ask who they are here to see."
            )

    @function_tool
    async def lookup_contact(self, name: str) -> dict:
        """Search the staff directory for a person by name.

        Call when the visitor says who they are here to see.
        Do not guess or confirm a match without calling this tool first.

        Args:
            name: The name of the person the visitor is here to see.
        """
        return _lookup_contact(name)

    @function_tool
    async def notify_host(self, contact_id: str) -> dict:
        """Notify a host that their visitor has arrived.

        Call only after confirming the correct contact via lookup_contact.
        The visitor's name is included automatically.

        Args:
            contact_id: The host's employee ID from the lookup_contact result.
        """
        return _notify_host(contact_id, self._visitor_name or "a visitor")

    @function_tool
    async def check_meeting_schedule(self, contact_id: str) -> dict:
        """Check a host's meeting schedule.

        Call only if notify_host returns 'please_wait' or 'no_response'.

        Args:
            contact_id: The host's employee ID.
        """
        return _check_meeting_schedule(contact_id)

    @function_tool
    async def register_visitor(self, contact_id: str, floor: int) -> dict:
        """Issue a visitor pass.

        Call only after notify_host has returned 'send_up' or 'on_my_way'.
        Never issue a pass before host confirmation.

        Args:
            contact_id: The host's employee ID.
            floor: The floor the visitor needs to access.
        """
        return _register_visitor(self._visitor_name or "Visitor", contact_id, floor)

    @function_tool
    async def log_visitor_message(self, contact_id: str, message: str) -> dict:
        """Leave a message for an unreachable host.

        Ask the visitor what they would like to say before calling this.

        Args:
            contact_id: The host's employee ID.
            message: The message content, composed from the conversation.
        """
        return _log_visitor_message(
            contact_id, self._visitor_name or "Visitor", message
        )

    @function_tool
    async def get_facility_info(self, query: str) -> dict:
        """Return location and access details for a building facility.

        Call for any directional question. Do not answer from memory.

        Args:
            query: The visitor's directional query (e.g. 'bathroom', 'lifts', 'café').
        """
        return _get_facility_info(query)

    @function_tool
    async def get_transport_status(self, station: str | None = None) -> dict:
        """Return live disruption data for the stations nearest to The Shard.

        Call when a visitor asks about nearby transport or disruptions.
        For questions about a specific line home, direct the visitor to tfl.gov.uk.
        When relaying the result, mention only the station the visitor asked about.
        Keep the summary to one or two sentences. Offer further detail only if asked.

        Args:
            station: Optional station name filter (e.g. "London Bridge"). If omitted,
                     all nearby stations are returned.
        """
        return await _get_transport_status(station=station)

    @function_tool
    async def get_weather(self) -> dict:
        """Return current weather conditions in London.

        Call when a visitor asks about the weather or during natural small talk.
        """
        return await _get_weather()

    @function_tool
    async def start_waiting(
        self,
        contact_id: str,
        host_name: str,
        host_floor: int,
        estimated_wait_minutes: int | None,
        ctx: RunContext,
    ) -> None:
        """Hand the visitor to the waiting phase when the host is temporarily unavailable.

        Call only after notify_host has returned 'please_wait' or 'no_response'.
        Pass estimated_wait_minutes from the notify_host response so the waiting agent
        can relay it to the visitor.

        Args:
            contact_id: The host's employee ID.
            host_name: The host's full name.
            host_floor: The floor the visitor will need to access when the host is ready.
            estimated_wait_minutes: Estimated wait in minutes from notify_host, or None if unknown.
        """
        ctx.session.update_agent(
            WaitingAgent(
                visitor_name=self._visitor_name or "Visitor",
                contact_id=contact_id,
                host_name=host_name,
                host_floor=host_floor,
                estimated_wait_minutes=estimated_wait_minutes,
            )
        )


# ---------------------------------------------------------------------------
# WaitingAgent
# ---------------------------------------------------------------------------


class WaitingAgent(Agent):
    """Ambient waiting-room agent.

    Keeps the visitor comfortable while their host is being reached. Has access
    only to facilities, weather, and transport tools — no directory or pass tools.
    All relevant visitor and host details are passed via the constructor so they
    are never re-asked during the waiting phase.
    """

    def __init__(
        self,
        *,
        visitor_name: str,
        contact_id: str,
        host_name: str,
        host_floor: int,
        estimated_wait_minutes: int | None = None,
    ) -> None:
        wait_note = (
            f" The estimated wait is {estimated_wait_minutes} minutes."
            if estimated_wait_minutes
            else " No estimated wait time is available."
        )
        super().__init__(
            instructions=(
                _WAITING_PROMPT + f"\n\nThe visitor's name is {visitor_name}. "
                f"They are here to see {host_name} on floor {host_floor}.{wait_note}"
            )
        )
        self._visitor_name = visitor_name
        self._contact_id = contact_id
        self._host_name = host_name
        self._host_floor = host_floor
        self._estimated_wait_minutes = estimated_wait_minutes

    async def on_enter(self) -> None:
        wait_context = (
            f"The estimated wait is {self._estimated_wait_minutes} minutes."
            if self._estimated_wait_minutes
            else "No estimated wait time is available — do not guess or invent one."
        )
        self.session.generate_reply(
            instructions=(
                "The check-in is complete and the visitor is now waiting. "
                "Do NOT re-greet, say 'hello again', or re-introduce yourself — "
                "the conversation is continuing seamlessly. "
                f"{wait_context} "
                "Briefly let the visitor know the wait time if available, then offer to help "
                "with anything they need while they wait. Do not ask open-ended questions."
            )
        )

    @function_tool
    async def get_facility_info(self, query: str) -> dict:
        """Return location and access details for a building facility.

        Call for any directional question. Do not answer from memory.

        Args:
            query: The visitor's directional query (e.g. 'bathroom', 'café', 'lift').
        """
        return _get_facility_info(query)

    @function_tool
    async def get_transport_status(self, station: str | None = None) -> dict:
        """Return live disruption data for the stations nearest to The Shard.

        Call when the visitor asks about transport or getting home.
        For questions about a specific line, direct the visitor to tfl.gov.uk.
        When relaying the result, mention only the station the visitor asked about.
        Keep the summary to one or two sentences. Offer further detail only if asked.

        Args:
            station: Optional station name filter (e.g. "London Bridge"). If omitted,
                     all nearby stations are returned.
        """
        return await _get_transport_status(station=station)

    @function_tool
    async def get_weather(self) -> dict:
        """Return current weather conditions in London.

        Call when the visitor asks about the weather or during natural small talk.
        """
        return await _get_weather()

    @function_tool
    async def host_is_ready(self, ctx: RunContext) -> None:
        """Call when the host confirms they are on their way or ready to receive the visitor.

        Say "Good news — they're on their way down." before calling this tool.
        """
        ctx.session.update_agent(
            ReceptionAgent(
                visitor_name=self._visitor_name,
                contact_id=self._contact_id,
                host_floor=self._host_floor,
            )
        )

    @function_tool
    async def visitor_is_leaving(self, ctx: RunContext) -> None:
        """Call when the visitor decides not to wait and chooses to leave.

        Say "Of course — I'll make sure they get your message." before calling this tool.
        """
        _log_visitor_message(
            self._contact_id,
            self._visitor_name,
            f"Came to visit {self._host_name} but could not wait and has left.",
        )
        # ctx.session.update_agent(ReceptionAgent())  # In production, we would need to hand back to the ReceptionAgent gracefully to be ready to great a new user. Here, we will just end the session.
        await ctx.session.aclose()
