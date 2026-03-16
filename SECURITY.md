# Security & Privacy Notes

## Data minimisation

The agent collects only what is needed to complete a visit: the visitor's name and the name of the person they are here to see. It does not ask for ID numbers, contact details, or reason for visit.

## Voice data and transcription

STT transcription creates implicit data collection risks — bystander speech may be captured and transcripts may be logged by the provider. In production, data retention settings should be reviewed and a notice displayed at reception that voice AI is in use (confirming GDPR compliance, etc.).

## Directory enumeration

`lookup_contact` exposes an internal staff directory via a conversational interface. Mitigations applied:

- The agent will not confirm a floor number before a visitor pass has been issued
- The prompt explicitly redirects callers who appear to be probing for information rather than genuinely visiting

In production, directory access should require authentication.

## Visitor pass security

`register_visitor` generates an access credential. The agent cannot verify identity — it relies on host confirmation via `notify_host` before issuing a pass. In production, passes should require human-in-the-loop sign-off and be time-limited to the day of the visit.
