# Build record — omarchy-remove-your-data

This record begins with the QML load-gate build, 2026-12-03; earlier build history lives in the repo's commit log and docs.

## The graphical Roster seat — v0.5.8 (2026-12-07)

- **The founder's UX call:** the panel "needs to be much more
  graphical." The Roster seat now leads with an Overview card
  set (SOM-DOC-11146), gloss-first — every visual's first line
  says what it means — and the text seats follow unchanged.
- **The person card:** the primary's intake standing as a
  picture — a progress ring over the engine's six-criterion
  list (patch 180's checked criteria) beside the checklist
  itself, each piece marked in / missing / optional. Missing
  required pieces carry the panel's one alert color, the same
  grammar overdue already used.
- **Identifier chips:** what the roster holds, by kind, as
  chips with counts (name · 1, city · 2, …).
- **Broker coverage:** the campaign's spread across the 34
  minted broker identities as a segmented bar — gone / in
  progress / not started, in broker units — with the recorded
  statutory requests counted in the gloss.
- **Queue tiles:** the four "What's next" counts are cards
  now; same numbers, same labels, same grouping.
- **Data:** bin/ryd-probe gains `intake` and `coverage`
  blocks (the criteria ported read-only; the probe never
  imports the engine's write paths). The counts-only law
  (SOM-DOC-11017) stands untouched: no name, value, or listing
  URL crosses into QML — the graphics render booleans and
  tallies. Suite 93/93, QML load gate green on the new bytes.
  Rendering on the box is the founder's grade, as always.

## The intake fix — v0.5.7 (2026-12-07)

- **The deadlock, from the installed bytes.** The founder's
  standing blocker — "being able to put my data into it" — is
  structural in the pinned engine (pin e5d69b2, patches 11/17):
  the store is empty (person 0, identifier 0) and no production
  path can fill it. The only `self` insert in the engine is the
  demo seed; `add-person` excludes `self` from its choices; the
  dashboard coerces `self` to `other`; and
  `refresh_family_intake` returns early for `self`, so
  `intake_complete` is never written for the primary while
  `pack`, `law-request`, and `serp-check` all gate on it.
  Upstream PR #43 was the fix; it sits in the queue as patch 150,
  DROPPED after apply conflicts, and PATCHES.md records that
  onboarding is "impossible without raw SQL."
- **Patch 180 (fork-local, SOM-DOC-11145)** re-exports #43's
  intent against the post-170 tree: `add-primary` creates the
  one primary (self consent, stated residency, workspace
  timezone/cadence/anonymity defaults, its `name` identifier),
  and `intake-complete` sets the flag only against a checked
  criteria list from SKILL.md section 1 — legal name; residency
  with a state/province where Q2 requires one; a current city
  or address; a mailbox the person can open — refusing with the
  unmet criteria named. `--check` reports the list without
  writing. Family members still complete through their own
  consent + email path. Engine suite 204 → 212 OK (the new
  tests/test_primary_intake.py); the patch applies cleanly to
  the post-170 tree and reproduces the exercised bytes exactly.
- **bin/ryd-intake** is the plugin's terminal intake surface
  (ryd-next guard + log pattern): primary / ident / complete /
  readiness over the engine's commands, so intake never meets
  the dashboard origin gate. Its log records the act and the
  field kind, never a value. Exercised on OMEN-02 against a DB
  snapshot with a fictional primary only, restored to 0/0
  after (BUILD-NOTE-11145.md).

## ryd-ask gains the Infomarchy writer — v0.5.6 (2026-12-03)

- **This completes the surface's record.** The v0.5.5
  record-first sweep found bin/ryd-ask — a real user ask
  path (one-shot CLI verb, POSTs to /v1/chat/completions)
  — recording NOTHING: it never read the response's usage
  block and persisted nothing. The founder's rule is that
  the token record is kept by model for the fleet's WHOLE
  ask surface; a user ask that spends tokens invisibly is
  exactly the defect the record-first correction exists to
  close. bin/ryd-ask was the last unwritten ask path in
  bin/ (the v0.5.5 sweep: exactly two POSTers, ryd-chat
  and ryd-ask); with this build both write.
- **Mechanism: import, not port.** ryd-ask loads the
  sibling bin/ryd-chat with the same SourceFileLoader
  pattern the tests use (lazily, cached) and calls its
  `record_infomarchy_usage` directly — one implementation
  of the fold, so the semantics are ryd-chat's exactly by
  construction: day roll, by-model keys, the shared
  usage-ledger.json in the RYD state dir, the whole-and-
  atomic rewrite of $XDG_STATE_HOME/omarchy/agents/usage/
  somacomarchy-ryd.json, record-first (no presence gate).
  One surface, one file. The model key is the card id
  ryd-ask already fetches from GET /v1/models for its
  window arithmetic — never a configured guess — and the
  budget dict it passes is ryd-chat's window_budget shape
  ({setting, effective, capacity, promptEstimate,
  threadEstimate: 0}), so the projection carries this
  ask's window pressure beside its totals.
- **Contention, named.** Sharing the function means
  sharing its write shape: the projection rewrite is
  atomic (tmp + os.replace), the ledger fold is a plain
  read-modify-write. Two ask verbs running in the same
  instant can interleave the ledger fold and lose one —
  the same window concurrent ryd-chat invocations already
  had; no lock was added, because matching ryd-chat's
  semantics exactly was the requirement and a lock would
  be a second semantics. In practice the verbs are
  one-shot, human-paced asks.
- **The receipt.** ryd-ask's output contract is the
  answer text on stdout (the panel's reply area), so the
  receipt rides as ONE trailing plain-text line after the
  answer — no JSON envelope, the answer unchanged:
  `infomarchy: recorded <in> in / <out> out for <model>
  (<projection path>)` on a write, or `infomarchy: not
  recorded — <reason>` otherwise. A lane that reports no
  usage receipts "lane reported no usage" and writes
  nothing; a failed write receipts its reason and never
  fails the ask.
- **Fixtures (tests/test_ask.py).** A completed ryd-ask
  against a usage-reporting stub lane with the tracker
  absent writes/folds the shared projection with the
  ask's totals (700 in / 300 out) under the card's model
  id, ledger folded, receipt on stdout; two ryd-ask calls
  under two model ids produce both keys with separated
  totals; a real ryd-chat ask and a ryd-ask ask against
  the same lane and state home accumulate into the SAME
  projection (totalPrompts 2, 2,000 tokens, one file in
  the usage dir); a no-usage lane receipts "lane reported
  no usage" and writes nothing. Suite: see the ship
  report (tree + fresh clone of the pushed head).

## Record-first Infomarchy writer — v0.5.5 (2026-12-03)

- **The correction (founder, 2026-12-03 ~06:41 PT).** The
  record is kept BY MODEL at the Infomarchy level whether
  or not the tracker plugin is seated — a record that only
  exists when the desk is enabled is not a record.
  nixfred.infomarchy is DISABLED on the founder's box, so
  v0.5.4's presence gate meant asks there recorded
  nothing: `record_infomarchy_usage` returned a
  "tracker absent" skip before folding the ledger, and
  those asks were lost entirely.
- **The fix (bin/ryd-chat only).** The presence gate is
  deleted (helper `infomarchy_present` with it — it had no
  other caller). On every completed ask, the lane usage
  ALWAYS folds into ryd-chat's cumulative ledger
  (usage-ledger.json) and the projection
  somacomarchy-ryd.json is ALWAYS rewritten whole and
  atomically at $XDG_STATE_HOME/omarchy/agents/usage/
  (the write path already creates the directory).
  Seating now controls only readership — who reads the
  projection — never whether the record exists. The model
  key is unchanged: the lane card's id
  (fetch_model_card → card["id"]), the ledger keys by
  model, so a model swap yields two keys with separated
  totals. Other receipts unchanged: a lane that reports
  no usage still receipts without writing, and a failed
  write receipts its reason and never fails the ask.
- **Fixtures.** The absent-tracker fixture is inverted:
  tracker absent now WRITES the projection with the
  ask's totals (700 in / 300 out, todayTotalTokens 1000),
  the ledger folds, and the written receipt rides the
  done event and the thread record. New two-model
  fixture: two asks under two model ids land as two keys
  in todayTokensByModel / modelUsage with separated
  totals. The real-collector readback fixture (pin
  13cc1f9, bun) stays green.
- **Tree sweep (this build's report, not a change).**
  bin/ holds exactly two POSTers to /v1/chat/completions:
  bin/ryd-chat (the writer above) and bin/ryd-ask — see
  the sweep note in the ship report; no writer was added
  to ryd-ask in this build.

## Window budget + Infomarchy writer — v0.5.4 (2026-12-03)

- **The window budget (ryd-ask + ryd-chat).** forma-chat's
  window arithmetic (SOM-DOC-11018's shared shape), carried
  to both ask verbs: the model card's stated capacity is
  the model's whole context window, the prompt actually
  sent is estimated (chars-per-token; the lane exposes no
  count route), and the effective completion budget is
  min(setting, capacity − promptEstimate − margin),
  computed BEFORE the send. A prompt that leaves less than
  the completion floor refuses pre-send, in numbers,
  naming the thread's share when the re-sent thread is
  what overflows; a server refusal after a send surfaces
  the server's own words, never the bare HTTP line. The
  budget {setting, effective, capacity, promptEstimate,
  threadEstimate} rides the meta / done events and the
  chat record. Fixtures: the 8192-against-4096 clamp, the
  thread-overflow pre-send refusal (zero POSTs), the
  server's-words surface, and ryd-ask's arithmetic
  (tests/test_ask.py).
- **The Infomarchy writer (ryd-chat, SOM-DOC-11071
  phase 4).** On every completed ask, the lane's usage
  folds into ryd-chat's own cumulative ledger
  (usage-ledger.json in the RYD state dir; day roll into
  recentDays, capped 31; one session per local day with
  ≥1 ask, v1 grain) and — only when the tracker is
  seated (the nixfred.infomarchy plugin dir or the
  infomarchy state dir exists) — the projection is
  rewritten whole, atomically, at
  $XDG_STATE_HOME/omarchy/agents/usage/somacomarchy-ryd.json
  in the pin collector's normalizeUsage shape (id
  somacomarchy-ryd, name "RYD chat"). Window pressure
  rides it: when the budget knows capacity +
  promptEstimate, limits[] carries one meter
  {"label": "WINDOW · <model>", "percent":
  round(promptEstimate/capacity, 4), "resetsAt": ""} and
  usageStatusText carries the three numbers; no capacity,
  the projection is totals-only. The receipt rides the
  chat record and the done event beside the budget;
  absent tracker / lane-no-usage / failed write receipt
  their reason and never fail the ask. Cache token fields
  are written 0 — the lane reports none (the forma
  writer's named seam, carried).
- **Fixtures.** Projection written with the ask's tokens;
  two asks accumulate; absent tracker skips + receipts on
  event and record; no-capacity lane is totals-only; and
  the REAL collector readback — the pinned Infomarchy
  collector (pin 13cc1f9, bun) run against the fixture
  state reads the projection back as the desk row: name
  "RYD chat", fake-model-1 today/lifetime 1000, limits[0]
  "WINDOW · fake-model-1" at the prompt's window share,
  usageStatusText equal to the projection's.
- **Grades, honestly.** Suite 76/76 on this VM (run with
  TMPDIR on a disk-backed directory — this VM's /tmp
  tmpfs was full; the QML gate and the collector readback
  both ran, no skips). The desk row is proven against the
  real collector's snapshot; the row alive on the
  founder's desk after a real ask is the box grade
  (phase 8), not claimed here.

## QML load gate — v0.5.3 (2026-12-03)

- **The gate (fleet law).** Founder order, 2026-12-03
  ~04:28 PT: every panel ships with a load gate, after
  somacomarchy.forma's panel failed to launch on the
  founder's box for a type-mismatched QML initializer no
  structural test could see (forma 0.4.3 proved the
  pattern). `tests/qml_load_gate.py` loads Panel.qml, Service.qml and Content.qml
  under a real Qt6 runtime — the fleet qml-rig's venv,
  stubs and registered types, the surfaces' own processes
  running against a fixture HOME — captures every Qt
  warning, and fails on any invalid-assignment warning
  or any surface that errors or fails to create.
  `tests/test_ryd_qml_gate.py` drives it from the suite (stated
  skip when no rig is reachable, the fleet discipline).
- **Result.** First run on the v0.5.2 bytes: PASS —
  all three surfaces created, zero component errors,
  zero invalid assignments. Recorded warnings are the
  rig's own artifacts, not graded: seven `Unable to
  assign [undefined] to int` lines where Panel.qml
  reads `Style.font.*` sizes the rig's Style stub
  carries no value for (the shell's Style carries
  them). No defect found; no QML changed.
- **Grades, honestly.** Suite tally in the ship record.
  The gate proves the surfaces INSTANTIATE under a real
  Qt runtime; layout, look and feel on the device remain
  the founder's box grade, as every wave before.
