# Build record — omarchy-remove-your-data

This record begins with the QML load-gate build, 2026-12-03; earlier build history lives in the repo's commit log and docs.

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
