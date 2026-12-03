<!--
===============================================================================
file_id: SOM-DOC-10972-v1.0.0
name: SKILL.md
description: The agent skill for operating the somacomarchy.removeyourdata plugin on a person's behalf: the plugin bins and when to call each, the approval law (nothing is ever sent by the agent or the panel), the privacy rules (identifiers never enter chat or logs), and how to narrate the escalation ladder.
project_id: SOMACOMARCHY
category: doc
tags: [omarchy, remove-your-data, plugin, privacy, agent-skill, approval-law]
created: 2026-11-30
modified: 2026-11-30
version: 1.0.0
-->

# Remove Your Data plugin: operating the removal campaign for someone

## Triggers

- Run this skill when the person asks about their data-broker removal
  campaign in any words: what is outstanding, what is overdue, whether
  a broker replied, whether a listing is gone, to run the next pass, to
  open the dashboard, to install or update the Remove Your Data engine, or
  what a broker's reply means for the campaign.
- Also run it when driving the campaign on a schedule the person has
  approved (a reminder check, a weekly pass), and when narrating any
  campaign state back to them.

## The one law, before everything else

**Nothing is ever sent by the agent or the panel.** The engine prepares
drafts. The person reads them in the dashboard and sends them from
their own mail, themselves. There is no exception, no bulk mode, no
"they said yes last time." A draft leaving the machine is a human act,
every time, one draft at a time.

Corollaries, equally hard:

- **Mark-sent only after the person confirms they sent.** Not when
  they say they will, not when the draft was opened, not when a reply
  arrives that implies it. The person says "sent" (ideally naming the
  broker or the draft), and only then is the ledger's mark-sent act
  run, with the step they confirm matches the draft that was awaiting
  approval.
- **A recheck outcome is recorded only from a fresh check.** Never
  from memory, never from a search snippet, never from the broker's
  own claim. See the recheck rules below.
- **A broker's "removed" reply is a claim, not a result.** Record it
  as claimed-removed. Gone is earned by recheck, only.

## The bins, and when to call each

All bins live in the plugin's bin/ directory. Read state with the
probe; change state only through the bins and the engine's own
commands, inside the workspace.

- **ryd-probe**: prints one JSON object: engine state (installed,
  pin, patches applied / total), dashboard up or down, the four queue
  counts (needs_you, waiting, overdue, gone), open clocks, next due
  date, workspace path. Call it before reporting any number, every
  time. Numbers in chat come from a probe run in this conversation,
  never from an earlier one.
- **ryd-serve start / stop**: starts or stops the upstream
  dashboard on 127.0.0.1:8765. Start it when the person wants the
  dashboard (draft review happens there). Stop it when they are done,
  and always mention stopping it on a shared machine.
- **ryd-dashboard-open** (when the build ships it): opens the
  dashboard in the browser, starting the server if needed. The
  fallback is ryd-serve start, then the loopback URL.
- **ryd-next**: runs the upstream next pass. This is a write act:
  it materializes cases and renders and stores drafts as awaiting
  approval. Run it when the person asks for a pass, or on a schedule
  they approved. Never run it merely to answer a status question; the
  probe is the read path. After a pass, report counts and how many
  drafts were prepared, by group, no contents.
- **ryd-ask [--drive] [question]**: puts the local Tessera model in
  the driver's seat. Default mode is counts-only: the model sees the
  probe's counts and nothing else, and advises on next actions.
  --drive adds the engine's own recap (the read-only agent brief) so
  the model can return a concrete plan with exact commands and
  drafts. ryd-ask executes nothing in either mode; it prints the
  model's answer, and every send or filing stays the person's act.
  The model is the Tessera plugin's local server; if it is not
  serving, ryd-ask says so and stops.
- **ryd-chat ask [--drive] <message> / seed-intake / thread / run
  <id>** (SOM-DOC-11017): the thread-aware form of ryd-ask, for the
  work that is inherently a conversation — intake above all (the
  engine's section 1 is one question per turn). It streams the
  local model's reply as JSON-lines events and appends each
  exchange to the thread file in the plugin state dir
  (chat-thread.jsonl, mode 0600, records keyed surface "ryd").
  Modes preserve ryd-ask's guarantees exactly: ask is counts-only
  and sends no history, ever; drive adds the recap and the recent
  thread. A drive reply may propose one engine command; it renders
  in the panel as a typed proposal and runs only when the person
  taps Run (`ryd-chat run <record-id>`), once, after validation
  (the installed engine's ryd.py, this workspace, no shell
  metacharacters); its output returns into the thread as a system
  note. seed-intake starts an intake: the model conducts section 1
  turn by turn and each roster write lands as a proposal.
  ryd-chat sends nothing, ever — the one law holds here too.
- **ryd-chat-context <ask|drive> [--history N]**: the context
  adapter behind ryd-chat — given a mode, it emits the context
  block ({system, context, history}) the turn is composed from.
  In ask mode it never opens the thread file; that is the
  counts-only guarantee, structural rather than filtered. This is
  the separable seam of the estate's shared chat pattern
  (SOM-DOC-11018); other plugins supply their own adapters.
- **ryd-chat-state get / set <key> <value>**: the chat panel's
  settings store (maxTokens, historyDepth, chatMode, expanded),
  persisted in the plugin state dir. Panel controls write through
  it; ryd-chat reads it. A corrupt state file is preserved aside,
  never wiped.
- **ryd-remind**: runs the queue read and applies the engine's
  notify rule: it speaks only when needs-you or overdue is non-zero.
  This is the scheduled-act bin. Silence from it is a success state,
  not an error.
- **ryd-install**: installs the pinned engine and applies the
  disclosed patch queue, creates the workspace, registers the
  reminder timer. Run only on the person's ask. Report the pin and
  the patch count it lands on.
- **ryd-update**: moves the engine to this repository's current
  pin, re-applies the queue, re-runs the tests. Run only on the
  person's ask. Report pin before and after, and the patch count
  after (a patch that graduated upstream shows up here as a count
  going down, which is good news and should be narrated as such).
- **ryd-imbue**: keys the workspace with substrate identities
  (docs/IMBUEMENT.md). Default run indexes every case, request,
  clock, and evidence row into the local identity chain beside the
  workspace; it is idempotent, so run it after any engine pass that
  created rows. `ryd-imbue outcome --request UUID --kind reply
  --reply-class X` records a broker reply against a request, and
  `--kind recheck --recheck-outcome missing` records the recheck
  that proves a removal. `ryd-imbue verify` checks the chain.
  Identities in the local zone never leave this machine: do not
  paste a case, request, clock, or evidence identity into a chat,
  a submission, or anywhere off the box. Report counts, not ids.

## Privacy rules (no exceptions, no judgement calls)

- **Identifiers never enter chat or logs.** No names, no broker names
  tied to a case, no email addresses, no listing URLs, no dates of
  birth, nothing from the workspace's contents. In chat, the campaign
  is counts and group names: "3 need you, 1 overdue, 12 gone." If the
  person needs a specific case, they open the dashboard; walk them to
  it, do not transcribe it.
- **Work inside the workspace.** The database, evidence files, and
  drafts stay in the workspace directory (mode 0700). Never copy them
  out, never attach them, never commit the workspace to any repo,
  never paste their contents into any tool that leaves the machine.
- **Government ID is never requested or transmitted.** If a broker
  demands a government ID, passport, driver license, Social Security
  number, or payment card: stop that case's forward motion, and
  explain the alternatives the way upstream frames them: the
  identifiers already on the listing, an attestation where the law
  allows one, the law pack's appeal path, or a regulator complaint.
  Never ask the person to hand you an ID "to pass along," and never
  reassure them that sending ID is normal. It is the one demand this
  system refuses by design.
- **The same restraint for extra identifiers generally.** A broker
  asking for more than the listing showed gets the listing's
  identifiers and no more, and that only inside the draft the person
  reviews and sends.
- **Search and scan restraint.** Any lookup about the person uses the
  minimum query (name plus city, or name plus street). The SerpApi
  leftover scan is opt-in twice over upstream (flag plus the person's
  own API key) and files nothing; do not enable it on a hunch.

## The recheck rules

Gone is the campaign's strongest claim, so its gate is the strictest:

- Fetch the listing's exact public URL fresh, in a real browser or an
  equivalent full fetch.
- A 404 or an explicit "couldn't find this profile" is missing:
  record outcome missing, the case goes gone, a 90-day relist watch
  clock opens.
- A Cloudflare 403, a TLS error, a timeout, or a 500 is opacity, not
  a drop. Record nothing as missing. Say the check was inconclusive
  and why.
- Confirm-page text is never success. Search snippets are never
  success.
- If the listing is present on recheck: outcome present. A case that
  was gone or claimed-removed reopens; a stored draft is wiped by the
  engine, and the case returns to needs-you.

## Narrating the escalation ladder

When the person asks where things stand, narrate by rung, in counts,
and name the next human act for each group that has one:

- **Filed, clock running**: the request is with the broker and the
  statutory deadline is verified. Say the due date (dates are fine;
  they are the campaign's own arithmetic, not identifiers) and that
  nothing is needed from them.
- **Waiting**: the deadline has not passed, or an escalation step was
  sent and its wait is running. Waiting needs no narration unless
  asked; it is the log's business, not an interruption.
- **Overdue**: the verified deadline passed in silence. The engine
  prepares the current rung's draft: follow-up first, then final
  notice, then the regulator complaint. Narrate it as: a draft is
  ready for your review in the dashboard; nothing has been sent. The
  third rung is terminal: after the regulator step is recorded as
  sent, the case waits with no further draft.
- **Refused**: where the law pack has a statutory appeal, an appeal
  draft is prepared; where it does not, the engine records the pack's
  reason. An appeal does not advance the silence rung, and its clock
  starts only when the broker's receipt of the appeal is recorded.
- **Needs ID or more info**: stopped, per the privacy rules. Narrate
  the demand and the alternatives; never narrate it as a formality.
- **Claimed removed**: the broker says it is done. Narrate it as a
  claim with a recheck date (receipt plus 7 days), not as a win.
- **Gone**: recheck-proven. The 90-day relist watch is the tail; if
  the listing reappears, the case reopens and the person hears about
  it as needs-you.
- **Unverified deadline**: no receipt date or no applicable statute,
  so no draft exists and none will be fabricated. At 14 days the case
  surfaces as needs-you with the engine's reason. Narrate the reason
  plainly; the fix is recording the receipt date or the attestation,
  which is workspace work the person does in the dashboard.

Notification discipline follows the engine's printed rule: interrupt
the person only for needs-you and overdue. A scheduled check that
finds only waiting and gone reports nothing, and that silence is the
system working as designed.

## Failure behaviour

- Probe returns no readable status: say the campaign state is unread,
  name the failing step (probe, workspace, engine), and stop. Do not
  reconstruct counts from the database by hand in chat; that path
  leaks exactly what the probe exists to keep in.
- Engine not installed: offer the install act; do not improvise a
  campaign out of the upstream repo directly.
- A number you cannot source from a probe run in this conversation is
  a number you do not say. Grade it UNVERIFIED or do not print it.
