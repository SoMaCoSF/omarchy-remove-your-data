# Remove Your Data panel for Omarchy (somacomarchy.removeyourdata)

The Omarchy harness for [remove-your-data](https://github.com/k7cfo/remove-your-data):
data-broker removal with statutory clocks, native to the desktop.

remove-your-data is a local program by Nick Newsom (@k7cfo) that runs a
data-broker removal campaign out of a single SQLite workspace on your own
machine: it tracks which brokers hold your listings, files removal and
opt-out requests under the privacy law that applies to you, computes the
statutory deadline for each request from the date the broker received it,
classifies the replies, and prepares the next escalation draft when a
broker goes silent or refuses. The program itself sends nothing. Every
letter it prepares waits for your approval, and you send it yourself.

This plugin makes that campaign an OS-native act. The state of the
campaign sits in the bar. The working surface is one panel away. The
upstream dashboard, which is where the details live, opens on loopback
from a button. A reminder speaks only when a case needs you or a clock
has run out. Nothing about the campaign leaves the machine through this
plugin: the panel and the bar read counts from a local probe, and counts
are all they ever see.

This is the DELETE-ME half of the estate's privacy doctrine, built as a
desktop citizen: DELETE-ME is the removal campaign itself, run under
statute with an evidence ledger. BLOCK-THEM is the other half, and it
shows up here as a design constraint: identifiers never leave the
machine, the probe emits counts only, and the one surface that shows
details binds to loopback and nothing else. The design record is
docs/DESIGN.md.

## What it does

- Bar widget: one glanceable line. A gold dot and the counts when a
  statutory clock is overdue or a case needs you; a dimmed word when
  all is quiet. Gold appears in no other state.
- Panel: the engine state (installed, pinned commit, patches applied
  out of the disclosed queue), the four queue groups as counts (needs
  you, waiting, overdue, gone), open clocks and the next due date, the
  reminder state, and the actions: open the dashboard, start or stop
  it, run the next pass, install or update the engine.
- Probe: bin/ryd-probe reads the workspace and emits one JSON
  object of counts and state. It is the only bridge between the
  workspace and the shell, and it carries no names, no broker names,
  and no identifiers by construction.
- Dashboard service: bin/ryd-serve starts and stops the upstream
  dashboard server (127.0.0.1:8765). It starts only from an explicit
  panel action, never at login.
- Reminder: bin/ryd-remind plus a systemd user timer supply the
  cadence upstream deliberately does not ship (see below).
- Chat: the panel's Chat with Tessera group (bin/ryd-chat) is the
  thread-aware form of ryd-ask, built for intake — the engine's
  one-question-at-a-time questionnaire a one-shot box cannot hold.
  Ask mode stays counts-only; Drive mode adds the engine recap and
  the thread. Engine commands the model proposes run only on the
  person's tap, one at a time. Nothing is ever sent.

## The three layers

1. **The engine, pinned.** The plugin installs remove-your-data at a
   pinned upstream commit into its own managed location. The workspace
   (the removal ledger: people, brokers, cases, clocks, evidence) lives
   outside any clone, in a directory of mode 0700 with a database of
   mode 0600, exactly as upstream's own layout requires.
2. **The patch queue, disclosed.** Fred Nix (@nixfred) has 57 hardening
   pull requests open against upstream. A named subset of them, the
   ones load-bearing for running the engine as an unattended desktop
   service, is cherry-picked onto the pinned copy with its regression
   tests. Every patch is named, with its upstream URL and state, in
   docs/PATCHES.md. Each patch is PROVISIONAL: when Nick merges the PR
   upstream, the local patch is dropped and the pin rebased. The panel
   shows the count (patches applied / queue size) so the baseline is
   never a secret: it is upstream master plus N disclosed patches,
   never presented as plain remove-your-data.
3. **The native shell.** Probe, bar widget, panel, dashboard service,
   and reminder, written for Omarchy in the same shape as the estate's
   tessera plugin. The shell renders what the engine computes. It adds
   no grouping, no deadline, and no verdict of its own.

## How the campaign works (upstream's rules, kept verbatim)

- **Clocks are statutory and verified.** A case's deadline is computed
  at read time from the law pack for the person's jurisdiction and the
  receipt date recorded when the request was filed. No receipt date, no
  clock: the case reads as unverified, and an unverified deadline
  produces a reminder, never a draft.
- **Overdue is computed, not stored.** A case is overdue when today is
  past its verified due date. Upstream's clock table has an overdue
  status value that no code path writes; the probe recomputes the
  comparison at read time, like the engine's own report does.
- **Claimed is not gone.** A broker's reply saying "removed" marks the
  case claimed-removed and starts a recheck window. Gone is recorded
  only when a recheck finds the listing actually missing. A listing
  that reappears reopens the case.
- **Escalation is a ladder with drafts.** Past a deadline, the engine
  prepares the next rung's draft (follow-up, final notice, regulator
  complaint; an appeal draft on refusal, where the law pack has one).
  Drafts wait in the workspace as awaiting approval. You read them in
  the dashboard and send them yourself, from your own mail, and only
  then mark them sent.
- **The four groups are the whole queue.** Needs you, waiting, overdue,
  gone. The same grouping feeds the upstream dashboard, the `next`
  command, and this panel.

## Install

Plugin: install through Omarchy's plugin manager (look for Remove Your Data),
or clone this repository into your Omarchy plugins directory and
restart the shell. The bar widget and panel appear once the plugin is
loaded.

Engine: open the panel and press **Install engine**, or run
bin/ryd-install from a terminal. Install fetches the pinned
upstream commit, applies the disclosed patch queue with its tests, and
creates the workspace. Updating later is the same path through
**Update engine** (bin/ryd-update): the pin moves only when this
repository's pin moves, and the patch count is re-reported after.

First run: the campaign's intake (who is being removed, which
identifiers, consent, jurisdiction) happens in the upstream flow,
reached from the dashboard and the engine's own commands. The panel
deliberately has no intake form: identifiers are typed into the
workspace's own surfaces, never into shell chrome.

## Configuration

One setting, carried in the manifest schema: the probe refresh
interval (default 60 seconds, bar widget and panel). Everything else
is the engine's own configuration, which lives in the workspace:
cadence (default weekly), anonymity mode, per-person timezone and
paused state. Edit those in the dashboard's settings page or the
workspace files, where upstream put them.

## The local agent seat (Tessera)

Upstream built this engine to be driven by an agent. On Omarchy,
that agent is the local one: `ryd-ask` talks to the Tessera server
the somacomarchy.tessera plugin runs on this machine. Counts mode
hands the model the queue counts and nothing else, and it advises.
`ryd-ask --drive` adds the engine's own recap, and the model returns
a concrete plan with exact commands and drafts. It executes
nothing; every act stays yours. No cloud bot ever sees the intake.

## The dashboard

The dashboard is upstream's own server, not a re-render: the roster,
the report, the settings page, the privacy landscape, and the draft
views, served at http://127.0.0.1:8765. It has no login, by upstream's
design, because it binds to loopback only and refuses any other bind,
checks the Host header on every request (the DNS-rebinding defense),
and restricts POSTs to loopback clients with a matching origin. Two of
the Nix hardening PRs in the queue exist for this surface: one keeps a
stalled connection from wedging the server, one makes /health answer
from the route instead of a database read. The panel starts and stops
the server; it never proxies or copies what the dashboard shows.

## The reminder

Upstream ships no daemon and no notification code, on purpose. Its
design is: cadence is data (a per-person cadence, weekly by default),
a host scheduler re-invokes the queue pass, and the tool prints its
own notify rule at the end of every queue read: notify the user only
for Needs you and Overdue. Waiting on a broker and confirmed gone stay
in the log.

The plugin supplies the host side of that design and nothing more:
bin/ryd-install registers a systemd user timer, and
bin/ryd-remind runs the queue read and applies the printed rule.
If nothing is in needs-you or overdue, the reminder is silent. The
panel's Reminder group shows the timer state and lets you run a check
on demand.

## Privacy posture

- **The program sends nothing.** remove-your-data has no send path.
  It prepares drafts; the person sends them. This plugin adds no send
  path either: no button in the panel transmits anything to a broker.
- **Everything is local.** The workspace is mode 0700 on an encrypted,
  non-synced disk (upstream's stated requirement; the SQLite file is
  not application-encrypted). The probe, the panel, and the bar read
  counts from that workspace and display counts only.
- **The dashboard is loopback-only**, behind upstream's Host-header
  and origin checks, and is started only by an explicit action.
- **The only network paths are upstream's opt-ins.** The engine has
  exactly two network callers: an optional leftover scan through
  SerpApi, which requires both an explicit flag and your own API key
  and is watch-only (it files nothing), and a fetch of the public CPPA
  broker registry, which carries no personal data. The plugin enables
  neither by default and adds no network call of its own except
  fetching the pinned upstream source at install and update time.
- **Government ID is never requested or transmitted.** When a broker
  demands ID, upstream's guidance, which the plugin keeps, is to stop:
  do not send a government ID, passport, driver license, Social
  Security number, or payment card. The alternatives are the ones the
  law pack and the broker's own process allow (attestation, the
  identifiers already on the listing, a regulator complaint), and the
  draft ladder has a rung for exactly that refusal.

## Honest seams

- The panel and bar are device-unverified until they run on a real
  Omarchy installation; the QML mirrors the tessera plugin's proven
  shapes, but no Omarchy box has rendered this plugin yet.
- The baseline is a patch queue, with the merge debt that implies. If
  upstream rejects or rewrites a queued PR, the local patch is
  maintained until the plugin re-converges. The queue is capped at
  what the service surface needs for exactly this reason.
- Upstream's verify-link safety check uses a last-two-labels domain
  rule that is wrong for multi-part public suffixes (a broker on a
  .co.uk host is the standing example). Nothing opens links
  automatically, and the verdict is advisory, but the seam is
  inherited and named here rather than silently carried.
- The dashboard's no-login posture assumes a single-user machine.
  Another local user's process is also loopback. On a shared machine,
  keep the dashboard stopped except while you are using it.

## Credits and license

Upstream engine: remove-your-data, © 2026 Nick Newsom (@k7cfo),
released under the Apache License 2.0. This plugin is a derivative
work built on that engine; it is named Remove Your Data, not remove-your-data,
and Nick Newsom has not endorsed this plugin or the SoMaCoSF estate.
Credit is given because the work is his, not as a claim on his name.

Hardening pull requests: Fred Nix (@nixfred), whose 57 open PRs
against upstream are the source of the plugin's patch queue. The
subset applied here, with states and upstream links, is recorded in
docs/PATCHES.md.

Plugin (shell, probe, panel, reminder, design): SoMaCoSF, shipped
under Apache-2.0 alongside the engine it wraps. Design record:
docs/DESIGN.md (SOM-DOC-10970). Agent operation of this plugin is
governed by SKILL.md (SOM-DOC-10972), whose first rule is the
campaign's own: nothing is ever sent by the agent or the panel.
