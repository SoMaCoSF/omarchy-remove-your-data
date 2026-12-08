<!--
Ghost Catalog: SOM-DOC-10971-v1.0.0
-->

# PATCHES — the Remove Your Data plugin's disclosed patch queue

The plugin's engine is upstream
[k7cfo/remove-your-data](https://github.com/k7cfo/remove-your-data)
(Apache-2.0, © 2026 Nick Newsom), pinned at master commit
`e5d69b239b13b1802d8812d37926b46a3cea90de`. On top of that pin the
plugin carries a **named, disclosed queue of patches**, each exported
from an open upstream pull request by
[nixfred](https://github.com/nixfred) (Fred Nix) — plus one fork-local
patch (170) authored in the SoMaCoSF fork, disclosed as such in its
entry below. Every patch is
PROVISIONAL — unmerged upstream — and this file is the public record
of exactly which ones ship, why, and in what state. The baseline is
always described as "upstream master + this disclosed patch queue",
never as plain upstream.

Queue analysis and load-bearing ranking: `NIX-PRS.md` (SOM-DOC-10969)
§2 (merge waves) and §3 (the ten most load-bearing PRs). This queue is
the §5 baseline subset (14 PRs) plus first reserves #68 and #43/#56
class entries that the service surface needs — 16 PR patches, plus
fork-local 170: 17 patches total.

```mermaid
flowchart TD
    PIN["upstream master pin<br/>e5d69b2"] --> APPLY["bin/ryd-install<br/>apply queue in order"]
    APPLY --> CHK{"git apply clean?"}
    CHK -->|yes| IN["patch in"]
    CHK -->|no| WAY{"git apply --3way?"}
    WAY -->|clean| IN
    WAY -->|conflict| DROP["DROPPED: logged + receipt<br/>never hand-edited"]
    DROP --> FATAL{"PR #25 or #47?"}
    FATAL -->|yes| STOP["install refuses<br/>exit non-zero"]
    FATAL -->|no| NEXT["next patch"]
    IN --> NEXT
    NEXT --> TEST["upstream test suite<br/>204 passing at latest verification"]
    UPD["bin/ryd-update"] --> REV{"reverse-apply check<br/>against new master"}
    REV -->|applies in reverse| GRAD["GRADUATED: merged upstream<br/>retired from the queue"]
    REV -->|not merged| APPLY
```

## Rules of the queue

1. **Order is the wave order** from NIX-PRS §2: schema & clocks,
   consent & output safety, dashboard & serve, reply state & queue,
   card, link guard (as a pair), intake, error contract.
2. **Drop discipline.** A patch that fails `git apply` gets exactly
   one `git apply --3way` attempt. If it still fails it is dropped
   and recorded — never hand-edited to force it. This holds in the
   verification run and at install/update time alike.
3. **Two patches are fatal.** PR #25 (clock-table migration corrupts
   a foreign key — silent data corruption in the ledger) and PR #47
   (consent fails open on unknown values) must apply; an install or
   update that can ship neither refuses with a non-zero exit.
4. **Graduation.** When Nick merges a PR upstream, the patch leaves
   the queue: `bin/ryd-update` detects the merge by
   reverse-apply check against the new master, retires the patch for
   that build, and reports it as graduated. Entries below are removed
   from the queue as they graduate; this table's history stays.
5. **CHANGELOG.md is excluded from every patch.** 54 of the 57
   campaign PRs append to the same tail anchor of CHANGELOG.md, so
   the hunks collide mechanically and carry no code. The changelog is
   upstream's to write; each `.patch` file here was exported with the
   CHANGELOG.md hunks stripped.

## Verification run (2026-11-30, this VM)

Method: fresh checkout of the pin; the queue applied in order under
the drop discipline above; the upstream suite
(`python3 -m unittest discover -s tests`) run before and after.

| Baseline | Tests | Result |
|---|---|---|
| Unpatched pin `e5d69b2` | 133 | OK |
| Pin + queue as applied below | 193 | OK |

The +60 tests are the regression tests the applied PRs themselves
carry. A live `bin/ryd-install` run against a scratch state dir
reproduced the applied/dropped split below exactly.

## The queue

| Seq | PR | Title | Why it is load-bearing for an OS service | Status (verification run) |
|---|---|---|---|---|
| 010 | [#25](https://github.com/k7cfo/remove-your-data/pull/25) | Fix clock-table migration FK corruption and workspace lifecycle bugs | A long-running service migrates the user's existing workspace DB on upgrade; on master that migration silently corrupts a foreign key and every later `law-request` fails. Data-corruption class. **Fatal if dropped.** | APPLIED |
| 020 | [#49](https://github.com/k7cfo/remove-your-data/pull/49) | schema: add an overdue flag to v_open_clocks and indexes for the per-person queries | The panel's what's-next surface is a query over `v_open_clocks`. On master, overdue is unrepresentable — no status ever becomes `overdue` and the view has no flag — so the panel cannot show the single most important thing a reminder system exists to show. | APPLIED |
| 030 | [#47](https://github.com/k7cfo/remove-your-data/pull/47) | Fail closed on unknown consent values | The product's premise is "only file for people who consented." On master a typo'd consent value (`Unconfirmed`) counts as consent and the search pack prints the person's queries. In an unattended service, fail-open consent is an existential defect. **Fatal if dropped.** | APPLIED |
| 040 | [#53](https://github.com/k7cfo/remove-your-data/pull/53) | Protect the ledger from --out, refuse symlinked outputs, create private output directories | On master, `export-csv --out <workspace>/takedown.db` exits 0 and overwrites the database. A service that runs exports on a schedule must be structurally unable to destroy its own ledger. | APPLIED |
| 050 | [#77](https://github.com/k7cfo/remove-your-data/pull/77) | Keep every workspace file and directory private regardless of the umask | Services inherit whatever umask the OS session runs with; on master a permissive umask leaves the PII database's WAL/SHM files and evidence/export dirs world-readable. | DROPPED — `git apply` fails at scripts/ryd.py:322 (the workspace-creation region #25 rewrote); `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. The umask exposure stands until the patch can be re-exported against the post-#25 tree or merges upstream. |
| 060 | [#35](https://github.com/k7cfo/remove-your-data/pull/35) | Harden serve: out-of-range ids, IPv6 and bad-port binding, demo flag | Out-of-range ids kill dashboard request threads with an uncaught OverflowError — an empty reply to the panel. The panel's backend must degrade with an error, never with silence. | APPLIED |
| 070 | [#52](https://github.com/k7cfo/remove-your-data/pull/52) | Dashboard: stop settings from overwriting the roster, handle unknown people, hide identifiers in hero and export | The panel *is* this dashboard. On master a plain Settings save silently rewrites every roster person's timezone, cadence and anonymity mode, and hero/export surfaces leak identifiers. | DROPPED — `git apply` fails at scripts/ryd.py:1719 (the roster-post region #35 also edits, flagged as a hot region in NIX-PRS §2); `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. The roster-overwrite defect stands on the installed engine until the patch is re-exported against the post-#35 tree or merges upstream. |
| 080 | [#75](https://github.com/k7cfo/remove-your-data/pull/75) | Dashboard: strict Host parsing, no fail-open on an unusable Referer, case-insensitive paused | The dashboard's only access boundary is loopback + Host/Origin/Referer checks. On master, `Host: evil.com\@localhost` parses as localhost and an unusable Referer fails *open*. For an always-on local service holding a PII ledger, that boundary is the security model. | DROPPED — `git apply` fails at scripts/ryd.py:10; `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. The Host-parsing weakness stands until re-export or upstream merge. |
| 090 | [#81](https://github.com/k7cfo/remove-your-data/pull/81) | Dashboard: time out stalled connections, answer /health without a DB read, private demo directory | An OS service needs a health endpoint that answers without reading the whole DB, and a server that cannot be wedged forever by stalled connections (200 stalled clients = 201 live threads, reproduced upstream). | DROPPED — `git apply` fails at scripts/ryd.py:13 (the serve entry region #35 also edits); `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. |
| 100 | [#31](https://github.com/k7cfo/remove-your-data/pull/31) | Fix reply case state machine: appeal loop, stale drafts, re-file, duplicate cases, recheck clocks | The reminder engine's core loop. On master, a refused case whose appeal was sent loops forever, re-rendering the appeal and re-awaiting approval on every pass — an infinite draft-generation loop against a real case in an unattended service. | APPLIED |
| 110 | [#61](https://github.com/k7cfo/remove-your-data/pull/61) | Reply queue: keep real due dates after mark-sent, close superseded clocks, verify the sent draft | After mark-sent, master replaced real legal due dates with the waiting-branch date — a case showed "50d overdue" when the broker had until a later legal date. The queue is the panel's primary surface; its dates must be the law's dates. | APPLIED (via --3way) |
| 120 | [#68](https://github.com/k7cfo/remove-your-data/pull/68) | Status card: never print an email address or phone number from a vendor name | The status card is a panel surface. On master, a vendor *name* containing an email or phone number was printed verbatim on every card format — the output leaking what the product exists to hide. | APPLIED |
| 130 | [#42](https://github.com/k7cfo/remove-your-data/pull/42) | Fix reply link guard: compare full hosts, not the last two labels | The link guard decides which broker links the agent may open. On master it compared only the last two host labels, so `evil.co.uk` passed against `broker.co.uk` — the guard fails exactly on multi-part public suffixes. | APPLIED |
| 140 | [#73](https://github.com/k7cfo/remove-your-data/pull/73) | Reply links: catch backslash userinfo, upper-case schemes and Markdown links in the link guard | Round 2 of the same guard: backslash userinfo (`https://evil.com\@broker.com`), upper-case schemes, and Markdown links all bypassed `check_links` even after #42. Ships as a pair with #42, in that order. | APPLIED (via --3way) |
| 150 | [#43](https://github.com/k7cfo/remove-your-data/pull/43) | Add add-primary and intake-complete so intake can finish without raw SQL | On master the playbook requires `intake_complete=1` before `pack`/`law-request` will run, but no command could set it — the plugin's onboarding flow is impossible without raw SQL. | DROPPED — `git apply` fails at scripts/ryd.py:1719 (same roster region as #52); `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. Intake completion still needs the upstream command set or an upstream merge. |
| 160 | [#56](https://github.com/k7cfo/remove-your-data/pull/56) | Report database, file and pipe errors as one-line messages instead of tracebacks | A service needs one-line errors and exit codes its panel can show. On master, `main()` had no top-level handler, so routine DB and file errors dumped raw tracebacks. | DROPPED — `git apply` fails at scripts/ryd.py:2315; `--3way` leaves unresolved conflicts in scripts/ryd.py. Recorded, not forced. |
| 170 | fork-local — no upstream PR (SoMaCoSF/remove-your-data, branch `plugin-baseline`) | Dashboard origin gate: compare parsed authority instead of raw strings, log every gate refusal, refuse with a reason and a remedy | The dashboard is the panel's write surface, and on the post-queue tree the POST origin check compared the Origin's raw netloc to the raw Host header — so the operator's own browser was refused with a bare `403 cross-origin POST refused` whenever the two spelled the same loopback authority differently (`localhost` vs `127.0.0.1` vs `[::1]`, or a default port written on one side only), blocking intake itself. The rework (`post_origin_verdict`) compares parsed hostname + effective port, treats the three loopback spellings as interchangeable, and normalizes default ports. The CSRF boundary is unchanged: a non-loopback origin host, or any port mismatch, is still refused, and the hostile-shape regression test stands unmodified. An opaque Origin (`null`) stays refused — indistinguishable from a hostile sandboxed form — but the refusal body now says why and gives the remedy. Every gate refusal (Host, client, origin) logs one stderr line with gate, reason, and the header values the decision turned on. Adjacent to dropped #75 (strict Host parsing, no fail-open on an unusable Referer): this patch implements none of #75's three items — the pin's Referer-fallback semantics are unchanged and #75 stays dropped on its own merits. | APPLIED — added 2026-12-02 (see "Queue addition" below): plain `git apply` on the post-queue tree, no `--3way` needed; suite 193 → 204 OK; the patched `scripts/ryd.py` and `tests/test_ryd.py` are byte-identical to the fork tree where the fix was authored and exercised. Its 11 tests are the diagnosis matrix (own-browser shapes pass, hostile shapes refuse). |

| 180 | fork-local — no upstream PR (SoMaCoSF/remove-your-data, branch `plugin-baseline`) | Intake deadlock fix: `add-primary` + criteria-checked `intake-complete` (re-export of dropped #43's intent against the post-170 tree) | On the post-queue tree the deadlock #43 was written against still stands, verified on the founder's machine: the store is empty and no production path can fill it — the only `self` insert in the engine is the demo seed, `add-person` excludes `self`, the dashboard coerces it to `other`, and `refresh_family_intake` returns early for `self`, so `intake_complete` is never written for the primary while `pack`, `law-request`, and `serp-check` all gate on it. The re-export adds `add_primary_person` (the one primary: self consent, stated residency, workspace timezone/cadence/anonymity defaults, its `name` identifier) and `complete_intake`, which sets the flag only against a checked criteria list drawn from SKILL.md section 1 — legal name; residency, with a state/province where Q2 requires one; a current city or address; a mailbox the person can open — and refuses with the unmet criteria named; `intake-complete --check` reports the list without writing. Family members still complete through their own consent + email path, unchanged. The plugin's terminal intake surface is `bin/ryd-intake` (SOM-DOC-11145). | APPLIED — added 2026-12-07 (see "Queue addition" below): plain `git apply` on the post-170 tree, no `--3way` needed; coverage is the new `tests/test_primary_intake.py` in the patch-170 style (the first-session flow to a search pack, the criteria refusal, check mode, the one-primary rule). |

**Tally: 11 applied (2 via --3way), 6 dropped, 0 forced.** Both fatal
patches (#25, #47) applied cleanly. The six drops share one shape:
each collides textually in `scripts/ryd.py` with an earlier patch in
the queue that edits the same region (the monolith is the campaign's
centre of gravity — NIX-PRS §2). They stay in the queue as patch
files; a future re-export against the patched tree, or the upstream
merges themselves, is how they land. Nothing in this queue is
hand-edited, ever — a patch that cannot apply is a disclosure, not a
problem to edit away.

## Queue addition — 170 (2026-12-02, this VM)

Patch 170 is the queue's first fork-local entry: not an upstream PR,
but the SoMaCoSF fork's own fix, exported from the fork's
`plugin-baseline` working tree (`scripts/ryd.py` + `tests/test_ryd.py`
only — CHANGELOG.md excluded per rule 5, as with every patch here).
It was authored and exercised in the fork (suite 204 green there)
after the defect refused the operator's own dashboard POSTs on the
founder's machine.

Method: fresh checkout of the pin; the queue applied in order under
the drop discipline above — the 2026-11-30 applied/dropped split
reproduced exactly (10 applied, 110 and 140 via `--3way`; 050, 070,
080, 090, 150, 160 dropped) and the suite read 193 OK; then 170
applied on top.

| Tree | Tests | Result |
|---|---|---|
| Pin + queue (as above) | 193 | OK |
| Pin + queue + 170 | 204 | OK |

170 took plain `git apply` — no `--3way`, no re-export, no
hand-edit — and the two files it produces are byte-identical to the
fork's exercised copies. It ships last in the queue because it was
written against the post-queue serve region; if a future upstream
merge moves that region, 170 follows the same drop discipline as
every other entry. On the box it lands the next time the engine is
rebuilt from the queue (`bin/ryd-install` re-applies the whole queue
from the pin; `bin/ryd-update` re-applies it when upstream master
moves).

## Queue addition — 180 (2026-12-07, this VM)

Patch 180 is the queue's second fork-local entry: the re-export of
dropped #43's intent against the post-170 tree. The deadlock it
closes was verified live on the founder's machine, where the store
stands empty (person 0, identifier 0): no production path creates
the primary person, and the flag that unlocks `pack`,
`law-request`, and `serp-check` is unwritable for them. It was
authored and exercised in the fork after the founder directed the
fix (SOM-DOC-11145).

Method: the fork's post-170 working tree is the patch's base
(170's record stands: the patched `scripts/ryd.py` is
byte-identical to it). 180 was generated from that tree, verified
to apply cleanly to it, and the application reproduces the
exercised bytes exactly. Per rule 5 the patch carries code and
tests only (`scripts/ryd.py` + `tests/test_primary_intake.py`);
the fork's own doc and changelog updates ride the fork, not the
queue.

| Tree | Tests | Result |
|---|---|---|
| Pin + queue (as above) | 193 | OK |
| Pin + queue + 170 | 204 | OK |
| Pin + queue + 170 + 180 | 212 | OK |

180 ships last in the queue because it was written against the
post-170 roster region — the same region that defeated #43's
original patch. If a future upstream merge moves that region, 180
follows the same drop discipline as every other entry. On the box
it lands the next time the engine is rebuilt from the queue
(`bin/ryd-install` re-applies the whole queue from the pin). The
plugin's terminal intake surface is `bin/ryd-intake`
(SOM-DOC-11145).
