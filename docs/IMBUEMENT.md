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
