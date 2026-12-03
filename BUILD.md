# Build record — omarchy-remove-your-data

This record begins with the QML load-gate build, 2026-12-03; earlier build history lives in the repo's commit log and docs.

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
