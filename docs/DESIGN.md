<!--
===============================================================================
file_id: SOM-DOC-10970-v1.0.0
name: DESIGN.md
description: The somacomarchy.removeyourdata plugin design record: how remove-your-data (Nick Newsom, Apache-2.0) becomes an Omarchy-native privacy service: the DELETE-ME / BLOCK-THEM doctrine mapping, the three-layer shape (pinned engine, disclosed patch queue, native shell), the host-supplied reminder design, and the seams carried in the open.
project_id: SOMACOMARCHY
category: doc
tags: [omarchy, remove-your-data, plugin, privacy, data-broker-removal, design]
created: 2026-11-30
modified: 2026-11-30
version: 1.0.0
-->

# DESIGN: Remove Your Data, remove-your-data as an Omarchy citizen

The plugin in one sentence: the removal campaign runs where the person
already lives, on the desktop, with its state in the bar and its details
behind a loopback door, and the machine never holds a send button.

Upstream is remove-your-data by Nick Newsom (@k7cfo), Apache-2.0,
© 2026 Nick Newsom: a local, stdlib-Python program that runs a
data-broker removal campaign from a SQLite workspace, computing
statutory deadlines from law packs and preparing escalation drafts that
the person sends. The harvest record for the upstream read is
SOM-DOC-10968 (ANATOMY) and SOM-DOC-10969 (the nixfred PR campaign);
this document is the plugin's own design record and cites them rather
than repeating them.

## Architecture

```mermaid
flowchart LR
    subgraph shell["Native shell (this plugin)"]
        BAR["BarWidget.qml<br/>glyph + counts"]
        PANEL["Panel.qml<br/>groups + actions"]
        SVC["Service.qml<br/>probe warm, serve lifecycle"]
        PROBE["bin/ryd-probe<br/>counts-only JSON"]
        REMIND["bin/ryd-remind<br/>notify rule"]
        TIMER["systemd user timer<br/>remove-your-data-remind.timer"]
    end
    subgraph engine["Engine (pinned upstream + patch queue)"]
        RYD["remove-your-data @ pin<br/>+ patches per docs/PATCHES.md"]
        DASH["upstream dashboard<br/>127.0.0.1:8765"]
        WS[("workspace 0700<br/>SQLite ledger 0600")]
    end
    PERSON["the person"]
    BROKER["data brokers"]

    BAR --> PROBE
    PANEL --> PROBE
    SVC --> PROBE
    PROBE -->|"read-only queue read"| RYD
    RYD --> WS
    PANEL -->|"ryd-serve start/stop"| DASH
    DASH --> WS
    TIMER --> REMIND
    REMIND -->|"read-only queue read"| RYD
    REMIND -->|"needs-you or overdue only"| PERSON
    RYD -.->|"drafts, awaiting approval"| PERSON
    PERSON -->|"sends, from their own mail"| BROKER
    BROKER -.->|"replies, recorded in the workspace"| WS
```

The load-bearing shape in the diagram: there is no arrow from the
shell or the engine to a broker. Drafts flow to the person; sending is
the person's act, outside the program entirely. Every other arrow is
a local read or a local process start.

## The doctrine mapping: DELETE-ME and BLOCK-THEM

The estate carries a standing privacy doctrine in two halves, built
earlier as a stub. This plugin is where the first half stops being a
stub.

**DELETE-ME is this plugin's act.** The removal campaign itself:
listings found, requests filed under the applicable law pack, statutory
clocks computed from recorded receipt dates, replies classified,
escalations drafted rung by rung, removals proven by recheck rather
than accepted on a broker's word. Upstream implements every part of
that act; the plugin's contribution is citizenship, not reinvention:
the campaign's state lives in the bar, its working surface is a panel,
its cadence is kept by the host, and its install is one button. A
removal campaign that lives in a repo you have to remember to open is
a campaign that stalls; DELETE-ME as an OS act means the overdue clock
finds you.

**BLOCK-THEM is the constraint the plugin is built under.** Identifiers
never leave the machine. Concretely:

- The probe emits counts only. Its JSON contract has no field that
  could carry a name, a broker, an address, or a listing URL, so the
  bar and the panel cannot leak what they cannot hold.
- The one surface that does show identifiers, the upstream dashboard,
  stays behind upstream's own guard stack: loopback bind with any
  other bind refused, a Host-header check on every request, POSTs
  restricted to loopback clients with a matching origin. The plugin
  starts that server only on an explicit action and never proxies it.
- Two hardening PRs in the patch queue exist specifically for this
  surface: #75 (the server must not wedge under stalled connections)
  and #81 (/health answers from the route, not a database read, so a
  health badge is fast and truthful). The queue record is
  docs/PATCHES.md (SOM-DOC-10971).
- The engine's own transmission surface is upstream's, and it is two
  opt-in callers (a SerpApi leftover scan that files nothing, and a
  public registry fetch with no personal data). The plugin enables
  neither and adds no caller of its own beyond fetching the pinned
  source at install and update.
- Government ID is outside the system entirely: never requested,
  never stored for transmission, never sent. A broker demand for ID
  is a stop condition with named alternatives, per upstream's
  guidance, not a form field.

## The three layers

1. **Pinned engine.** remove-your-data at a pinned commit, installed
   by bin/ryd-install into a plugin-managed location, workspace
   outside the clone at mode 0700, database 0600, evidence files 0600
   in 0700 folders, all per upstream's own layout rules.
2. **Disclosed patch queue.** A named subset of Fred Nix's (@nixfred)
   57 open hardening PRs, cherry-picked with their regression tests,
   recorded in docs/PATCHES.md. See the doctrine section below.
3. **Native shell.** Probe, Service, BarWidget, Panel, reminder: the
   tessera plugin's proven shapes (own Probe per surface, plugin-dir
   path derivation, lifecycle through plugin bins, state never
   invented in QML) re-pointed at a counts-only contract.

## The reminder design

Upstream has no daemon, and that is a design decision, not a gap: its
author's rule is that a host scheduler the person already trusts
re-invokes the queue pass, and the tool itself prints the notify rule
at the end of every queue read: notify the user only for Needs you and
Overdue. Cadence is data (per-person, weekly by default), stored in
the workspace settings, and a paused setting suppresses the work
entirely.

The plugin implements exactly the host side of that contract:

- bin/ryd-install registers one systemd user timer
  (remove-your-data-remind.timer). One timer, one re-invocation, nothing
  resident.
- bin/ryd-remind runs the read-only queue read and applies the
  printed rule: it surfaces a notification only when needs-you or
  overdue is non-zero, and is silent otherwise. Waiting and gone are
  log facts, not notifications.
- The reminder never runs the write-shaped `next` pass. Upstream's
  `next` materializes drafts as a side effect (ANATOMY seam S2); a
  reminder that mutates the ledger while claiming to only look at it
  would be a lie in the plugin's own log. Draft preparation is a
  panel act (Run next pass), where the person can see it happen.
- The panel's Reminder group reads the timer's enabled state and runs
  a check on demand. It does not keep a second cadence of its own.

## The patch-queue doctrine

The baseline is upstream master at a pin plus a named subset of the
nixfred PRs: 14 PRs chosen because each is load-bearing for running
the engine as an unattended desktop service (schema and clocks,
consent and ledger integrity, dashboard and serve robustness, reply
state and queue correctness, card redaction, the link guard pair,
intake completion, the error contract). The full table, with upstream
URLs and per-PR state, is docs/PATCHES.md (SOM-DOC-10971); this
document states the doctrine, not the table.

- **Every patch is PROVISIONAL.** It is unmerged upstream code, and it
  is labelled that way in the queue record, in the README, and in the
  panel's engine line (patches applied / queue size). The baseline is
  never described as plain remove-your-data.
- **Graduation is mechanical.** When Nick merges a PR upstream, the
  corresponding local patch is dropped, the pin is rebased past the
  merge, the full upstream suite plus the patch regression tests run,
  and the queue record is updated in the same change. A patch that
  upstream rejects or rewrites is re-read on its merits: keep carrying
  it only if the defect it fixes is still real and still
  service-load-bearing, and say so in the record.
- **The queue is capped by the surface, not by enthusiasm.** 57 PRs
  exist; 14 ship. Each addition must name the service behaviour it
  protects. Panel-visible behaviour changes from queued PRs (the
  overdue group existing at all, card redaction, dashboard contrast
  and labels) are expected diffs, recorded in the harvest analysis
  (SOM-DOC-10969 section 6), not surprises.
- **Tests travel with patches.** A cherry-pick without its regression
  tests does not enter the queue; the suite runs after each merge
  wave, not only at the end.

## Queue and clock semantics the shell depends on

- The four groups (needs_you, waiting, overdue, gone) are computed per
  case at read time by upstream's planner and are identical across
  the dashboard, `next`, the report, and this panel. The shell adds
  no fifth group and renames none.
- Overdue is a computed comparison (today past the verified due date),
  never a stored state. See the seams: master's `clock.status` value
  for overdue is dead state, so the probe recomputes at read, like
  the engine's own report path does.
- Claimed-removed is a needs-you state with a recheck window, not a
  success state. Gone requires a recheck outcome of missing, recorded
  by whoever ran the check against the listing's exact public URL; an
  error page, a 403, or a timeout is opacity, not a drop, and must
  never be recorded as missing.
- An unverified deadline (no receipt date, universal fallback pack,
  pack mismatch) yields a reminder at 14 days and no draft, ever. The
  shell surfaces this as needs-you with the engine's own reason, and
  the panel's copy says why a draft was not prepared.

## Seams, printed honestly

- **Panel QML is device-unverified.** The QML mirrors
  somacomarchy.tessera's shapes (imports, Probe pattern, FloatingWindow
  ownership, shell facade close path), but this plugin has not rendered
  on an Omarchy box. First device run is a verification act, not a
  formality, and any claim about the panel working is UNVERIFIED until
  then.
- **Overdue is recomputed at read because master's clock.status is
  dead state.** The schema admits an overdue status and a view selects
  it, but no code path writes it (ANATOMY seam S4). Any consumer
  reading the clock table directly would conclude nothing is ever
  overdue. The probe therefore derives overdue from the case planner
  at read time and never trusts the column.
- **The verify-link registrable() suffix seam is inherited.** Upstream
  judges a verification link's host by its last two labels, which
  computes the registrable domain of a .co.uk broker as co.uk itself,
  matching any other .co.uk host (ANATOMY seam S1, the harvest's top
  seam). Mitigations today: nothing opens links automatically, the
  verdict is advisory to a person or agent who also gets the verify
  guidance, and the broker set the engine ships for is overwhelmingly
  single-label-suffix domains. A future fix swaps in a real
  public-suffix list; until then the seam is named here and in the
  README, not silently carried.
- **The dashboard assumes a single-user machine.** Loopback is not
  authentication (ANATOMY seams S5 and S6): another local user's
  process is also 127.0.0.1. The plugin's answer for v0.1.0 is
  operational (the server runs only while started, and the README
  says to keep it stopped on shared machines); a per-workspace token
  is the named future hardening, deliberately not improvised here.
- **The reminder's last-outcome line is session-scoped in v0.1.0.**
  The panel shows the timer state and the outcome of checks it ran
  itself. A persistent last-outcome record lands with the reminder's
  state file in a later build; until then the panel does not pretend
  to remember runs it did not see.
- **Reply timestamps upstream are synthetic noon** (ANATOMY seam S7):
  the receipt date is exact, the receipt time is a convention. The
  shell shows dates, not times, for anything reply-derived.

## What the plugin deliberately does not do

- It does not send, schedule a send, or mark anything sent. Mark-sent
  is upstream's ledger act, taken after the person confirms their own
  send (SKILL.md states the agent-side law).
- It does not re-render the dashboard. The details live in upstream's
  pages; a second renderer would drift from the engine's own
  scrubbing (the dashboard's queue path strips draft text before
  anything page-facing sees it) and would put identifiers into shell
  chrome for no gain.
- It does not name itself remove-your-data (Apache section 6 care),
  and it does not present the patch queue as upstream's code. Credit
  runs the other way: upstream is Nick's, the PRs are Fred's, the
  shell is SoMaCoSF's, and each surface says so.

## The v0.2.0 tranche — questionnaire, block pack, ID-demand (founder-directed 2026-11-30)

Specced the day v0.1.0 landed, from the founder's run-it-on-myself
session. Not built in v0.1.0; this section is the contract for the
next build round.

### The intake questionnaire

A local form, served by the plugin on loopback, writing straight
into the workspace (files 0600, directory 0700). Values never pass
through a chat, a log, or a report. Fields:

- Legal name, plus aliases (maiden, variants, misspellings seen in
  listings).
- Date of birth (matching key; the engine never transmits it beyond
  what a listing already shows).
- State of residence (selects the law pack; California routes to
  DROP first, per upstream).
- Emails: the filing alias, plus every address the person has used
  (matching keys).
- Phone numbers, current address, past addresses (10 years).
- Usernames and handles.
- Driver's license NUMBER (typed input only — founder ruling
  2026-11-30: no license image upload, ever). Class: RESTRICTED
  identifier. Stored in the workspace identifier table; never
  printed by the probe, the dashboard, a report, or a log; masked
  anywhere a human surface lists identifiers; excluded from exports
  unless the person explicitly includes it per export. The engine
  never sends it — it exists so the person can complete a broker's
  own verification step themselves, on the broker's channel.
- Household members, each a separate person row with their own
  consent state (upstream consent gating applies per person).

Never collected, by design: Social Security number, license or
passport images, passwords, payment data.

### The ID-demand workflow (replaces any ID upload)

When a broker reply classifies as needs_id, the case surfaces in
Needs you with the alternatives ladder: (1) ask what the broker
actually needs to match — often name + address + DOB already in the
listing; (2) a redacted document the PERSON sends themselves
(number covered, name/address/photo visible) or a utility bill;
(3) the state-law request path, which does not require ID beyond
reasonable verification. The workspace records a receipt only:
broker, date, document class. No image enters the workspace at any
point.

### The BLOCK-THEM pack

The doctrine's other half, as plugin features:

1. Never-store filter. A blocklist of identifiers (values or
   patterns) checked before every workspace write — DB, logs,
   exports. A blocked value is refused at the write, and the refusal
   itself logs no value.
2. OS-level domain blocking. A curated blocklist built from the
   broker registry's domains plus known tracker domains, applied at
   hosts-file or local-DNS level, toggled from the panel, with the
   blocked count shown. Reversible in one click; the list is data,
   versioned with the plugin.
3. Platform export importer. The person drops in a Google Takeout,
   Meta, or Amazon data download; the plugin parses it LOCALLY and
   extracts the identifier graph the platforms hold — device IDs,
   advertising IDs, IP addresses, location points — into the
   person's identifier set (for matching) and the blocklist (for
   blocking). The export file itself is deleted after import at the
   person's option, or kept in the workspace at 0600. Nothing is
   uploaded anywhere; this is the FAANG mirror of the broker work:
   what they hold on you becomes your list, not theirs.

### Run-on-yourself mode

The plugin's first real user is its owner. Intake via the
questionnaire, first pass = search-then-file (upstream's share-less
rule: file only where a listing is actually found), CA DROP first
for California residents, drafts always awaiting the person's own
send. The workspace created for a real run is the same workspace the
panel and reminder read; an engine update never touches it.

## The Tessera tie-in (SOM-DOC-10973, founder-directed 2026-11-30)

The engine upstream is built to be driven by an agent ("just point
your AI at it"). On an Omarchy machine, the agent that should hold
that seat is the one already living there: Tessera's local model,
served by the somacomarchy.tessera plugin. The tie is contractual,
not entangled: this plugin consumes the Tessera server's existing
public contract (port file in the tessera state dir, GET /v1/models,
POST /v1/chat/completions), the same contract the tessera panel's own
ask uses. Neither plugin depends on the other's code.

**bin/ryd-ask** is the seam, in two modes:

- Counts mode (default): the model receives the probe's queue
  counts and nothing else. It advises on next actions. The panel's
  privacy contract survives intact: no identifier exists in the
  context, so none can be repeated, logged, or leaked by the model.
- Drive mode (--drive): the model additionally receives the
  engine's own `recap`, the read-only session-start brief upstream
  wrote for agents. It answers with a concrete plan: exact ryd.py
  commands and draft texts, in order, each marked with what the
  person must approve. This is the local-agent seat the founder
  described: hand the skill to the local agent and let it execute
  the campaign's thinking, while every act stays the person's.

ryd-ask executes nothing in either mode. Its system prompt carries
the campaign's laws (nothing is sent by the program; gone means
rechecked; California files DROP first; ID demands get the
alternatives ladder). The model name is read from the server, never
invented. If Tessera is not serving, ryd-ask says so and stops; the
plugin never starts a model server as a side effect of a question.

The panel surfaces both modes as buttons in the What's next
section: Ask Tessera (counts) and Drive with Tessera (recap). The
answer lands in the panel's notice area, the same surface every
other bin reports through.

Why local matters here, stated once: the hosted alternative in
upstream's own README is a cloud bot. Intake data in a cloud chat
is the exposure this whole tool exists to reduce. A model on the
same machine as the ledger keeps the campaign's data exactly where
the doctrine puts it: at home.
