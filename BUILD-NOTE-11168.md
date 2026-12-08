<!-- SOM-DOC-11168-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-11168 | Remove Your Data registry writer program | SoMaCoSF -->

# BUILD-NOTE-11168 — the registry writer: the manual act, made a program

> **STAMP:** SOM-DOC-11168-v1.0.0 · plugin somacomarchy.removeyourdata
> v0.5.8 → **v0.5.9**
>
> **BUILDER:** migration first —
> `python3 ~/workspace/custom-connectors/custom.supabase/bin/sb.py query --ref bqhjnlsftaiwwrhoxgfe --sql-file ~/workspace/custom-connectors/custom.supabase/sql/0002_writer.sql`
> (adds `submissions.review jsonb`, additive only). The writer —
> `bin/ryd-writer` from
> `~/workspace/omarchy-plugin/omarchy-remove-your-data`
> (`--dry-run` reports decisions and writes nothing;
> `--transport-file PATH` runs the whole program against a JSON
> fixture state, the ryd-sync `--mirror-file` precedent).
>
> **VALIDATOR:** `python3 -m unittest discover -s tests` (98/98 OK
> on final bytes: the 93 of record + 5 writer tests);
> `bin/ryd-sync` → "in sync" (local 648 = mirror 648, same head);
> `bin/ryd-probe` → the `writer` block (runs 2, accepted 1,
> rejected 2, mirror_records 648, chain_head `fb675710…`);
> public mirror read: `GET
> https://bqhjnlsftaiwwrhoxgfe.supabase.co/rest/v1/registry_head`
> with the publishable key from `registry/mirror.json` → 648
> records, head `fb675710…`; case check: `bin/ryd-probe` on OMEN-02
> before and after (below).
>
> **THE MATH:** chain 647 + 1 accepted = **648**; CHAIN 648/0,
> HASH 648/0, zero failures; head `e1790aad…` → `fb675710…`.
> Inbox: 5 rows all-time = 2 decided by the manual SOM-DOC-11147
> act + 3 exercise fixtures decided by the writer (1 accepted,
> 2 rejected) → **0 pending**. Mirror 647 → **648** = local 648,
> heads equal. Case on OMEN-02, before and after identical:
> `requests_recorded: 2`, `intake_complete: true`,
> `primary_present: true`. Every number re-derives from
> `registry/records.jsonl`, `registry/writer-log.jsonl`, the
> submissions table, and the two box probes.

## The gap this closes

SOM-DOC-11147 named the seam at full size: the registry's flow is
inbox → writer → chain → mirror, and the writer did not exist — "a
role the Management API performs, not a shipped binary"; acceptance
was a manual act, and every future registry addition would repeat
it. `bin/ryd-writer` is that act as a program, following the
contract `registry/README.md` already described.

```mermaid
flowchart LR
  INBOX["Supabase submissions<br/>pending rows"] --> W["bin/ryd-writer"]
  LOG["writer-log.jsonl<br/>every decision"] -->|reconcile first| W
  W -->|validate| DECIDE{"accept / reject<br/>with reason"}
  DECIDE -->|accept| CHAIN["records.jsonl<br/>mint provisional, append"]
  CHAIN --> MIRROR["registry_records<br/>Management API load"]
  DECIDE -->|flip + review| INBOX
  W -->|verify| HEAD["registry_head == chain head<br/>count + hash"]
  W --> LOG
```

## The writer contract, as built

**Transport.** SQL through the custom.supabase helper (`sb.py`),
the documented writer path — the Management API, never the
publishable key (insert-only by RLS). `sb.py` truncates its stdout
at 6000 chars, so reads are shaped to stay under it: pending ids
first, then one submission per query.

**Reconcile before decide.** Every decision in
`registry/writer-log.jsonl` is checked against the mirror and the
inbox first: a record the mirror lacks is loaded, a status the
inbox lacks is flipped (with `reconciled: true` in the review).
An interrupted run resumes; it never double-mints. Decisions are
logged *before* the mirror load for the same reason.

**Validation** (in order; the first failure is the recorded reason):

1. kind must be `broker` — other kinds mint no broker records.
2. Payload must be a JSON object; keys are the ryd-submit whitelist
   (`name`, `optout_url`, `status_claim`, `source`, plus the
   submitter's `submission_uuid`). **Chain fields are named
   separately**: a payload carrying `prev`, `hash`, or `uuid` is
   rejected as an attempt to dictate chain linkage — linkage is
   writer-minted, never submitted.
3. The stored payload is re-policed through
   `lib/ryd_identity.build_submission_payload` — the same
   local-zone scan ryd-submit applies at send time — so a payload
   carrying a local-zone class, key, or identity is refused at the
   writer too. The registry's exclusion rule (no person is
   expressible) is enforced on both sides of the inbox.
4. Slug present and well-formed; name present; **source citation
   required**; `optout_url`, when present, must be an http(s) URL.
5. Status vocabulary: the claim must match the registry's status
   shape. A **`verified` claim is not honored from the anonymous
   inbox** — verification is a trusted-source act — it enters as
   `untested` and the downgrade is recorded in the review's notes.
   No claim at all enters as `untested`.
6. Uniqueness: a slug already in the chain is a duplicate broker
   and is rejected with its seq; a `submission_uuid` already in the
   chain as a `source_pin` is a duplicate submission.

**Accept.** The record is minted PROVISIONAL through the
substrate's hash-chained store (the exact `S.mint` / `S.append`
path `expand_registry.py` used), with `source` = the payload's
citation and `source_pin` = the submission's identity. The
MANIFEST follows the chain head after any run that moves it. The
record is inserted into `registry_records` (`on conflict (hash) do
nothing`, so the load itself is idempotent) and the inbox row flips
to `accepted` with its review.

**Reject.** The row flips to `rejected` with the reason in the
review. Never silent, in either direction: the review object
(`submissions.review`, migration `0002_writer.sql`) carries
writer, stamp, timestamp, outcome, and the record hash/seq or the
reason.

**Idempotency.** A re-run over a decided inbox changes nothing:
the exercise's third run is the receipt (below) — chain and
MANIFEST byte-identical across it, verified by sha256. The writer
log gains only its run event, the audit of the run itself.

**Surface.** `bin/ryd-probe` gains a `writer` block (runs,
last-run tallies and all-time totals, the last run's verified
mirror count, the chain head — counts, one timestamp, one hash;
slugs and reasons never cross). Probe.qml exposes the views and
the Panel's coverage seat gains one caption line under the
coverage legend. Counts only, the standing RYD rule.

## The exercise — live, with fixtures, and one real interruption

Three synthetic fixtures were inserted into the live inbox (no
personal data anywhere; Sam's case untouched — see below):

| fixture | shape | outcome |
|---|---|---|
| `writer-exercise-fixture` | valid broker submission | **accepted** → seq 648, hash `fb675710…` |
| `writer-exercise-chainbreak` | payload carries `prev` + `hash` | **rejected** — "payload carries chain field(s) hash, prev; chain linkage is writer-minted, never submitted" |
| `whitepages` (duplicate) | slug of seed record seq 1 | **rejected** — "slug 'whitepages' is already registered (seq 1); duplicate broker" |

The mirror count moved by exactly the accepted count: 647 → 648,
head `fb675710…` = local head. `bin/ryd-sync` reads "in sync".

**Disclosure — the first live run was interrupted, and the
reconcile earned its keep.** Run 1 rejected the duplicate, minted
and mirror-loaded the valid fixture, and then the Management API
answered the status flip with HTTP 500 ("Failed to check user auth
status" — transient; the same path had succeeded seconds earlier).
The process died on a traceback with the inbox row still pending.
Two writer defects were fixed before the recovery run: a transport
failure mid-decision now stops the run cleanly with the state
logged (no traceback), and the MANIFEST freshness rule follows the
chain head rather than the run's accept count (the interrupted run
had left it stale at 647). Run 2 reconciled the flip
(`repairs: 1`, review marked `reconciled: true`), rejected the
chainbreak fixture, and verified the mirror. Run 3 was the no-op:
0 pending, 0 accepted, 0 rejected, chain and MANIFEST sha256
identical across it. The unit suite carries the same scenario as
`test_reconcile_finishes_interrupted_accept`.

The accepted fixture stands in the chain permanently — the log is
append-only — labeled on its face: name "Writer Exercise Fixture
(synthetic)", source "SOM-DOC-11168 writer exercise — synthetic
fixture, not a broker". Coverage totals now read 648 with the +1
being this record; it is disclosed here rather than laundered into
a rollback the chain law forbids.

**Sam's case, verified before and after.** `bin/ryd-probe` on
OMEN-02 at both ends of the build: `coverage.requests_recorded:
2`, `intake.intake_complete: true`, `intake.primary_present:
true` — identical. The writer never opens the case workspace: it
touches the local chain, the writer log, the MANIFEST, and the two
registry tables (inbox + mirror) in the one authorized project,
nothing else. DROP state is the founder's, undisturbed.

## Seams

- **Supersede is not built.** A status-change submission for an
  existing broker is, in v1, a duplicate-slug reject. The README's
  "status changes are new records superseding old ones" needs an
  explicit supersede marker in the payload grammar, which the
  whitelist does not carry today. Named, not built.
- **Pre-writer rows carry `review: null`.** The two rows decided by
  the manual SOM-DOC-11147 act predate the review column; their
  record is that build note. The writer does not backfill history.
- **The CA snapshot stays pinned.** Refresh grammar against a
  future registry CSV remains future work (named in 11147, out of
  scope here). The writer decides what the inbox brings it; it
  does not fetch registries.
- **The writer is a program, not a daemon.** It runs where the
  maintainer runs it and installs no scheduler; the cadence choice
  is the operator's, like ryd-sync's.
- **Box landing, with one friction.** OMEN-02 updated 0.5.8 →
  0.5.9 through `ryd-plugin-update`; its `ryd-sync` reads "in
  sync" at 648 and its probe carries the writer block with the
  case still at 2 requests, intake complete. The first update
  attempt failed at fetch: the box's working copy of
  `registry/records.jsonl` was its own uncommitted SOM-DOC-11147
  slurp, which blocks a fast-forward. Before touching it, the
  copy was proven byte-identical to the repo chain's first 647
  lines (sha256 `5335785f…` both ways — the same hash as this
  build's BEFORE snapshot), so checking it out lost nothing and
  the re-run landed clean. Standing friction, named: any install
  whose local chain has slurped ahead of its checkout will meet
  this until the update path learns to make that comparison
  itself. Panel rendering of the new writer line is the founder's
  grade, UNVERIFIED from here.
