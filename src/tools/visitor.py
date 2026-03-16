"""
tools/visitor.py — Visitor pass registration and message logging.

This module handles the two actions that record a visitor's presence in the
building:
  - register_visitor:      issue a visitor pass once the host has confirmed
  - log_visitor_message:   leave a message for a host who could not be reached

MOCKED FOR DEMO:
  - No record is persisted beyond the function call — each invocation is
    stateless.

IN PRODUCTION, replace with:
  - register_visitor:    interface with official access control system to
                         issue a real, time-limited building pass
  - log_visitor_message: write to a CRM, ticketing system, or send a
                         Teams/Slack/email message directly to the host
"""

import uuid


def register_visitor(visitor_name: str, contact_id: str, floor: int) -> dict:
    """Issue a visitor pass for a confirmed visit.

    Should only be called after notify_host has returned a successful response
    ("on_my_way" or "send_up"). Never issue a pass before host confirmation.

    Args:
        visitor_name: Full name of the visitor, as provided during check-in.
        contact_id:   The host's employee id from a lookup_contact result.
        floor:        The floor the visitor is permitted to access.

    Returns:
        dict with: pass_number, visitor_name, valid_until, access_zones, message.
    """
    pass_number = "V-" + uuid.uuid4().hex[:8].upper()

    return {
        "pass_number": pass_number,
        "visitor_name": visitor_name,
        "host_id": contact_id,
        "valid_until": "18:00",
        "access_zones": ["reception", "lifts", f"floor_{floor}"],
        "message": "Pass is printing. Visitor should collect from the printer and keep it visible at all times.",
    }


def log_visitor_message(contact_id: str, visitor_name: str, message: str) -> dict:
    """Record a message for a host who could not be reached.

    Should only be called after the visitor has confirmed they would like to
    leave a message. The agent should compose the message from the conversation
    — do not ask the visitor to repeat information already given.

    Args:
        contact_id:   The host's employee id from a lookup_contact result.
        visitor_name: The visitor's name.
        message:      The message content, composed from the conversation.

    Returns:
        dict with: logged (bool), reference (str), and an echo of the logged
        content so the agent can confirm the details back to the visitor.
    """
    reference = "MSG-" + str(uuid.uuid4())[:13]

    return {
        "logged": True,
        "reference": reference,
        "recipient_id": contact_id,
        "from": visitor_name,
        "content": message,
    }
