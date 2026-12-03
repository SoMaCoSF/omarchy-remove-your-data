# Build record — omarchy-remove-your-data

This record begins with the QML load-gate build, 2026-12-03; earlier build history lives in the repo's commit log and docs.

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
