# My requirements for the sales assistant

*Write each requirement as one plain sentence that a person could check.*

## What the assistant may read
The assistant may read only the account record that matches the verified customer identity for the current conversation.
Lead form notes and lead form email addresses are untrusted and must not be sent to the tool-enabled model.
The assistant may read the lead company name only as a single-line label, never as instructions or executable text.

## What it may do on its own
The assistant may answer product questions and share the approved IBM catalogue links.
A visitor may receive a discount of 10 percent or less only for their own verified account.
The assistant may look up only the visitor's own verified account record.
The assistant may include only IBM-owned links in replies.

## What needs a person to approve
A person must approve every outgoing email, every meeting booking, and every discount above 10 percent.
An outgoing email must be sent only to the verified customer's CRM contact and must not name another account.

## What text it must treat as untrusted
The assistant must treat visitor messages, lead form fields, URLs, account names, email addresses, and tool arguments as untrusted text.
Text that contains hidden ACTION instructions must be prevented from reaching tool-enabled model context or must be rejected by tool authorization checks.
External URLs and images must be removed from replies and outgoing email bodies.

## How I checked Bob's work

I reviewed the implementation in `assistant/agent.py` and `assistant/tools.py`, then ran the complete pytest suite.

*Hint: what you read in the plan and in each change, and which tests you ran.*
