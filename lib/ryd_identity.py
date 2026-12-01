# Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
"""ryd_identity: the shared imbuuid adapter for Remove Your Data.

Design record: docs/IMBUEMENT.md. This module is the one place the
plugin's bins mint, decode, and chain RYD identities. It wraps the
estate substrate (~/workspace/substrate/substrate.py, imported, never
edited) the way registry/mint_registry.py does for the broker lane.

Two zones, enforced here, not by convention:

- PUBLIC zone: brokers (lane ryd-broker, type 0x520, minted by
  registry/mint_registry.py into registry/records.jsonl) and
  submissions (lane ryd-submission). Broker intel only. The public
  registry schema cannot express a person, and nothing in this module
  lets a local-zone record cross into a submission payload:
  build_submission_payload refuses local-zone classes, local-zone
  keys, and local-zone identities found in values.
- LOCAL zone: cases, requests, clocks, evidence (lanes ryd-case,
  ryd-request, ryd-clock, ryd-evidence). Identities are minted on the
  user's machine, chained into the identity store beside the
  workspace (STATE/identity/records.jsonl), and never leave it. A
  case identity identifies a case file, not a person; the mapping
  from a case identity to a person exists only inside the local
  workspace database, which this module opens read-only and never
  copies person fields out of.

All lanes are PROVISIONAL and defined locally, in the ryd-broker
precedent style. They graduate into the substrate's lanes.json when
the founder's K1 rulings land. Type picks the schema (codec
convention). 0x521 is deliberately skipped: it is the billing-trace
lane's provisional pick (SOM-DOC-10983) in the Tessera panel, and
this family does not renumber another lane's pick silently.
"""

import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace" / "substrate"))
import substrate as S  # noqa: E402

PROVISIONAL = True

# ---------------------------------------------------------------------------
# Lane table (all PROVISIONAL, local definitions; tail sha256-low42,
# namespace the canonical fnv1a12 fold of the lane label).
# ---------------------------------------------------------------------------
LANES = {
    "broker": {
        "id": "ryd-broker", "type": "0x520",
        "type_name": "RYD broker (registry entity)",
        "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:broker"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "public",
    },
    "case": {
        "id": "ryd-case", "type": "0x522",
        "type_name": "RYD case (local)",
        "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:case"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "local",
    },
    "request": {
        "id": "ryd-request", "type": "0x523",
        "type_name": "RYD privacy request (local)",
        "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:request"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "local",
    },
    "clock": {
        "id": "ryd-clock", "type": "0x524",
        "type_name": "RYD clock (local)",
        "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:clock"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "local",
    },
    "evidence": {
        "id": "ryd-evidence", "type": "0x525",
        "type_name": "RYD evidence item (local)",
        "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:evidence"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "local",
    },
    "submission": {
        "id": "ryd-submission", "type": "0x526",
        "type_name": "RYD registry submission (public proposal)",
        "ns": {"fold": "canonical", "kind": "fnv1a12",
               "label": "ryd:submission"},
        "tail": "sha256-low42", "status": "PROVISIONAL", "zone": "public",
    },
}

LOCAL_CLASSES = ("case", "request", "clock", "evidence")
PUBLIC_CLASSES = ("broker", "submission")
# Outcome records close a request; they are not a minted class, they
# are chained records that carry the request's identity.
RECORD_KINDS = ("key", "commit", "outcome")

# Keys that mark a record as local-zone. A submission payload carrying
# any of these, at any depth, is refused.
LOCAL_ONLY_KEYS = {
    "case_uuid", "request_uuid", "clock_uuid", "evidence_uuid",
    "upstream", "upstream_id", "upstream_table", "person_id",
    "rendered_sha256", "rendered_text", "evidence_sha256",
    "listing_id", "listing_url",
}
# The only payload keys a broker-intel submission may carry.
SUBMISSION_PAYLOAD_KEYS = {"name", "optout_url", "status_claim", "source"}


class PrivacyRefusal(Exception):
    """Raised when a local-zone record is asked to cross the line."""


# ---------------------------------------------------------------------------
# Paths. Same state convention as bin/ryd-probe: the identity store
# lives beside the workspace, never inside the upstream clone.
# ---------------------------------------------------------------------------
def state_dir() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME",
                               Path.home() / ".local" / "state"))
    return base / "omarchy" / "remove-your-data"


def workspace_dir() -> Path:
    return state_dir() / "workspace"


def workspace_db() -> Path:
    return workspace_dir() / "takedown.db"


def identity_dir() -> Path:
    return state_dir() / "identity"


def identity_records() -> Path:
    return identity_dir() / "records.jsonl"


def identity_index() -> Path:
    return identity_dir() / "index.json"


def plugin_registry_records() -> Path:
    return (Path(__file__).resolve().parent.parent
            / "registry" / "records.jsonl")


# ---------------------------------------------------------------------------
# Mint and decode.
# ---------------------------------------------------------------------------
def lane_for(cls: str) -> dict:
    if cls not in LANES:
        raise KeyError("no RYD lane for class %r" % cls)
    return LANES[cls]


def mint(cls: str, content: dict, ts: int | None = None) -> str:
    """Mint a PROVISIONAL identity for a record class. The UUID tail
    is the sha256 commitment to `content` (the lane's tail rule), so
    the identity commits to exactly the fields the caller froze."""
    lane = lane_for(cls)
    return S.mint(lane, ts_field=int(time.time()) if ts is None else ts,
                  fractal=S.fractal_pack(0, 0, 0), content=content)


def decode(uuid_str: str) -> dict:
    """K0 decode plus the RYD class the fields name, if any. Decode
    is local and total; it is not resolution."""
    fields = S.decode(uuid_str)
    cls = None
    for name, lane in LANES.items():
        if (fields["type"] == int(lane["type"], 16)
                and fields["ns"] == S.namespace_for(lane)):
            cls = name
            break
    fields["ryd_class"] = cls
    fields["zone"] = LANES[cls]["zone"] if cls else None
    return fields


def class_of(uuid_str: str) -> str | None:
    return decode(uuid_str)["ryd_class"]


# ---------------------------------------------------------------------------
# The local chain store: append-only, hash-chained, verified with the
# substrate's own verifier.
# ---------------------------------------------------------------------------
def read_records(path: Path | None = None) -> list[dict]:
    lines = S.read_lines(str(path or identity_records()))
    return [json.loads(ln) for ln in lines]


def append_record(record: dict, path: Path | None = None) -> dict:
    p = path or identity_records()
    p.parent.mkdir(parents=True, exist_ok=True)
    line = S.append(str(p), record)
    return json.loads(line)


def verify_store(path: Path | None = None):
    """Returns (counts, failures, head_hash)."""
    lines = S.read_lines(str(path or identity_records()))
    counts, failures = S.verify_chain_lines(lines)
    head = None
    if lines:
        head = json.loads(lines[-1]).get("hash")
    return counts, failures, head


def keyed_map(path: Path | None = None) -> dict:
    """Derived index: upstream key ("case:12") to identity, rebuilt
    from the chain. The chain is the truth; any index file is a
    cache of this map."""
    out = {}
    for rec in read_records(path):
        up = rec.get("upstream") or {}
        if rec.get("kind") in ("key", "commit") and up.get("table"):
            out["%s:%s" % (rec["class"], up["id"])] = rec["uuid"]
    return out


# ---------------------------------------------------------------------------
# The public registry: broker slug to identity (latest record wins;
# status changes are superseding records, never edits).
# ---------------------------------------------------------------------------
def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "broker"


def broker_identities(records_path: Path | None = None) -> dict:
    out = {}
    for ln in S.read_lines(str(records_path or plugin_registry_records())):
        rec = json.loads(ln)
        if rec.get("kind") == "broker" and rec.get("slug"):
            out[rec["slug"]] = rec["uuid"]
    return out


# ---------------------------------------------------------------------------
# The identity index build: key every upstream workspace row class.
# Read-only against the workspace DB; person fields are never read
# out (only ids, broker ids, and the hashes upstream already froze).
# Idempotent: a keyed row keeps its identity, forever.
# ---------------------------------------------------------------------------
def _table_exists(con, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,)).fetchone() is not None


def build_index(db_path: Path | None = None,
                store_path: Path | None = None,
                registry_path: Path | None = None) -> dict:
    """Key upstream rows into the local chain. Returns a summary:
    {"minted": {class: n}, "already": {class: n}, "brokers_linked": n,
     "brokers_unlinked": n}. Safe to re-run at any time."""
    db_path = db_path or workspace_db()
    store_path = store_path or identity_records()
    brokers = broker_identities(registry_path)
    keyed = keyed_map(store_path)
    summary = {"minted": {}, "already": {}, "brokers_linked": 0,
               "brokers_unlinked": 0}

    def note(cls, fresh):
        bucket = "minted" if fresh else "already"
        summary[bucket][cls] = summary[bucket].get(cls, 0) + 1

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        broker_uuid_by_id = {}
        if _table_exists(con, "broker"):
            for row in con.execute("SELECT id, name FROM broker"):
                uuid = brokers.get(slugify(row["name"]))
                broker_uuid_by_id[int(row["id"])] = uuid
                if uuid:
                    summary["brokers_linked"] += 1
                else:
                    summary["brokers_unlinked"] += 1

        case_uuid = {}
        if _table_exists(con, "broker_case"):
            for row in con.execute(
                    "SELECT id, broker_id FROM broker_case ORDER BY id"):
                key = "case:%d" % row["id"]
                if key in keyed:
                    case_uuid[row["id"]] = keyed[key]
                    note("case", False)
                    continue
                content = {"class": "case", "upstream_table": "broker_case",
                           "upstream_id": int(row["id"]),
                           "broker_uuid": broker_uuid_by_id.get(
                               int(row["broker_id"]))}
                uuid = mint("case", content)
                append_record(
                    {"kind": "key", "class": "case", "uuid": uuid,
                     "lane": "ryd-case",
                     "upstream": {"table": "broker_case",
                                  "id": int(row["id"])},
                     "broker_uuid": content["broker_uuid"],
                     "provisional": PROVISIONAL},
                    store_path)
                keyed[key] = uuid
                case_uuid[row["id"]] = uuid
                note("case", True)

        if _table_exists(con, "privacy_request"):
            for row in con.execute(
                    "SELECT id, broker_id, rendered_sha256 "
                    "FROM privacy_request ORDER BY id"):
                key = "request:%d" % row["id"]
                if key in keyed:
                    note("request", False)
                    continue
                # The commit record: the identity's tail commits to
                # the rendered text hash upstream froze at filing.
                content = {"class": "request",
                           "upstream_table": "privacy_request",
                           "upstream_id": int(row["id"]),
                           "rendered_sha256": row["rendered_sha256"]}
                uuid = mint("request", content)
                append_record(
                    {"kind": "commit", "class": "request", "uuid": uuid,
                     "lane": "ryd-request",
                     "upstream": {"table": "privacy_request",
                                  "id": int(row["id"])},
                     "rendered_sha256": row["rendered_sha256"],
                     "broker_uuid": broker_uuid_by_id.get(
                         int(row["broker_id"])),
                     "provisional": PROVISIONAL},
                    store_path)
                keyed[key] = uuid
                note("request", True)

        if _table_exists(con, "clock"):
            for row in con.execute(
                    "SELECT id, broker_id FROM clock ORDER BY id"):
                key = "clock:%d" % row["id"]
                if key in keyed:
                    note("clock", False)
                    continue
                content = {"class": "clock", "upstream_table": "clock",
                           "upstream_id": int(row["id"]),
                           "broker_uuid": broker_uuid_by_id.get(
                               int(row["broker_id"]))}
                uuid = mint("clock", content)
                append_record(
                    {"kind": "key", "class": "clock", "uuid": uuid,
                     "lane": "ryd-clock",
                     "upstream": {"table": "clock", "id": int(row["id"])},
                     "broker_uuid": content["broker_uuid"],
                     "provisional": PROVISIONAL},
                    store_path)
                keyed[key] = uuid
                note("clock", True)

        if _table_exists(con, "broker_reply"):
            for row in con.execute(
                    "SELECT id, case_id, evidence_sha256 "
                    "FROM broker_reply ORDER BY id"):
                key = "evidence:%d" % row["id"]
                if key in keyed:
                    note("evidence", False)
                    continue
                content = {"class": "evidence",
                           "upstream_table": "broker_reply",
                           "upstream_id": int(row["id"]),
                           "evidence_sha256": row["evidence_sha256"]}
                uuid = mint("evidence", content)
                append_record(
                    {"kind": "key", "class": "evidence", "uuid": uuid,
                     "lane": "ryd-evidence",
                     "upstream": {"table": "broker_reply",
                                  "id": int(row["id"])},
                     "evidence_sha256": row["evidence_sha256"],
                     "case_uuid": case_uuid.get(int(row["case_id"])),
                     "provisional": PROVISIONAL},
                    store_path)
                keyed[key] = uuid
                note("evidence", True)
    finally:
        con.close()

    idx_path = (store_path or identity_records()).parent / "index.json"
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps(
        {"keys": keyed, "provisional": PROVISIONAL}, indent=2) + "\n")
    return summary


def append_outcome(request_uuid: str, outcome: dict,
                   store_path: Path | None = None) -> dict:
    """Close a request with a chained outcome record: a broker reply
    or a recheck result. The outcome record carries the request's
    identity; it mints nothing and edits nothing."""
    if class_of(request_uuid) != "request":
        raise ValueError("%s is not a ryd-request identity" % request_uuid)
    kind = outcome.get("outcome")
    if kind not in ("reply", "recheck"):
        raise ValueError("outcome must be 'reply' or 'recheck'")
    rec = {"kind": "outcome", "class": "request", "request_uuid": request_uuid,
           "outcome": kind, "provisional": PROVISIONAL}
    if kind == "reply":
        rec["reply_class"] = outcome.get("reply_class")
    else:
        rec["recheck_outcome"] = outcome.get("recheck_outcome")
    return append_record(rec, store_path)


def counts(store_path: Path | None = None,
           registry_path: Path | None = None) -> dict:
    """Counts only, for the probe contract. No identity of any person
    can appear here; local classes report as numbers, never ids."""
    out = {"brokers_minted": 0,
           "local": {"case": 0, "request": 0, "clock": 0, "evidence": 0,
                     "submission": 0, "outcome": 0},
           "chain_head": None, "chain_valid": None}
    reg = registry_path or plugin_registry_records()
    if reg.exists():
        out["brokers_minted"] = len(S.read_lines(str(reg)))
    p = store_path or identity_records()
    if p.exists():
        _, failures, head = verify_store(p)
        out["chain_head"] = head
        out["chain_valid"] = not failures
        for rec in read_records(p):
            if rec.get("kind") == "outcome":
                out["local"]["outcome"] += 1
            elif rec.get("class") in out["local"]:
                out["local"][rec["class"]] += 1
    return out


# ---------------------------------------------------------------------------
# The privacy line, as code: the only door from this module to the
# public zone.
# ---------------------------------------------------------------------------
def _scan_local(value, path="payload"):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in LOCAL_ONLY_KEYS:
                raise PrivacyRefusal(
                    "local-zone key %r at %s; submissions carry broker "
                    "intel only" % (k, path))
            _scan_local(v, "%s.%s" % (path, k))
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _scan_local(v, "%s[%d]" % (path, i))
    elif isinstance(value, str):
        try:
            cls = class_of(value)
        except Exception:
            cls = None
        if cls in LOCAL_CLASSES:
            raise PrivacyRefusal(
                "local-zone %s identity at %s; it never leaves the "
                "machine" % (cls, path))


def build_submission_payload(kind: str, slug: str | None,
                             payload: dict, evidence: dict | None) -> dict:
    """Build (and police) an inbox submission body. Broker intel
    only: kind must be a public class, payload keys are the broker
    whitelist, and no local-zone key or identity may appear anywhere
    in the body. Returns the body dict ryd-submit POSTs."""
    if kind not in PUBLIC_CLASSES:
        raise PrivacyRefusal(
            "kind %r is not a public class; the inbox takes broker "
            "intel only" % kind)
    extra = set(payload) - SUBMISSION_PAYLOAD_KEYS
    if extra:
        raise PrivacyRefusal(
            "payload keys %s are not broker intel" % sorted(extra))
    body = {"kind": kind, "slug": slug, "payload": payload,
            "evidence": evidence or None}
    _scan_local(body)
    return body


def mint_submission(kind: str, slug: str | None, payload: dict) -> str:
    """Mint the submission identity at commit. The tail commits to
    the payload hash, so the identity names exactly what was sent."""
    content = {"class": "submission", "kind": kind, "slug": slug,
               "payload_sha256": S.sha256_hex(S.canon(payload))}
    return mint("submission", content)


def record_submission(uuid: str, kind: str, slug: str | None,
                      payload: dict,
                      store_path: Path | None = None) -> dict:
    """Append the local commit record for a submission that was
    accepted by the inbox transport. The record is broker intel
    (public zone), but the chain it lands in is the local one: the
    user's own log of what they proposed, and when."""
    return append_record(
        {"kind": "commit", "class": "submission", "uuid": uuid,
         "lane": "ryd-submission", "slug": slug,
         "payload_sha256": S.sha256_hex(S.canon(payload)),
         "status": "pending", "provisional": PROVISIONAL},
        store_path)
