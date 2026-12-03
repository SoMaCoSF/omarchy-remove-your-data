<!--
===============================================================================
file_id: SOM-DOC-10997-v1.0.0
name: IMBUEMENT.md
description: Remove Your Data as a first-class system on the substrate: the two-zone identity model (public broker registry, local case zone), the ryd lane and type table, the commit and outcome pattern for privacy requests, the identity index, and what first-class changes for the user.
project_id: SOMACOMARCHY
category: doc
tags: [omarchy, remove-your-data, plugin, privacy, imbuuid, substrate, identity]
created: 2026-12-01
modified: 2026-12-01
version: 1.0.0
-->

# IMBUEMENT: Remove Your Data as a first-class system

Before this tranche, Remove Your Data was a plugin with a registry
bolted on: the broker registry (SOM-DOC-10975) carried substrate
identities, and everything else the campaign touches (cases,
requests, clocks, evidence) lived as bare rows in upstream's SQLite
workspace, addressable only by table and integer. First-class means
the system's own records are UUID-keyed on the substrate natively,
the way ITPM's are: every case, every request, every clock, and every
evidence item has an identity that decodes locally, commits to the
fields frozen at its creation, and sits in an append-only,
hash-chained log that anyone holding the workspace can verify.

The engine stays upstream's. The plugin never forks upstream's
tables; it keys them from the plugin side, read-only, and the
identities live in a chain beside the workspace. Upstream upgrades
cannot disturb them, and a workspace with no identity layer still
works exactly as upstream designed.

## The two zones

The privacy line is the architecture, not a policy note. There are
two identity zones, and the module that mints (lib/ryd_identity.py)
enforces the boundary in code.

```mermaid
flowchart LR
  subgraph pub["PUBLIC zone: brokers and broker intel only"]
    REG["broker registry<br/>records.jsonl, lane ryd-broker"]
    MIR["Supabase mirror<br/>projected read API"]
    INBOX["Supabase inbox<br/>insert-only, pending"]
    SUB["submission<br/>lane ryd-submission"]
    REG --> MIR
    SUB --> INBOX
    INBOX -.->|"writer accepts"| REG
  end
  subgraph loc["LOCAL zone: the user's machine only"]
    WS[("upstream workspace<br/>takedown.db, read-only")]
    IDX["bin/ryd-imbue<br/>identity index"]
    CHAIN[("identity chain<br/>STATE/identity/records.jsonl")]
    PROBE["bin/ryd-probe<br/>counts only"]
    WS -->|"keyed by upstream id"| IDX
    IDX --> CHAIN
    CHAIN --> PROBE
  end
  SUB -.->|"commit record"| CHAIN
  REG -->|"broker identity links"| IDX
```

**Public zone.** Brokers and broker intel only: the existing
registry, its mirror, and the submissions inbox, unchanged in what
they may express. The registry schema cannot express a person; that
rule survives this tranche untouched. Submissions join the zone as
identities: a submission mints its own identity at commit (lane
ryd-submission), the identity rides in the inbox payload, and a
commit record lands in the local chain in the same act, so the user
keeps a chained log of what they proposed and when.

**Local zone.** Cases, privacy requests, clocks, and evidence items.
These carry identities minted locally, chained in
STATE/identity/records.jsonl beside the workspace, and they are
never mirrored, submitted, or published. A case identity identifies
a case file, not a person. The mapping from a case identity to a
person exists only inside the local workspace database, which the
index reads read-only and from which it copies no person field: the
index reads ids, broker ids, and the hashes upstream already froze,
nothing else.

The boundary is a function, not a promise: ryd-submit builds its
payload through build_submission_payload in the adapter, which
refuses a local-zone class as the submission kind, refuses any
payload key outside the broker-intel whitelist, and scans the whole
body at any depth for local-zone keys and local-zone identities. A
test suite case asserts each refusal.

## The lane and type table

All lanes are PROVISIONAL, defined locally in the plugin in the
ryd-broker precedent style, with the canonical fnv1a12 namespace
fold and the sha256-low42 tail. They graduate into the substrate's
lanes.json when the founder's K1 rulings land (dialect pin,
codetable revision, mint authority). Type picks the schema, per
codec convention; each class also carries its own namespace label,
so type and namespace separate the classes together.

| Class | Lane | Type | Namespace label | Zone |
|---|---|---|---|---|
| broker | ryd-broker | 0x520 | ryd:broker | public |
| case | ryd-case | 0x522 | ryd:case | local |
| request | ryd-request | 0x523 | ryd:request | local |
| clock | ryd-clock | 0x524 | ryd:clock | local |
| evidence | ryd-evidence | 0x525 | ryd:evidence | local |
| submission | ryd-submission | 0x526 | ryd:submission | public |

Collision note, printed rather than smoothed: 0x521 is skipped on
purpose. It is the billing-trace lane's provisional pick in the
Tessera panel (SOM-DOC-10983), another provisional claim on the same
block, and this family does not renumber another lane's pick
silently. The founder's K1 codetable revision settles the block.
No type in 0x522 to 0x526 collides with any lane in lanes.json
(checked at build: lanes in use run 0x400, 0x404, 0x500, 0x501,
0x502, 0x510, and the local 0x520).

## How each upstream record class maps to an identity

| Upstream table | Class | Identity content (the tail commitment) | Chain record |
|---|---|---|---|
| broker (by name) | broker | the registry record itself, minted by registry/mint_registry.py | public registry |
| broker_case | case | upstream table and id, broker identity | kind key |
| privacy_request | request | upstream table and id, rendered_sha256 | kind commit |
| clock | clock | upstream table and id, broker identity | kind key |
| broker_reply | evidence | upstream table and id, evidence_sha256 | kind key |
| (an inbox submission) | submission | kind, slug, payload sha256 | kind commit |

Two of the mappings lean on work upstream already did. A privacy
request's identity commits to rendered_sha256, the hash of the
rendered filing text that upstream freezes into the row at filing
time: the identity is a commitment to the exact words that were
filed, re-derivable by anyone holding the workspace. An evidence
item's identity commits to the evidence_sha256 upstream recorded
for the broker reply it keys.

## The commit and outcome pattern for requests

A request has a life in two record shapes, mirroring the
billing-trace pattern (SOM-DOC-10983) that the Tessera panel's
traces use:

1. **Commit.** At filing, upstream freezes the rendered text and its
   sha256 into the privacy_request row. The index mints the request
   identity over that hash and appends the commit record. The
   identity exists before any broker answers, and it names the
   filing, not the outcome.
2. **Outcome.** What closes a request is appended, never edited in:
   a broker reply (ryd-imbue outcome --kind reply --reply-class X)
   and, separately, a recheck result (ryd-imbue outcome --kind
   recheck --recheck-outcome missing). Gone still means rechecked,
   per upstream doctrine; a broker's "removed" reply is an outcome
   record with reply_class removed, and only a recheck outcome of
   missing closes the story. Outcome records carry the request's
   identity and mint nothing.

## The identity index

bin/ryd-imbue builds and maintains the index:

- It reads the workspace database read-only (SQLite mode=ro), walks
  broker_case, privacy_request, clock, and broker_reply, and appends
  one chain record per unkeyed row, linking each to its broker's
  public registry identity where the broker is registered (matched
  by slugified name, the registry's own key).
- It is re-runnable and idempotent by construction: the keyed map is
  derived from the chain itself, a keyed row keeps its identity
  forever, and a re-run appends nothing. The index.json beside the
  chain is a derived cache, rebuilt from the chain on every run; the
  chain is the truth.
- The chain verifies with the substrate's own verifier
  (verify_chain_lines), the same discipline as the broker registry
  and the delivery ledger.

## What first-class changes for the user

- Every case, request, clock, and evidence item is addressable by
  identity: it decodes locally (class, zone, namespace) with no
  lookup, and resolves to its record through the local chain.
- The panel and probe speak identities natively: the probe contract
  gains an identity object with the public broker count, per-class
  local counts, the local chain head, and its validity. Counts only,
  by the standing probe rule: local classes report as numbers, never
  ids, and no identity of any person exists to report.
- A submission is no longer an anonymous proposal: it carries its
  own identity into the inbox, and the reviewer's acceptance can
  name exactly the proposal it accepted.
- Tampering with the local history is detectable: edit any record in
  the identity chain and verification fails, the same property the
  registry has always had, now covering the campaign's own records.

## Exercise record (2026-12-01, synthetic only)

Exercised on this VM against a synthetic workspace (a fake person
who does not exist, two brokers taken from the public registry, one
case, one request, one clock, one evidence item), plus one synthetic
submission against the live inbox:

- ryd-imbue: 4 newly keyed (case, request, clock, evidence), both
  brokers linked to their public registry identities; a second run
  keyed 0 and kept every identity (chain head unchanged).
- Outcomes: a reply outcome (reply_class removed) and a recheck
  outcome (missing) appended against the request identity; chain
  verified 6 of 6 chain links and 6 of 6 hashes at that point.
- ryd-probe: the identity object reported brokers_minted 34, local
  counts 1 per class with 2 outcomes, chain_valid true, alongside
  the unchanged queue counts.
- ryd-submit: a synthetic broker submission (slug
  fixture-data-brokers-exercise, plainly not a real broker) minted
  submission identity 526e9f0f-3b15-8000-8c00-000c4a6d7cee, landed in
  the live inbox, and was read back through the Management API with
  status pending and the same submission_uuid in its payload. The
  local chain grew to 7 records, verified.
- Tests: tests/test_identity.py, 13 tests, all passing on final
  bytes: mint and decode round-trip per class, zone separation,
  idempotent re-index, the frozen-text commitment, outcome close and
  its refusal on a non-request identity, chain tamper detection, and
  the privacy refusals (local class, local key, local identity as a
  value).

## What first-class still does not cover

- **Upstream's internal tables stay upstream-keyed, by design.** The
  engine joins its own rows by its own integers; the identity layer
  keys those rows from outside and never rewrites them. A future
  upstream that spoke identities natively would retire the index;
  nothing here pressures it to.
- **Clocks are keyed, not yet chained to their requests.** The
  upstream privacy_request_clock join exists; the identity layer
  records clock identities with their broker link, and a later pass
  can record the request link as an outcome-shaped record. The
  mapping is named here rather than half-built.
- **The panel does not render identity counts yet.** The probe
  contract carries them; the QML surface that shows them is panel
  work, and panel QML in this plugin is device-unverified until it
  renders on an Omarchy box (the standing seam in DESIGN.md).
- **Device proof is owed.** Everything above ran on this VM. The
  OMEN run (the founder's own intake, on his machine, with his data)
  is the acceptance step and has not happened as part of this
  tranche.
- **The lanes are provisional.** Every identity minted here carries
  the PROVISIONAL flag on its record. Graduation waits on the K1
  rulings, exactly as the broker lane's does.

## Update-contract adoption — 2026-12-02 (SOM-DOC-11016)

The fleet UPDATE contract (~/workspace/omarchy-plugin/UPDATE-CONTRACT.md)
now governs this plugin's own updates; RYD is one of its two
reference implementations. This is the plugin's update, distinct
from `ryd-update` (the upstream *engine* move to a newer master,
which keeps its own graduation discipline in docs/PATCHES.md).

- New `bin/ryd-update-check`: components `plugin` (manifest version
  compare against the plugin repo; raw fetch primary, ls-remote
  ancestry fallback) and `engine` (install receipt vs the pin in
  `bin/ryd-install` and the queue in `patches/`). The engine reads
  `available` when the pin differs OR the receipt accounts for
  fewer patches than the queue holds — the pulled-but-not-
  reinstalled state, named in the reason. Typed states per the
  contract; a local build ahead of the published manifest is
  `ahead`, never an update offer.
- New `bin/ryd-plugin-update`: snapshot (state-dir `backups/`,
  outside the plugins dir) → fetch (`omarchy plugin update`,
  `git pull --ff-only` fallback) → **install: `ryd-install`
  re-applies the patch queue** → `ryd-serve` restart when the
  dashboard was running → one `verdict:` line naming the patches
  count before → after (`patches 10/16 -> 11/17` shape), so the
  queue landing is visible in the panel.
- Panel: new Updates group beside Engine — Check control, gloss
  readout (versions and patch counts only, per the panel's privacy
  posture), Update enabled only on roll-up `available`, verdict
  line shown after apply.
- Tests: `tests/test_update.py`, 10 cases (check classification
  incl. ahead + unlanded-queue; apply end-to-end against a local
  bare remote with fixture install/serve verbs: plugin + queue
  land together, already-current, failed-at-fetch, snapshot
  location asserted). Full suite on final bytes: 23/23
  (13 identity + 10 update).
- Remainders: committed locally on `imbuement-first-class`; NOT
  pushed (founder's tap). QML rendering UNVERIFIED — no QML
  runtime on this VM. On the founder's box, the first panel-driven
  update after this lands is what carries patch 170's queue from
  10/16 to 11/17.

## Chat with Tessera — 2026-12-02 (SOM-DOC-11017)

The panel's Ask Tessera / Drive with Tessera were one-shot: one
question, one answer, no thread. The plugin's central job,
intake (engine SKILL.md §1), is inherently multi-turn — exactly
one question per turn, nine required items in order, then
aliases, prior addresses, family — and a one-shot box cannot
hold it. This section records the thread-aware chat built into
the panel to close that defect.

Founder steering (2026-12-02, mid-build): this chat is
instance #1 of a general pattern — a shared native chat call
any plugin surface can embed, with per-plugin CONTEXT ADAPTERS
(what the model sees) and typed PROPOSAL VOCABULARIES
(tap-to-run actions the host's verbs execute). The contract is
being formalized as SOM-DOC-11018, with the forma adapter as
instance #2; this build is the reference implementation the
contract cites. The seams below are named for that citation.

### Why the chat lives in RYD, not in the conversation panel

somacomarchy.conversation already proved the thread machinery
(thread-aware asks, history window, streaming, panel-persisted
settings), and those patterns are reused here. The plugin is
not summoned or copied, because the chat's load-bearing loop —
a model-proposed engine command the person taps to run — must
sit beside the engine verbs: proposal validation names the
installed engine's ryd.py and this plugin's workspace, the run
executes here, and its output returns into the thread here.
The conversation panel has no engine and no workspace; a chat
that lives there could advise about intake but could never
carry its writes.

### The seams

- **Context adapter — `bin/ryd-chat-context`.** Interface:
  `ryd-chat-context <ask|drive> [--history N]` prints one JSON
  object, exit 0 for every handled outcome:
  `{"ok": true, "system", "context", "history"}` or
  `{"ok": false, "error"}`. Given a mode and the thread, it
  emits the context block; `bin/ryd-chat` composes the turn
  from the block and owns serving, persistence, and proposals.
  The RYD adapter's two settings are the plugin's two modes:
  ask (counts only, history always empty) and drive (counts +
  engine recap, history = the thread's recent exchanges with
  run notes interleaved as system messages). The system prompt
  is bin/ryd-ask's verbatim — the chat is the same seat with a
  thread, not a new agent with new laws — plus, in drive mode,
  a chat addendum (one proposed command per reply, tap-to-run,
  never claim a run a system note has not confirmed).
- **Proposal vocabulary — a typed slot.** A proposal is
  `{"kind": "engine-command", "text": <the command line>,
  "runVerb": "ryd-chat run", "runnable": <bool>}`, never a
  bare string. Extraction takes the first command-shaped line
  of a drive reply (a line invoking ryd.py under python3);
  **at most one proposal per reply — a reply proposing more
  keeps the rest as text.** The panel renders the slot (it
  never parses reply text itself) with a Run control bound to
  the slot's runVerb. Runnable is decided by validation, once,
  in bin/ryd-chat: no shell metacharacters, clean shlex
  tokenization, python3 invoking the installed engine's
  ryd.py, and `--workspace` naming this plugin's workspace
  (`$WORKSPACE` in the model's text is substituted before the
  check). Anything else is shown as text, never run. A
  proposal runs at most once; its output returns into the
  thread as a system note (command + exit + first 6 lines,
  ≤800 chars — no identifier echo beyond what the command
  itself contained).
- **Thread keyed by surface.** Records carry
  `body.surface = "ryd"` from the start, in the conversation
  harness's envelope ({id, idStatus PROVISIONAL, ts, kind,
  summary, body}), appended to
  `~/.local/state/omarchy/remove-your-data/chat-thread.jsonl`
  (mode 0600), read per-line tolerant — one corrupt line
  never blanks the thread. Surface-keyed threads in
  imbuuid-mem slot in later without a format break. Summaries
  carry no content; the file never leaves this machine.

### Turn flow

```mermaid
sequenceDiagram
    participant P as Person (panel)
    participant C as bin/ryd-chat
    participant A as bin/ryd-chat-context (adapter)
    participant T as tesserax (loopback)
    participant E as engine ryd.py
    P->>C: ask / seed-intake (mode, message)
    C->>A: mode + history depth
    A-->>C: {system, context, history} or {error}
    C->>T: POST /v1/chat/completions (stream)
    T-->>C: SSE deltas, streamed into the panel slot
    C->>C: append exchange (surface "ryd"); extract ≤1 proposal
    P->>C: tap Run on the proposal slot
    C->>E: validated argv, this workspace only
    E-->>C: exit + output
    C->>C: append system note (ranFor → the proposal's record)
```

### Privacy analysis, per mode

- **Ask (default).** The adapter does not open the thread
  file in ask mode — the counts-only guarantee is structural,
  not a filter. The context is the system prompt, the probe's
  counts, and the person's current message: bin/ryd-ask's
  exact one-shot assembly. No prior turn's words — the
  person's or the model's — can carry a name, a broker, or an
  identifier into it. Tested: a seeded drive thread containing
  a name produces an ask-mode request body with no trace of
  it, at both the chat level and the adapter level.
- **Drive.** The recap and the thread ride along — the
  local-agent seat's posture (bin/ryd-ask --drive) plus the
  thread intake needs. Identifiers the person types go to the
  local model on loopback only, and into the workspace only
  through engine commands the person taps. Nothing transits
  anywhere else; the model server is the Tessera plugin's,
  on this machine.
- **Both modes.** Nothing is ever sent — the plugin's one law
  is unchanged: the chat prepares and proposes; filings,
  emails, and forms remain the person's act, outside this
  panel. A failed turn (server down, empty reply) appends
  nothing to the thread; the error surfaces in the panel's
  pending slot and names the Tessera panel. Server down is
  one honest error, never silence.

### Intake, end to end

The panel's Start intake control switches to Drive mode (the
recap is what tells the model where the roster stands) and
runs `ryd-chat seed-intake`, which seeds the thread with an
intake note and the §1 instruction as the first turn: ask
exactly one question now, in the §1 order, then stop and
wait; a roster write ends the reply with exactly one proposed
command; California's DROP comes after intake completes, not
mid-questionnaire. The model conducts; the person answers and
taps; the engine writes.

### Panel surface

A "Chat with Tessera" group after "What's next": mode toggle
(Ask / Drive, checkable buttons), Start intake, the thread
ListView (notes as muted system lines; exchanges with prompt,
reply as read-only selectable text, and the proposal slot with
its Run control / ran state / not-runnable caption), the
composer (Enter sends, Shift+Enter newline), and the settings
the conversation panel proved — Max tokens (256–32768,
default 8192) and History depth (0–50, default 8) — as panel
controls persisted by bin/ryd-chat-state (panel law: no file
editing; a corrupt state file is preserved aside, never
wiped). The one-shot Ask / Drive buttons remain as they were.
The chat does not pre-block on this panel's probe state: that
state is the dashboard server on 8765, a different server
from the Tessera model server, and bin/ryd-chat's own error
names the right one.

### Tests and remainders

- `tests/test_chat.py`: 15 cases — ask-mode counts-only
  against a seeded identifier-bearing thread (chat level and
  adapter level), drive history + recap in turn 2's request
  body, thread persistence + per-line tolerance, proposal
  extraction (first only, typed slot), run-tap execution with
  $WORKSPACE substitution + system note + second-run refusal,
  validation refusals (shell metacharacters, foreign command,
  foreign workspace), server-down honesty with nothing
  appended, seed-intake conducting from §1, stream-refused
  fallback, chat-state defaults/clamps/corrupt-preservation,
  adapter ask/drive blocks and usage error. Full suite on
  final bytes: 38/38 (13 identity + 10 update + 15 chat).
- QML rendering UNVERIFIED — no QML runtime on this VM. The
  panel additions are pattern-built on the conversation panel
  and this panel's own groups, and the edited file is
  delimiter-balanced (204/204 braces, 277/277 parens, 24/24
  brackets, the same measure the pre-edit file balances
  under). First device render is acceptance.
- Committed locally on `imbuement-first-class`; NOT pushed
  (founder's tap). Nothing touched the founder's box; the
  device thread starts empty.
- Drive-mode history passes records verbatim — retrieval and
  ranking over the thread are imbuuid-mem's lane, not this
  verb's; the surface keying above is the joint.

## Tab seats, State, and Docs — 2026-12-02 (SOM-DOC-11040)

Conformance wave 4 of the panel-standard rollout (SOM-DOC-11033):
the panel's groups become tab seats, and the panel gains the
two standard seats it lacked — State and Docs. Presentation
only: no verb, setting, or flow changed behavior in the move,
and the suite proves it (below).

### The seats

The mechanism is the conversation panel's (SOM-DOC-11031): a
tab bar over visibility-gated sections in the panel column.
The header chrome (hex mark, status line, KPI strip, notice,
error, the engine-missing install block) stays above the bar,
present on every tab. The mapping, group for group:

| Tab | Seats |
|---|---|
| Roster | "What's next" — the four queue counts, open clocks, Run next pass, Ask / Drive with Tessera |
| Cases | Dashboard (serve lifecycle on 127.0.0.1:8765, where the cases live) + Reminder (timer state, reminder check) |
| Chat | "Chat with Tessera" (SOM-DOC-11017), byte-for-byte the same group: modes, Start intake, the proposal slot, the thread, the composer, its two settings |
| Updates | Updates (SOM-DOC-11016, as-is) + Engine (pin, patch line, Update engine — the different act the Updates caption already cross-referenced) |
| State | new — ST1–ST5, below |
| Docs | new — DC1–DC4, below |

The active tab is a panel control: `selectTab` persists it
through bin/ryd-chat-state (a new `activeTab` key in the
ui-state file, alongside `expanded` — the panel-level keys
ride the panel's one state verb), and `open()` re-applies it
when the settings load lands, so the panel reopens on the tab
it was left on. A stored value outside the six ids is refused
by the verb and ignored by the panel.

### State tab (ST1–ST5)

No new machinery where a verb exists: the tab renders the
probe's status object and the update check's JSON, shown, not
re-measured.

- **ST1 Identity.** Plugin id; plugin version and update
  state in the C2 vocabulary from bin/ryd-update-check (the
  same JSON the Updates tab renders), with sources named:
  the plugin repo and this branch for the plugin, the pin
  plus patches applied/total for the engine. Opening the tab
  runs the check if it has never run.
- **ST2 Health.** Probe state, dashboard serve up/down on
  127.0.0.1:8765, workspace DB presence (the probe's queue is
  null until a DB exists), reminder timer state.
- **ST3 Footprint.** bin/ryd-probe gained an additive
  `footprint` block: the state dir path and stat-read byte
  sizes of its named contents — workspace, takedown.db,
  identity records, chat thread, update backups, state total.
  Stat only, no file opened; an unreadable part is null and
  the tab says "not read". The probe's prior contract keys
  are untouched.
- **ST4 Records.** From the probe's identity block (the
  store's own counts, never a panel-side file scan): registry
  records (brokers minted), the local chain's counts by class
  (case/request/clock/evidence/submission/outcome), chain
  validity and head — plus the loaded chat thread's record
  count. Probe.qml grew the identity/footprint views to match.
- **ST5 Last verdicts.** The session's verdict lines —
  the update apply verdict, the last reminder outcome, the
  last action notice — or the honest empty sentence: a panel
  that has produced no verdict says so.

### Docs seat (DC1–DC4)

New verb bin/ryd-docs (on demand, not on the probe's cycle —
the docs are four files, ~1,200 lines, and do not belong in a
30-second status object):

- `list` — one JSON object naming the shipped docs: README,
  the imbuement record (this file), docs/PATCHES.md, and
  SKILL (panel sections).
- `read <id>` — the file's text, read from the tree at call
  time (DC4: no panel-side copy exists). The SKILL read is
  the one declared excerpt: head matter plus the three
  sections the panel's controls implement — "The bins, and
  when to call each", "Privacy rules", "Failure behaviour" —
  extracted from the shipped file on every read under a
  preface that says it is an excerpt and names the sections;
  the full file ships in the tree.
- The tab renders the list as selector buttons, the selected
  doc's note, and the text in a read-only selectable
  TextEdit, with the DC3 honesty on its face: plain-text
  rendering, markdown structure carried by the source's own
  line breaks, diagrams as their source text. A doc that
  cannot be read produces a named failure in the seat, never
  silence.

### Tests and remainders

- Full suite on final bytes: **53/53** (13 identity + 10
  update + 15 chat + 15 new). The 11017 guarantees stand
  untouched, including the ask-mode privacy tests (seeded
  identifier-bearing thread; adapter-level and chat-level).
  One pre-existing assertion was extended, not weakened:
  test_chat.py's defaults pin now includes `activeTab:
  "roster"` — the ui-state defaults gained the tab control,
  every 11017 default keeping its value.
- tests/test_tabs.py (15): activeTab default/round-trip for
  all six ids/rejection with the stored value kept/existing
  keys unaffected; probe footprint against a fake state dir
  (sizes byte-exact; empty state yields nulls; prior contract
  keys intact); ryd-docs list/read/excerpt shape (non-panel
  SKILL sections absent) and usage refusals; Panel.qml tab
  wiring (bar, selectTab persistence, per-tab gates, clause
  markers) and delimiter balance under the fleet's raw-count
  measure (post-edit: 270/270 braces, 410/410 parens, 34/34
  brackets; the pre-edit file reproduces the 11017 record's
  204/204 under the same measure).
- QML rendering UNVERIFIED — no QML runtime on this VM. The
  restructure is pattern-built on the conversation panel's
  tab shell and this panel's own groups; first device render
  is acceptance. Two render-level risks are named for that
  pass: the Docs TextEdit's wheel scrolling inside the panel
  Flickable, and the State tab's first-open check run racing
  a manual check from the Updates tab (both call the same
  guarded verb path; the check process refuses to double-run).
- Committed locally on `imbuement-first-class` on top of
  627733d; NOT pushed (the branch push remains the founder's
  tap). Nothing touched the founder's box.

## Landing — branch pushed (2026-12-02)

On the founder's confirmation (19:15 PT), imbuement-first-class was pushed:
origin head `d588d2c8781ee0e97ec0f2629ae154d2bb10a330` (git ls-remote
verified), carrying 0763a6c (update contract) + 627733d (chat) + d588d2c
(tabs + State + Docs). No new commits were made for the landing. (This
append itself is a local record in the working tree and rides the branch's
next commit.)

## Container registration — v0.5.1 (2026-12-03, SOM-DOC-11054/11056)

The panel now carries a `chat-surface.json` registration and a
`Content.qml`, so the container can host it. The registration
declares the surface's real chat shape — surface `ryd`, modes
ask/drive, threadKey `ryd`, proposalKinds `engine-command` —
and a container section: content `Content.qml`, capabilities
detach + duplicate, and the full SOM-DOC-11058 key map.

Two deliberate omissions, with their reasons:

- **No adapter.** RYD's context adapter (`bin/ryd-chat-context`)
  speaks the SOM-DOC-11017 wire shape ({system, context,
  history}) to this panel's own embedded chat machinery. The
  conversation hub's routed-adapter runner (surfacelib
  `run_adapter`) reads the forma-precedent block shape; RYD's
  adapter answers no `block`, so declaring it would claim a
  routed-chat capability the hub cannot actually use today.
  The contained surface still gets the docked conversation
  box (memory + history legs); routed RYD context rides a
  later adapter-shape reconciliation, not a declaration.
- **No artifacts, no `chat` capability.** This surface is the
  restrictive pole (counts only); its files stay behind its
  own panel, and the `chat` capability names hub-routable
  adapters, which the point above declines.

The contained seat renders the queue's counts, the engine's
pin/patch standing, and the dashboard's state from the
panel's own probe, and carries the one repeating act —
`bin/ryd-next`, bound to Ctrl+N (it sends nothing; drafts
wait for the person). Chat (ask/drive), intake, and the web
dashboard stay standalone in v1 (CT20/OPEN-4). QML rendering
UNVERIFIED until the box.

## Declared branch — v0.5.2 (2026-12-03, SOM-DOC-11016)

The founder's TUI update press failed at step check: the
CLI's generic apply graded a fresh clone of master and
refused his (correct) imbuement-first-class checkout. The
diagnosis found the branch was prose, not data, everywhere
— and this plugin's own check verb hardcoded master twice
(the raw-manifest URL and the ls-remote fallback), grading
the installed 0.5.x against the line that carries v0.4.0.

The fix, in this tree:

- manifest.json declares it: `"branch":
  "imbuement-first-class"`.
- bin/ryd-update-check resolves the declared branch from
  the manifest (absent → master, the old behavior), names
  it in the raw URL and the ls-remote fallback, and states
  it in the verdict (plugin.branch, and the component's
  upstream.branch).
- bin/ryd-plugin-update gates before the snapshot: an
  installed checkout on any branch but the declared one
  refuses at step check, naming both branches; the fetch
  then fast-forwards the declared branch explicitly
  (fetch + merge --ff-only origin/<branch>) instead of
  delegating to the shell's update or a bare pull.

Fixtures (tests/test_update.py, 14 tests): the ls-remote
fallback grades the declared branch (available where
grading master would say current); a declared-branch
install updates 0.5.0 → next along the branch with master
never the source; an undeclared-branch checkout refuses
before any snapshot; the no-branch fixtures grade master
exactly as before. The CLI side of the same fix (its
generic clone-grade learns the declared branch) ships as
somacomarchy.cli v0.2.5.
