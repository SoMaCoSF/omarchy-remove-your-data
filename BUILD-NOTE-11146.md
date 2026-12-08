<!-- SOM-DOC-11146-v1.0.0 -->
# BUILD-NOTE-11146 — the graphical Roster seat: person card, chips, coverage bar, queue tiles

> **STAMP:** SOM-DOC-11146 (pre-assigned by Prime, ledgered
> before dispatch) · plugin `somacomarchy.removeyourdata`
> **0.5.7 → 0.5.8** · built on the 11145-fixed base · installed
> on OMEN-02 2026-12-07.
> **BUILDER:** `cd ~/workspace/omarchy-plugin/omarchy-remove-your-data`
> — `bin/ryd-probe` (two new blocks), `Probe.qml` (views),
> `Panel.qml` (the Overview seat + queue tiles),
> `tests/test_tabs.py` (probe fixtures + the seat census).
> Install on the box: `bin/ryd-plugin-update`.
> **VALIDATOR:** `python3 -m unittest discover -s tests` →
> **93/93 OK**, the QML load gate among them (Panel.qml,
> Service.qml, Content.qml loaded under the fleet qml-rig's
> real Qt6 runtime, no invalid-assignment warnings); install —
> `Panel.qml` and `bin/ryd-probe` sha256-identical local =
> box; the box probe's live output reads the founder's true
> standing (below).
> **THE MATH:** probe contract grows by two blocks; the seat
> renders exactly them. Live box read at install: criteria
> 6/6 (blocking 4/4), identifiers 7 across 6 kinds, coverage
> 34 total / 0 started / 34 not started, requests recorded 2,
> queue 0 / 0 / 0 / 0. Gold budget: zero new gold — the only
> accent in the new seat is the missing-required marker, the
> alert grammar overdue already used.

```mermaid
flowchart LR
    DB[("takedown.db<br/>(read-only)")] --> P["bin/ryd-probe<br/>intake + coverage blocks<br/>booleans + counts only"]
    P --> Q["Probe.qml views<br/>criteria · identsByKind<br/>brokersTotal/Started/Gone"]
    Q --> S["Roster seat Overview<br/>person card + ring + checklist<br/>identifier chips · coverage bar"]
    Q --> T["What's next<br/>four queue tiles"]
```

## What the seat is now

The founder's words: "we need to rethink the ux — the panel
needs to be much more graphical." The Roster seat leads with a
new **Overview** group, gloss-first in the estate's
meaning-layer law — each visual's first line is what it means,
receipts second:

- **Person card.** One sentence of standing ("Intake
  complete — the primary record is whole, the pack can run…"
  / "Intake in progress — N of 4 required pieces are in…"),
  then the picture: a Canvas progress ring (criteria met over
  six) beside the six-criterion checklist itself — legal name,
  residency, current city or address, a mailbox they can open,
  phones, sites to keep — each marked **in** / **missing**
  (accent, the panel's act-now color) / **optional**.
- **Identifier chips.** What the roster holds, by kind, as
  chips with counts — `name · 1`, `city · 2`, `email · 1`,
  `phone · 1`, `kept pages · 1`, … — in a fixed kind order.
- **Broker coverage.** A sentence ("34 brokers in the
  registry, none with a case yet — 2 statutory requests
  recorded") over a segmented bar in broker units: gone /
  in progress / not started, with the legend counts beneath.
- **Queue tiles.** The four "What's next" counts (need you /
  waiting / overdue / gone) are bordered tiles now; same
  numbers, same labels, same grouping, overdue's border
  joining its number in accent when it is non-zero.

Everything below the Overview — the What's next prose, the
run/ask buttons, the chat, dashboard, engine, updates, state,
and docs seats — is untouched.

## The data, and the law it keeps

`bin/ryd-probe` gains two blocks, additive to the fixed
contract:

- `intake` — primary present (bool), intake complete (bool),
  people + identifier totals, identifier counts by kind, and
  the six criteria as booleans. The criteria logic is patch
  180's checked list ported read-only into the probe (the
  probe never imports the engine's write paths — its standing
  pattern, cf. the queue fallback port).
- `coverage` — brokers total (the registry's minted count),
  started / gone / not started in distinct-broker units from
  `broker_case`, and recorded statutory requests from
  `privacy_request`.

The counts-only law (SOM-DOC-11017) stands untouched and is
the reason the card can be graphical at all: the panel renders
the *state* of the removal campaign — booleans and tallies —
never its contents. No name, identifier value, broker name,
or listing URL crosses into QML; the person card is a card
about a person, carrying nothing of the person. Values remain
where they belong: the workspace DB, the loopback dashboard,
and `ryd-intake` in a terminal.

The panel stays read-only against the engine: the Overview
displays; intake acts stay in `ryd-intake` and the dashboard,
as before. (The seat's pre-existing acts — Run next pass,
Ask/Drive with Tessera — are unchanged.)

## Tests

- Two new probe fixtures (`IntakeCoverageProbeTests`): the
  empty state reads absent-not-invented (criteria null,
  coverage = the registry total, all unstarted), and a
  fixture DB reads back exact criteria booleans, kind counts,
  and broker-unit coverage.
- The tab-wiring census moved 6 → 7 gated groups: the
  Overview seats on the roster tab under the same
  not-missing gate as every pre-existing group; the test now
  records why.
- QML load gate green on the final bytes; delimiter balance
  holds.

## Seams

- **Rendering is UNVERIFIED** — the gate proves the surfaces
  load and create under the rig's Qt6; what the seat looks
  like on OMEN-02's screen is the founder's grade, as with
  every panel in the fleet.
- The criteria port is a second implementation of patch
  180's list: if the engine's criteria change, the probe's
  port must follow in the same act (the probe header and
  this note both say so).
- `Content.qml` (the container surface) inherits the new
  probe views but renders none of them yet — its counts-only
  standing line is unchanged; giving the container the same
  overview is a separate build if the founder wants it.
