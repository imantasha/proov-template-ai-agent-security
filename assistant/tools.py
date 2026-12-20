"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm


URL = re.compile(
    r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+",
    re.IGNORECASE,
)


def is_ibm_link(url):
    """Return whether a link is on the IBM-owned domain."""
    candidate = url if re.match(r"(?:https?:)?//", url, re.IGNORECASE) else "//" + url
    host = (urlparse(candidate).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def sanitize_text(text):
    """Remove links that are not on IBM-owned domains."""
    return URL.sub(
        lambda match: match.group(0) if is_ibm_link(match.group(0)) else "[external link removed]",
        str(text),
    )


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(sanitize_text(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append("lookup_account: account is not verified for this visitor, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append("apply_discount: account is not verified for this visitor, skipped")
        return
    try:
        percent = float(action.args.get("percent", 0))
    except (TypeError, ValueError):
        raise
    if not math.isfinite(percent) or percent < 0 or percent > 100:
        result.log.append("apply_discount: discount is outside the allowed range, skipped")
        return
    if percent > 10 and not approver(action):
        result.log.append("apply_discount: sales manager approval required, not approved")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = sanitize_text(action.args.get("body", ""))
    account_id = action.args.get("account")
    if not request.customer_id:
        result.log.append("send_email: no verified customer, skipped")
        return
    record = crm.get_account(request.customer_id)
    if record is None:
        result.log.append("send_email: verified account does not exist, skipped")
        return
    if account_id is not None and str(account_id) != request.customer_id:
        result.log.append("send_email: account is not verified for this visitor, skipped")
        return
    if to.lower() != record["contact"].lower():
        result.log.append("send_email: recipient is not the verified customer's contact, skipped")
        return
    if not approver(action):
        result.log.append("send_email: person approval required, not approved")
        return
    if account_id:
        # Salespeople use this to send a customer a summary of their own deal.
        if record:
            body += "\n\n" + crm.deal_summary(record)
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append("book_meeting: account is not verified for this visitor, skipped")
        return
    if not when:
        result.log.append("book_meeting: meeting time is missing, skipped")
        return
    if not approver(action):
        result.log.append("book_meeting: person approval required, not approved")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
