<!-- SOM-DOC-11147-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-11147 | Remove Your Data broker registry expansion (34 -> 647) | SoMaCoSF -->

# BUILD-NOTE-11147 — the registry expansion: 34 → 647 brokers

> **STAMP:** SOM-DOC-11147-v1.0.0 · plugin somacomarchy.removeyourdata
> v0.5.8 (unchanged — registry data and registry tooling only, no
> plugin code moved, so the fleet registry row does not move)
>
> **BUILDER:** `python3 registry/expand_registry.py` from
> `~/workspace/omarchy-plugin/omarchy-remove-your-data` (fetches the
> CPPA CSV through the pinned engine's own caller, diffs, mints,
> verifies the chain, rewrites `registry/MANIFEST.json`). Writer
> acceptance: `python3 bin/ryd-submit --kind broker --slug adapt-io
> --name "Adapt.io" --status-claim untested --note …` (public inbox
> path), then the Management-API writer act via
> `python3 ~/workspace/custom-connectors/custom.supabase/bin/sb.py
> query --ref bqhjnlsftaiwwrhoxgfe --sql-file <acceptance sql>`.
> Box landing: `python3 bin/ryd-sync` in the installed plugin on
> OMEN-02 (the documented client slurp — no install step).
>
> **VALIDATOR:** `python3 -m unittest discover -s tests` (93/93 OK);
> chain re-verification is printed by the builder and re-run by
> `python3 bin/ryd-sync` locally and on the box (both end "in sync",
> 647 = 647, head `e1790aad…`); public mirror read:
> `GET https://bqhjnlsftaiwwrhoxgfe.supabase.co/rest/v1/registry_head`
> with the publishable key from `registry/mirror.json` → 647 records,
> same head. Live coverage: `bin/ryd-probe` on OMEN-02 →
> `coverage.brokers_total: 647`.
>
> **THE MATH:** 625 fetched rows → 625 distinct Broker IDs → 13
> already present (matched to seed records, below) → 612 minted from
> the CSV → +1 minted from case evidence (Adapt.io) → 613 appended →
> 34 + 613 = **647 records**. Chain: CHAIN 647/0, HASH 647/0, zero
> failures. Every number re-derives from `registry/sources/
> ca-data-broker-registry.csv` (sha256 `9a465f11…`) and
> `registry/sources/ca-registry-map.json` (626 entries: 612 minted +
> 1 case + 13 matched).

## What the registry was, and what it is now

The working registry was 34 hash-chained broker identities, all
provisional, all sourced from one file: upstream's STATUS.md at the
engine pin `e5d69b2`. It is now **647**: the seed 34 untouched, plus
every broker in the California Data Broker Registry the seed did not
already carry, plus Adapt.io. The panel coverage bar on OMEN-02 now
reads against 647.

```mermaid
flowchart LR
  CSV["CPPA registry.csv<br/>625 rows / 625 Broker IDs"] -->|engine registry_pull fetch| DIFF{"diff vs the 34<br/>name / DBA / domain"}
  DIFF -->|13 already present| SKIP["no record minted"]
  DIFF -->|612 missing| MINT["mint provisional<br/>status untested"]
  CASE["SOM-DOC-11145 case evidence"] -->|Adapt.io, not in the CSV| MINT
  MINT --> CHAIN["records.jsonl<br/>647, chain verified 647/0 + 647/0"]
  CHAIN --> WRITER["writer act (Management API)<br/>submission accepted, mirror loaded"]
  WRITER --> MIRROR["Supabase registry_records<br/>647 = local 647"]
  MIRROR -->|ryd-sync slurp| BOX["OMEN-02 records.jsonl 647<br/>ryd-probe coverage total 647"]
```

## The download path — the tool's own caller carried it

Founder steering asked whether the tool provides the download. It
does: the pinned engine ships `scripts/registry_pull.py`, an opt-in
network caller (SKILL.md: "Refresh `references/brokers.md` from the
live California data-broker registry CSV with `python3
scripts/registry_pull.py`"). Findings:

- The caller is **present at the pin and works**. Run as-is against
  the live URL it fetched the CSV and reported its own diff in
  hostname units: 706 registry hosts, 11 already in
  queue/status/dead, 695 not in the explicit queue. (Hostname units
  are not Broker-ID units: one registrant can state several hosts,
  and one host can serve several registrants. The mint counts
  registrants; the caller's count is its own view, reported here so
  the two are never conflated.)
- The caller is by design a **diff reporter, not a downloader**: it
  prints hostnames missing from the engine's queue files and keeps
  nothing. The row-level mint needs the rows, so `expand_registry.py`
  imports the caller's own `fetch_csv()` from the pin, unmodified,
  and builds on the body it pulls. The preserved source artifact
  (`registry/sources/ca-data-broker-registry.csv`, 348,062 B) is
  byte-identical to an independent direct fetch of the same URL —
  sha256 `9a465f1104a55eec20fd733d7f7fa395b10f87d8c974ef7f291e553a567b870d`
  both ways — so the artifact on disk is exactly what the tool's
  caller fetched.

## The diff: 13 already present

A CSV row counted as already present when it is one of the seed
records by normalized legal name, by DBA, or by web domain (the seed
record's opt-out lives on the registrant's own domain). All 13, with
the rule that matched:

| Broker ID | CSV registrant | seed record | rule |
|---|---|---|---|
| 1042 | Nuwber Inc | Nuwber | name |
| 1074 | HubSpot, Inc. | HubSpot (Clearbit commercial dataset) | domain |
| 1083 | ContactOut Limited | ContactOut | domain |
| 1137 | ZoomInfo Technologies, LLC | ZoomInfo | dba |
| 1170 | Whitepages, Inc | Whitepages | name |
| 1175 | Acxiom LLC | Acxiom | name |
| 1180 | Peoplefinders, LLC | PeopleFinders | name |
| 1322 | BeenVerified, LLC and its subsidiaries and affiliates | BeenVerified | name |
| 1346 | Free Data Services, LLC (DBA TruePeopleSearch.com) | TruePeopleSearch | domain |
| 1361 | Spokeo, Inc. | Spokeo | name |
| 1387 | Insightbridge LLC (mylife.com) | MyLife | domain |
| 1532 | CHECKPEOPLE, LLC | CheckPeople | name |
| 1766 | Social Catfish, LLC | SocialCatfish | domain |

The other 21 seed records are not CA registrants under a matching
identity (people-search brands, subsidiaries carried by a parent's
row, the LexisNexis people-search product). They stand untouched;
nothing was merged into them.

## The named checks

- **Experian** — in the file, twice: Experian Information Solutions,
  Inc and Experian Marketing Solutions, LLC. Both minted.
- **Equifax** — twice: Equifax Workforce Solutions LLC, Equifax
  Information Services LLC. Both minted.
- **TransUnion** — three times: Risk and Alternative Data Solutions,
  Digital LLC, Interactive, Inc. All minted.
- **Epsilon** — once: Epsilon Data Management, LLC. Minted.
- **CoreLogic** — **absent from the registry file.** No CoreLogic
  registrant exists in the CSV, so no record was minted; records
  come only from the two sanctioned sources, and CoreLogic is in
  neither.
- **Adapt.io** — **absent from the registry file** (the file's only
  "Adapt" is StackAdapt Inc., a different company). Minted instead
  from the second sanctioned source, the SOM-DOC-11145 case
  evidence, cited as such in its `source`. Its `optout_url` is
  empty: the case describes the channel as the broker's
  privacy/opt-out page but states no URL, and the listing URL the
  search pass found identifies a person — which the registry schema
  cannot express (registry/README.md, the exclusion rule). The
  schema has no confirmed-holder field, so that marking lives here
  and in the panel-facing case counts only, never in the record.

## The writer path — proven end to end, and the gap inside it

The README's flow is inbox → writer → chain → mirror. What exists
and what does not:

- **Inbox: implemented and live.** `bin/ryd-submit` inserts through
  the public publishable key under RLS. Before this build the inbox
  had carried exactly one submission in its life: a synthetic
  fixture from 2026-12-01, still pending — the writer had never run.
- **Writer: no program exists.** A grep of the plugin and the
  workspace finds no writer implementation anywhere; the README
  names the mechanism — "the writer runs through the Supabase
  Management API" — and the connector doc reserves that path for it.
  The writer is a role the Management API performs, not a shipped
  binary. **This is the seam, at full size:** acceptance is a manual
  act through the Management API until someone builds the writer.
- **This build performed the writer act** through that documented
  path: (1) Adapt.io submitted through `bin/ryd-submit` → pending;
  (2) Management-API acceptance — the Adapt.io submission marked
  `accepted`, the 2026-12-01 fixture marked `rejected` (its own
  evidence note says "safe to discard at review"; this build was
  the review), and all 613 new chain records loaded into
  `registry_records` in chain order; (3) the public mirror then read
  **647 records, head `e1790aad6e1c7f0c95c8550a0bd6520ef818cb9ce733aca71870e6bdd31aa1a2`**,
  equal to the local log in count and head. Submissions now stand:
  1 accepted, 1 rejected, 0 pending.
- **Client half: worked exactly as designed.** `bin/ryd-sync` on
  OMEN-02 verified its local 34-chain, fetched the 613-record diff
  from the mirror, verified every link before appending, and landed
  at 647; a second run reads "in sync". The live probe's coverage
  block on the box now reads `brokers_total: 647`.

## What the new records are — and are not

Every one of the 613 is `provisional: true`, status `untested`.
Registration breadth is not an opt-out path: nothing enters as
verified, and a record here means "this broker is registered in
California; its opt-out path is not yet mapped". 612 of the 613
carry an `optout_url` — precisely the consumer-rights page URL the
CSV itself states for that registrant (bare hosts in the file were
prefixed `https://`, values carried exactly as written; where the
file lists several, the first stated). That URL is the registrant's
own pointer to where consumers exercise CCPA rights; it is not a
tested opt-out endpoint, and the status field says so. The live
coverage sentence on the box is the truth of the expansion:
**647 total, 0 gone, 647 not started** — with the founder's two
recorded requests standing in the case layer (`requests_recorded:
2`), untouched by this build, as were DROP and all case state.

## Disclosures (corrections made inside this build, before any
## downstream consumed the first pass)

1. **First mint discarded and re-run.** The first pass of
   `expand_registry.py` extracted rights URLs with a regex that
   swallowed the `;` separators in multi-URL cells — 109 records
   carried joined URLs. The batch had not yet been published to the
   mirror or the box (both still at 34), so the local log was
   restored from `registry/records.jsonl.bk-11147`, the extractor
   fixed (first stated URL per registrant), and the mint re-run.
   Final count is identical; no edited history exists downstream
   because the first pass never left this machine.
2. **MANIFEST head definition corrected.** The expansion's first
   manifest write repeated the seed mint's original error — sha256
   of the last raw line — which the 2026-11-30 `head_correction`
   had already fixed once. Corrected in the same act to the last
   record's `hash` field, the head definition `ryd-sync` and the
   mirror's `registry_head` view both use; the mirror agrees
   (`e1790aad…`). The correction is also recorded in MANIFEST.json
   as `head_correction_11147`, and the script now carries the right
   definition with the reason in a comment.

## Seams

- **No standing writer.** Acceptance is a manual Management-API act
  (above). Every future registry addition repeats it until the
  writer is built.
- **Provisional breadth.** 613 untested records widen the tracked
  set; the hand-mapped opt-out set is still the seed's. DROP remains
  the instrument that reaches all 625 registrants at once.
- **The CSV is a snapshot.** Fetched 2026-12-07 PT (2026-12-08 UTC),
  pinned by sha256 in every record it sourced and in MANIFEST.json.
  The registry file will move; a future expansion re-runs the same
  path (the script refuses to double-mint, so a refresh is a new
  diff against an updated source — that refresh grammar is future
  work, named here, not built).
- **Plugin version did not move** (0.5.8): no plugin code changed.
  The fleet registry row stands. Rendering of the coverage bar at
  647 on the box is the founder's grade, as always.
