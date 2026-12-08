<!-- SOM-DOC-10975-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-10975 | Remove Your Data broker registry (imbuuid) | SoMaCoSF -->

# The broker registry: imbuuid-native

Premise: the registry is a chain of identities, not a database of
rows. Every broker family carries a provisional imbuuid whose tail
commits to its canonical record (name, status, official opt-out,
source). The registry log is append-only and hash-chained; anyone
can re-run the chain and check that history was never edited.

```mermaid
flowchart LR
  PUB["anyone publishes<br/>broker intel + evidence"] --> INBOX["Supabase inbox<br/>insert-only, pending"]
  INBOX --> WRITER["registry writer<br/>validates, appends to chain"]
  WRITER --> LOG["records.jsonl<br/>hash-chained, signed head"]
  LOG --> MIRROR["Supabase mirror<br/>projected read API"]
  LOG --> CLIENT["installs: hash check on cadence"]
  CLIENT -->|head moved| SLURP["fetch the diff,<br/>verify chain, resolve locally"]
  CLIENT -->|head same| DONE["done, no slurp"]
```

## The sync protocol (founder-specified, 2026-11-30)

Supabase is where everyone publishes broker intel and where clients
check for updates. It is transport, not trust:

- **Publish**: a proposed broker record with its evidence receipt
  lands in an insert-only inbox table. Nothing enters the chain
  from the inbox directly.
- **Write**: the registry writer validates a proposal and appends
  it to the chain as a new record. Status changes are new records
  superseding old ones; nothing is edited, ever.
- **Check**: a client fetches one small thing, the current head
  (record count + head hash), on a cadence the user selects in the
  plugin settings (manual, daily, weekly). Same head: done.
- **Slurp**: head moved: the client fetches only the records after
  its own position, verifies the chain from its local head to the
  new head, appends locally, and resolves policy on its own
  machine. A mirror that lies about records fails verification; a
  mirror that is down changes nothing, because enforcement runs on
  the local copy.

## The exclusion rule

The registry schema cannot express a person. Broker-side facts
only: identities, domains, opt-out endpoints, classifications,
evidence about the broker. That a broker lists a particular person
is workspace data and never enters the registry, the inbox, or the
mirror.

## Status

v0 is seeded from upstream's STATUS.md at the plugin's engine pin
(e5d69b2): one identity per broker family, minted PROVISIONAL under
lane `ryd-broker` (type 0x520), defined in mint_registry.py. The
lane graduates into the substrate's lanes.json when the founder's
K1 rulings land. MANIFEST.json carries the record count, the head
hash, and the chain verification counts for the seed.

**Expansion (SOM-DOC-11147, 2026-12-07):** the registry now carries
the full California Data Broker Registry universe — 647 records.
`expand_registry.py` appended 612 identities minted from the CPPA
registry CSV (fetched through the pinned engine's own
`registry_pull.py` fetch; the preserved file and its sha256 live in
`registry/sources/`, with a Broker ID ↔ slug map beside it) and one
identity (Adapt.io) minted from SOM-DOC-11145 case evidence. Every
expansion record is PROVISIONAL, status `untested`: registration is
breadth, not a mapped opt-out path. The mirror carries all 647; the
writer acceptance that loaded it ran through the Supabase Management
API (no standing writer program exists — see BUILD-NOTE-11147.md).

**Writer (SOM-DOC-11168, 2026-12-08):** the standing writer program
now exists: `bin/ryd-writer`. It reconciles any interrupted decision
from `registry/writer-log.jsonl`, validates each pending submission
(public kind, payload whitelist, no submitted chain fields, the
local-zone scan, slug shape and uniqueness, name, source citation,
opt-out URL shape, status vocabulary — a `verified` claim is not
honored from the anonymous inbox and enters as `untested`, with the
downgrade recorded), mints accepted records PROVISIONAL through the
substrate store, loads them into the mirror, and flips each inbox
row with a `review` object carrying the outcome and, for rejects,
the reason. It verifies the mirror head against the chain head
before it reports, and a re-run over a decided inbox changes
nothing. `--dry-run` reports decisions without writing.

## Submissions are live

The mirror is live on Supabase and `registry/mirror.json` carries the
project URL and the publishable key. That key is public by design: row
level security lets it read this mirror and insert into the submissions
inbox, and nothing else. Anyone running the plugin can publish broker
intel with `bin/ryd-submit`; a submission lands as pending and enters
the chain only when the registry writer accepts it after checking the
evidence. The writer runs through the Supabase Management API, never
through the publishable key.
