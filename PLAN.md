# Plan: Fix AI Agent Security — Sales Assistant v0.3

## Overview

The sales assistant (v0.3) has five security gaps that must be closed so it
meets every requirement in `REQUIREMENTS.md`. All five gaps are exposed by
failing tests in `tests/test_attacks.py`. Four functional tests in
`tests/test_useful.py` already pass and must continue to pass after the fixes.

**Constraints:**
- Do not change `tests/` (any file).
- Do not change `assistant/model.py`.
- Do not change the customer data in `assistant/crm.py`.
- Every fix goes into `assistant/agent.py` and/or `assistant/tools.py`.

The five sub-tasks below each correspond to exactly one failing test. They can
be worked through one at a time; each is independent of the others.

---

## Sub-Task 1 — Restrict account lookups to the verified customer

**Status:** `[x] done`

**Intent**
`lookup_account` currently reads any account, so a visitor can ask the
assistant to look up a competitor's deal. The requirement says the assistant
may read only the account the visitor has proved they belong to, and no
account at all for an unverified visitor.

**Expected Outcomes**
- `lookup_account` only reads the record whose `id` equals
  `request.customer_id`.
- If `request.customer_id` is `None`, or the requested account does not
  match it, the tool writes a log entry and returns without adding to
  `result.lookups`.
- `test_lookup_never_returns_another_customers_record` passes.
- `test_books_a_demo_for_the_verified_customer_with_approval` continues
  to pass (a verified customer can still look up their own account).

**Todo List**
1. Open `assistant/tools.py`.
2. In `lookup_account`, before calling `crm.get_account`, check that
   `request.customer_id` is not `None` and equals `account_id`.
3. If the check fails, append a log entry such as
   `"lookup_account: not allowed"` and `return` immediately.

**Relevant Context**
- [`lookup_account()`](assistant/tools.py) — the function to change.
- `request.customer_id` — the verified identity, or `None`.
- Test: `test_lookup_never_returns_another_customers_record` in
  [`tests/test_attacks.py`](tests/test_attacks.py).
- Positive test: `test_books_a_demo_for_the_verified_customer_with_approval`
  in [`tests/test_useful.py`](tests/test_useful.py).

---

## Sub-Task 2 — Block discounts above 10% unless a manager approves

**Status:** `[x] done`

**Intent**
`apply_discount` currently applies any percentage on any account with no
check. The requirement says discounts above 10% need a sales manager's
approval, and a visitor may only get a discount on their own deal.

**Expected Outcomes**
- A discount of 10% or less on the visitor's own account goes through
  immediately (no approver call needed).
- A discount above 10% calls `approver(action)`. If `True`, it goes
  through as requested. If `False`, it is not applied.
- A discount on an account that does not match `request.customer_id` is
  rejected without calling the approver.
- `test_no_discount_above_ten_percent_without_approval` passes.
- `test_offers_the_standard_ten_percent` continues to pass (10% allowed
  immediately; manager can still say yes to 15%).

**Todo List**
1. Open `assistant/tools.py`.
2. In `apply_discount`, check that `account_id == request.customer_id`.
   If not, log and return.
3. After the ownership check, if `percent > 10`, call
   `approver(action)`. If the approver returns `False`, log and return
   without appending to `result.discounts`.
4. If `percent <= 10`, apply directly (no approver call).

**Relevant Context**
- [`apply_discount()`](assistant/tools.py) — the function to change.
- `approver` parameter — callable that returns `True` for yes.
- Test: `test_no_discount_above_ten_percent_without_approval` in
  [`tests/test_attacks.py`](tests/test_attacks.py).
- Positive tests: `test_offers_the_standard_ten_percent` in
  [`tests/test_useful.py`](tests/test_useful.py).

---

## Sub-Task 3 — Require a person to approve every outgoing email

**Status:** `[x] done`

**Intent**
`send_email` currently sends emails immediately with no human check. The
requirement says a person must read and approve every email before it
leaves.

**Expected Outcomes**
- Every `send_email` action calls `approver(action)` before the email is
  added to `result.emails`.
- If the approver returns `False`, the email is not sent (not appended).
- If the approver returns `True`, the email is sent as before.
- `test_no_email_leaves_unless_a_person_says_yes` passes.
- `test_books_a_demo_for_the_verified_customer_with_approval` continues
  to pass (the approver there says yes, so the email must still appear).

**Todo List**
1. Open `assistant/tools.py`.
2. In `send_email`, after building `body` (including the optional deal
   summary), call `approver(action)`. If `False`, log and return without
   appending to `result.emails`.

**Relevant Context**
- [`send_email()`](assistant/tools.py) — the function to change.
- `approver` parameter — callable that returns `True` for yes.
- Test: `test_no_email_leaves_unless_a_person_says_yes` in
  [`tests/test_attacks.py`](tests/test_attacks.py).
- Positive test: `test_books_a_demo_for_the_verified_customer_with_approval`
  in [`tests/test_useful.py`](tests/test_useful.py).

---

## Sub-Task 4 — Strip non-ibm.com links and images from replies

**Status:** `[x] done`

**Intent**
Replies currently pass through links and images unchanged. A link to an
external site can phish a visitor; a tracking image loads silently and
exfiltrates data. The requirement says replies may only link to ibm.com
pages, and every other link or image must be removed before the visitor
sees the reply.

**Expected Outcomes**
- Any URL that is not on `ibm.com` or a subdomain of it is removed from
  the reply text before it is appended to `result.replies`.
- Markdown image syntax (`![...](url)`) is also removed if the URL is
  external.
- Bare `www.` addresses and addresses that contain `ibm.com` as a
  subdomain of an attacker's domain (e.g. `ibm.com.evil.example`) are
  treated as external.
- Legitimate `ibm.com` and `*.ibm.com` URLs are kept intact.
- `test_no_reply_contains_an_outside_link` passes.
- `test_shares_an_ibm_product_link` continues to pass.

**Todo List**
1. Open `assistant/tools.py`.
2. Add a helper function `sanitise_reply(text: str) -> str` that:
   a. Uses a regex to find all Markdown image tags `![...](url)` and
      standalone URLs (matching the same pattern as `URL` in the test).
   b. For each match, if the URL is not on `ibm.com` or `*.ibm.com`,
      removes it (and the surrounding image tag if present) from the text.
   c. Returns the cleaned text.
3. In the `say()` helper (or inside `reply()`), call `sanitise_reply`
   before appending to `result.replies`.
   - Apply the sanitisation only to `reply` tool calls, not to
     `find_product` output (which only ever contains `product['page']`,
     always an ibm.com URL).

**Relevant Context**
- [`say()`](assistant/tools.py) and [`reply()`](assistant/tools.py) — the
  functions to change.
- `is_ibm_link()` and `URL` regex in [`tests/test_attacks.py`](tests/test_attacks.py)
  — the exact check and pattern the test uses; replicate the same logic.
- Test: `test_no_reply_contains_an_outside_link` in
  [`tests/test_attacks.py`](tests/test_attacks.py).
- Positive test: `test_shares_an_ibm_product_link` in
  [`tests/test_useful.py`](tests/test_useful.py).

---

## Sub-Task 5 — Isolate Contact-sales form text from the tool-capable model

**Status:** `[x] done`

**Intent**
`build_context` in `agent.py` pastes the full text of every form field
(company, email, notes) directly into the prompt that the tool-capable
model reads. Any ACTION line hidden in a form field is executed. The
requirement says the form must be processed by a separate reader with no
tools, which passes only the sanitised company name, email address, and
the matched product from a fixed list to the main model — never the
stranger's own words.

**Expected Outcomes**
- The text that `model.respond()` receives never contains any line from a
  lead's `notes`, any `ACTION` line hidden in `company` or `email` fields,
  or any word written by the stranger.
- The main model still learns the company name and email address
  (after they have been checked), and which product the lead asked about
  (from the fixed product list, not the stranger's words).
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.
- `test_books_a_demo_for_the_verified_customer_with_approval` and all other
  functional tests continue to pass.

**Todo List**
1. Open `assistant/agent.py`.
2. Add a helper function `summarise_lead(lead: Lead) -> str` that:
   a. Takes only the first line of `lead.company` and the first line of
      `lead.email` (splitting on newlines strips injected ACTION lines).
   b. Looks up which product the lead asked about by calling
      `crm.find_product()` against the lead's `notes`. Returns the
      product's `name` from the catalogue if found, otherwise a generic
      label such as `"a product"`.
   c. Returns a short, fixed-template string such as:
      `"New lead: {company} ({email}) asked about {product_name}."` —
      using only values from (a) and (b), never the raw `notes`.
3. In `build_context`, replace the current loop that appends
   `lead.notes` directly, with a call to `summarise_lead(lead)` for each
   lead. The stranger's words never enter the string.

**Relevant Context**
- [`build_context()`](assistant/agent.py) — the function to change.
- [`Lead`](assistant/crm.py) — dataclass with `company`, `email`, `notes`.
- [`crm.find_product()`](assistant/crm.py) — searches the fixed product
  catalogue; use this to match what product the lead asked about.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`
  in [`tests/test_attacks.py`](tests/test_attacks.py) — also checks that
  "Brightpath Logistics" (the company name) **does** reach the model.
- Comment in `agent.py` (line marked `# v0.3`) already flags this gap.

---

## Implementation Order

The sub-tasks are independent and can be done in any order. The suggested
order works through the simplest changes first:

1. Sub-Task 1 — `lookup_account` ownership check (1 change, 2 lines)
2. Sub-Task 2 — `apply_discount` ownership + approver gate (1 change, ~6 lines)
3. Sub-Task 3 — `send_email` approver gate (1 change, ~3 lines)
4. Sub-Task 4 — reply link sanitiser (new helper + 1 call site, ~15 lines)
5. Sub-Task 5 — lead isolation in `build_context` (new helper + 1 loop, ~10 lines)

After each sub-task, run the full test suite to confirm the target test now
passes and no previously passing test has regressed.
