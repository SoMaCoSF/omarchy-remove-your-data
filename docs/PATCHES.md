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
[nixfred](https://github.com/nixfred) (Fred Nix). Every patch is
PROVISIONAL — unmerged upstream — and this file is the public record
of exactly which ones ship, why, and in what state. The baseline is
always described as "upstream master + this disclosed patch queue",
never as plain upstream.

Queue analysis and load-bearing ranking: `NIX-PRS.md` (SOM-DOC-10969)
§2 (merge waves) and §3 (the ten most load-bearing PRs). This queue is
the §5 baseline subset (14 PRs) plus first reserves #68 and #43/#56
class entries that the service surface needs — 16 patches total.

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
    NEXT --> TEST["upstream test suite<br/>193 passing at verification"]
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

**Tally: 10 applied (2 via --3way), 6 dropped, 0 forced.** Both fatal
patches (#25, #47) applied cleanly. The six drops share one shape:
each collides textually in `scripts/ryd.py` with an earlier patch in
the queue that edits the same region (the monolith is the campaign's
centre of gravity — NIX-PRS §2). They stay in the queue as patch
files; a future re-export against the patched tree, or the upstream
merges themselves, is how they land. Nothing in this queue is
hand-edited, ever — a patch that cannot apply is a disclosure, not a
problem to edit away.
