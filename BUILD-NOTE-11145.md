<!-- SOM-DOC-11145-v1.0.0 -->
# BUILD-NOTE-11145 — the intake fix (patch 180 + ryd-intake), the founder's record entered, the pipeline run to its designed boundary

> **STAMP:** SOM-DOC-11145 (pre-assigned by Prime, ledgered before
> dispatch) · plugin `somacomarchy.removeyourdata` **0.5.6 → 0.5.7**
> · engine pin `e5d69b2`, patch queue 11/17 → **12/18** · exercised
> live on OMEN-02 2026-12-07.
> **BUILDER:** engine — author in the fork tree
> (`~/workspace/omarchy-plugin/ryd-fork`, branch `plugin-baseline`,
> the post-170 working tree), export
> `patches/180-fork-intake.patch`, disclose in `docs/PATCHES.md`;
> plugin — `bin/ryd-intake` + `tests/test_intake.py` in this repo.
> Install on the box: `bin/ryd-plugin-update` (snapshot → fetch →
> engine rebuild from the pin + queue → dashboard restart).
> **VALIDATOR:** engine — `cd ryd-fork && python3 -m unittest
> discover -s tests` → **212 OK** (204 post-170 + 8 new);
> patch application — the patch applies cleanly to the post-170
> tree and reproduces the exercised bytes exactly; plugin —
> `python3 -m unittest discover -s tests` → **91/91 OK**;
> install — box engine `scripts/ryd.py` and
> `tests/test_primary_intake.py` sha256-identical to the fork's
> exercised copies; receipt reads 12 applied / 6 dropped.
> **THE MATH:** store before: person 0, identifier 0 (the
> deadlock, verified by direct read). Exercise (fictional
> primary, snapshot first): 0/0 → person 1, identifier 3,
> intake_complete 1, pack past its gate → snapshot restored →
> **0/0 proven**. Founder record after intake: person 1,
> identifier 7 (name 1 + 6 entered), criteria 6/6, blocking 4/4.
> Pack: rc 0, no refusal, 27 query lines (box-side artifact).
> Law lane: attestation 1 recorded; plan = pack
> `us-ca@2026.10.29`, clocks 10 / 15 / 45 days; statutory
> requests recorded: 2 (privacy_request 1, 2).

```mermaid
flowchart TD
    A["store empty: person 0, identifier 0"] --> B{"any path creates<br/>the 'self' person?"}
    B -->|"seed_demo only —<br/>CLI excludes, dashboard coerces,<br/>refresh_family_intake early-returns"| C["DEADLOCK:<br/>pack / law-request / serp-check<br/>all gate on a flag nothing can set"]
    C --> D["patch 180: add-primary<br/>+ criteria-checked intake-complete"]
    D --> E["bin/ryd-intake:<br/>primary / ident / complete / readiness"]
    E --> F["exercise: fictional primary<br/>in → pack runs → snapshot restored → 0/0"]
    F --> G["founder record: intake complete 6/6"]
    G --> H["pipeline: pack · attest · law-plan<br/>search pass · 2 law-requests recorded"]
    H --> I["designed boundary: DROP filing + sends<br/>are the person's acts — prepared, not fabricated"]
```

## 1. The fix

The diagnosis (first crew, read-only; re-verified cheaply against
the installed bytes before any edit): the pinned engine deadlocks
intake by construction. No production path inserts a
`relationship='self'` person; the sole writer of
`intake_complete` returns early for `self`; three consumers gate
on the flag. Upstream PR #43 was the fix and sits in the queue as
patch 150, DROPPED after apply conflicts — PATCHES.md's own
words: onboarding is "impossible without raw SQL."

**Patch 180** (fork-local, `patches/180-fork-intake.patch`,
code + tests only per the queue's rule 5) re-exports #43's intent
against the post-170 tree:

- `add_primary_person` — creates the one primary: name
  (whitespace-normalized, required), self consent, stated
  residency, the workspace's timezone / cadence / anonymity
  defaults, household cap honored, plus its `name` identifier.
  A second primary is refused by name.
- `intake_criteria` — SKILL.md §1's required set as a checked
  list. Blocking: legal name (Q1); residency, with a
  state/province where Q2 requires one (Q2); a current city or
  address (Q3); a mailbox the person can open (Q5). Reported,
  never enforced: phones (Q4 — "none" is a valid answer that
  leaves no row to check) and keep sites (Q9).
- `complete_intake` — primary-only; refuses with the unmet
  criteria named; otherwise sets the flag.
- CLI: `add-primary`, `intake-complete` (`--person-id` defaults
  to the primary; `--check` prints the list and writes nothing).
- Coverage: `tests/test_primary_intake.py` (8 tests) — the
  first-session flow to a search pack, the criteria refusal,
  check mode, the one-primary rule, the workspace-defaults
  inheritance (PR #43's test, kept).

**bin/ryd-intake** wraps the engine's commands in the ryd-next
guard + log pattern — `primary` / `ident` / `complete` /
`readiness` — so intake never meets the dashboard origin gate
that refused the founder's roster POSTs. Its log
(`logs/intake.log`) records the act, the rc, and for ident runs
the field KIND — never a value (suite-graded: the fixture value
reaches the engine and provably never reaches the log).

One verification substitution, stated plain: the local
scratch-clone install check was abandoned mid-run when a tool
result against the fresh network clone failed an execution-risk
check and the clone was deleted untouched. Patch applicability
was instead proven against the fork tree — the queue's canonical
authoring tree, byte-identical to the post-170 engine by patch
170's standing record — and the box install itself (the
production path: pin + full queue on OMEN-02) landed 12/18 with
the engine byte-identical to the exercised fork copies. The
claim rests on those two receipts, not on the abandoned check.

## 2. The exercise (fictional record only)

Snapshot `backups/takedown.db.pre-11145-exercise` first. A
fictional primary ("Exercise Subject", CA) entered through
ryd-intake: readiness refused with locality + email named;
identifiers added; complete printed the full list ok; `pack`
ran past its gate. Counts 1 person / 3 identifiers /
intake_complete 1. Snapshot restored; counts proven back to
**0 / 0**. The founder's data was nowhere near this exercise.

## 3. The founder's record (Phase 2)

Entered through ryd-intake on the box, from his own sources.
The payload file lives only on the box
(`intake-payload-11145.json`, mode 600, state dir) beside the
store. Fields and sources — values stay on the box:

| Field | Entered | Source |
|---|---|---|
| legal name | yes (primary + `name` ident) | Polaris resume; ASI covers; USER.md |
| residency | US / CA | resumes ("Folsom / Sacramento, CA") |
| `email` ×1 | yes | Polaris resume; ASI covers (the public mailbox, somacosf@gmail.com) |
| `phone` ×1 | yes | Polaris resume; ASI covers; OpenLoop resume |
| `city` ×2 | yes | resume location line (both stated cities) |
| `keep_url` ×1 | yes (LinkedIn profile) | resume — §1 Q9 keep |
| `keep_host` ×1 | yes (his own site) | resume — §1 Q9 keep |
| street address | **gap** | no source states one |
| prior addresses | **gap** | no source states any |
| date of birth | **gap** | no source states one |
| name variants / aliases | **gap** | no source states any (no longer-form legal name on record) |
| second email / second phone | **gap** | none found in any source |

The hunt covered: three resume versions (Polaris HTML/PDF,
OpenLoop HTML/PDF, the "b" PDF), the ASI application covers,
the UCSF and Spring application goal trees, the profile site,
the compiled full account (SOM-DOC-10987), USER.md / MEMORY.md
and the memory index, the Gmail export samples, and a
phone-number sweep across every tree that carries it (the same
single number in every source). Public LinkedIn was tried by
ordinary page fetch and is walled to unauthenticated retrieval;
the resume's own LinkedIn reference is the source of record.
Readiness after entry: **6/6 criteria, intake complete.**

## 4. The pipeline, run to its designed boundary

Every step a receipt; field names only.

| Step | Result |
|---|---|
| `pack` | rc 0, no refusal; 27 query lines saved box-side (`logs/pack-11145.txt`) |
| `attest-residency` CA `--confirm` | attestation 1 recorded |
| `law-plan` | pack `us-ca@2026.10.29`; clocks 10 / 15 / 45 days (`logs/law-plan-11145.json`) |
| `serp-check` | engine answer: **off** — no SerpApi key is configured on the box; nothing was sent to any API |
| Search pass (host-native search, the playbook's §6 preference 1) | 12 queries: pack core (name+city ×2, name+phone) + site-scoped ×10. **Matches: ContactOut** (profile present; fields: phone, work email) **and Adapt.io** (contact page present; fields: work email, phone) — both confirmed his by work history against heavy same-name noise. No indexed listing at Whitepages, Spokeo, TruePeopleSearch, FastPeopleSearch, BeenVerified, Radaris, MyLife, ThatsThem, Nuwber; the phone-keyed query returned no broker hit. Evidence box-side (`evidence/search-pass-11145.md`). Not-indexed is not proof of no listing — several brokers block indexing; the verify pass re-checks origins directly. |
| `law-request` ×2 | **recorded**: privacy_request 1 (ContactOut) and 2 (Adapt.io), rights delete + opt_out, pack us-ca@2026.10.29, filing: self; rendered texts box-side (`evidence/law-request-*.txt`, mode 600). The engine's own warning rides both: *file CA DROP first; use this for businesses DROP does not reach.* |
| `next` | the engine's standing sentence: **"Nothing was sent. Drafts are awaiting the person's approval."** Queue 0 / 0 / 0 / 0; clocks start on receipt, none recorded yet. |

**What was NOT done, and why it is not a gap in this run:**
the CA DROP filing (one request per person at the CPPA portal,
verified through the California Identity Gateway or Login.gov
with 2FA — §8's own instruction is "hand them the computer")
and the sends of the two rendered requests (the engine has no
send path by design; `mark-sent` records a send the person
makes, and verify/OTP replies must land in his own inbox).
Both stand prepared: identifiers complete in the system, texts
rendered, clocks defined. No submission is claimed that did
not happen.

## 5. The founder's remaining acts (exact steps, on the box)

1. **File CA DROP** — open `https://privacy.ca.gov/drop/`,
   verify (Identity Gateway or Login.gov), one request for
   yourself, identifiers as entered. Afterwards, tell Witness
   the 8-digit DROP ID (or log it in the dashboard) so the
   45-day / 90-day clocks get recorded.
2. **Send the two rendered requests** (optional until DROP
   status returns — DROP reaches registered brokers; these
   cover the B2B pair directly): the texts are in the state
   dir's `evidence/` folder; ContactOut's channel is its
   `/optout` page or the `support@` fallback, Adapt.io's is
   its privacy/opt-out page. After sending, record each with
   `ryd.py mark-sent` (or say the word and it is recorded).
3. **Review what was entered** any time: `ryd-intake
   readiness` in a terminal, the dashboard at
   `http://127.0.0.1:8765/roster`, or the panel's Roster seat —
   and fill the named gaps (street address, prior addresses,
   DOB) the same way, one `ryd-intake ident` per fact.

## Seams

- The box's `~/.local/bin` verb links predate this build; a
  `ryd-intake` symlink was added in the same pattern so the
  terminal steps above work as written.
- Listing rows for the two matches were not inserted: the
  engine's CLI has no listing-insert command (listings are
  born in the dashboard or from reply classification). The
  findings stand in the box-side evidence file; the filing
  trail is the two recorded requests.
- Fork tree: the 180 changes ride the fork's working tree
  beside 170's, uncommitted — the fork's standing authoring
  state; the shipped carriers are the patch file + PATCHES.md
  in this repo (pushed: `a8f83a4`).
