#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11147 | somacomarchy.removeyourdata registry | SoMaCoSF
"""Expand the broker registry to the full California registry universe.

SOM-DOC-11147. Appends provisional broker identities for every broker
in the California Data Broker Registry that the seed set (SOM-DOC-10975,
34 records from upstream STATUS.md) does not already carry, plus one
record minted from SOM-DOC-11145 case evidence (Adapt.io).

Download path: the pinned engine's own opt-in network caller,
scripts/registry_pull.py at the engine pin — its fetch_csv() pulls the
CSV from cppa.ca.gov; this script builds the row-level diff/mint on the
body that caller fetches (registry_pull.py itself reports hostnames
only, by design; the mint needs the rows). The fetched body is
preserved verbatim under registry/sources/ and pinned by sha256 in
every record it sources.

Discipline (identical to mint_registry.py): records are appended
through the substrate's hash-chained store and never edited; every new
record is PROVISIONAL, status "untested", with an opt-out URL only
where the source itself states one. Breadth is not verification: a
record here means "registered broker, opt-out path not yet mapped".
The registry schema cannot express a person; nothing about any case
enters these records. This script refuses to run twice: if any record
already names the CA registry as its source, the expansion has landed
and a re-run would double-mint.
"""

import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path.home() / "workspace" / "substrate"))
import substrate as S  # noqa: E402

HERE = Path(__file__).parent
RECORDS = HERE / "records.jsonl"
MANIFEST = HERE / "MANIFEST.json"
SOURCES = HERE / "sources"
CSV_PATH = SOURCES / "ca-data-broker-registry.csv"
MAP_PATH = SOURCES / "ca-registry-map.json"
ENGINE = Path.home() / "workspace" / "harvest" / "remove-your-data" / "repo"
ENGINE_PIN = "e5d69b239b13b1802d8812d37926b46a3cea90de"
CA_CSV_URL = "https://cppa.ca.gov/data_broker_registry/registry.csv"
FETCH_DATE = "2026-12-07"  # founder-local (PT); 2026-12-08 UTC

LANE = {
    "id": "ryd-broker",
    "type": "0x520",
    "type_name": "RYD broker (registry entity)",
    "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:broker"},
    "tail": "sha256-low42",
    "status": "PROVISIONAL",
}

NAME_COL = "Data broker name:"
DBA_COL = "Doing Business As (DBA), if applicable:"
SITE_COL = "Data broker primary website:"
RIGHTS_COL = ("Data broker's primary website that contains details on "
              "how consumers can exercise their CA Consumer Privacy rights:")


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "broker"


def norm_name(n: str) -> str:
    n = (n or "").lower()
    n = re.split(r"\s+and its\s+", n)[0]
    n = re.sub(r"\b(inc|llc|ltd|corp|corporation|company|co|group|"
               r"holdings|the)\b", "", n)
    n = re.sub(r"[^a-z0-9]+", " ", n)
    return " ".join(n.split())


def domain_of(u: str) -> str:
    if not u:
        return ""
    u = u.strip().split(";")[0].strip()
    if "://" not in u:
        u = "http://" + u
    try:
        d = urlparse(u).netloc.lower()
    except Exception:
        return ""
    return d[4:] if d.startswith("www.") else d


def first_url(value: str) -> str:
    # The rights column sometimes lists several URLs separated by
    # ';' — the CSV states them as a list; the record carries the
    # first, exactly as written.
    for seg in (value or "").split(";"):
        seg = seg.strip()
        if not seg:
            continue
        m = re.search(r"https?://\S+", seg)
        if m:
            return m.group(0).rstrip(")").rstrip(",")
        if re.fullmatch(r"[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/\S*)?", seg):
            return "https://" + seg
        return ""
    return ""


def engine_fetch(url: str) -> str:
    """The tool's own download: the pinned engine's registry_pull
    fetch_csv, imported from the pin, unmodified."""
    spec = importlib.util.spec_from_file_location(
        "registry_pull", ENGINE / "scripts" / "registry_pull.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.fetch_csv(url)


def main() -> int:
    existing_lines = S.read_lines(str(RECORDS))
    existing = [json.loads(ln) for ln in existing_lines]
    if any("cppa.ca.gov" in (r.get("source") or "") for r in existing):
        print("expansion already landed (CA-sourced records present); "
              "refusing to double-mint.")
        return 1

    body = engine_fetch(CA_CSV_URL)
    csv_bytes = body.encode("utf-8")
    csv_hash = hashlib.sha256(csv_bytes).hexdigest()
    SOURCES.mkdir(exist_ok=True)
    CSV_PATH.write_bytes(csv_bytes)

    rows = list(csv.DictReader(io.StringIO(body.lstrip("﻿"))))
    ids = [r["Broker ID"] for r in rows]
    fetched_rows = len(rows)
    distinct_ids = len(set(ids))

    # Diff: a CSV row is already present when it is one of the seed
    # records by normalized legal name, by DBA, or by web domain
    # (the seed record's opt-out lives on the registrant's own site).
    matched = {}   # Broker ID -> (seed name, rule)
    minted_from = []
    for r in rows:
        cn = norm_name(r[NAME_COL])
        cd = norm_name(r[DBA_COL])
        cdom = domain_of(r[SITE_COL])
        hit = None
        for rec in existing:
            en = norm_name(rec["name"])
            edom = domain_of(rec.get("optout_url", ""))
            if cn and cn == en:
                hit = (rec["name"], "name")
            elif cd and cd == en:
                hit = (rec["name"], "dba")
            elif edom and cdom and edom == cdom:
                hit = (rec["name"], "domain")
            if hit:
                break
        if hit:
            matched[r["Broker ID"]] = hit
        else:
            minted_from.append(r)

    source_ca = (f"cppa.ca.gov data_broker_registry/registry.csv "
                 f"(fetched {FETCH_DATE} via engine registry_pull "
                 f"fetch @ {ENGINE_PIN[:7]})")
    ts = int(time.time())
    used_slugs = {r["slug"] for r in existing}
    id_map = []

    def fresh_slug(name):
        slug = base = slugify(name)
        n = 2
        while slug in used_slugs:
            slug = f"{base}-{n}"
            n += 1
        used_slugs.add(slug)
        return slug

    def append_record(content, source_pin):
        record = dict(content)
        record.update({
            "uuid": S.mint(LANE, ts_field=ts,
                           fractal=S.fractal_pack(0, 0, 0),
                           content=content),
            "lane": "ryd-broker",
            "provisional": True,
            "source_pin": source_pin,
        })
        S.append(str(RECORDS), record)
        return record

    minted = 0
    for r in minted_from:
        name = r[NAME_COL].strip()
        content = {
            "kind": "broker",
            "slug": fresh_slug(name),
            "name": name,
            "status": "untested",
            "optout_url": first_url(r[RIGHTS_COL]),
            "source": source_ca,
        }
        append_record(content, csv_hash)
        id_map.append({"broker_id": r["Broker ID"], "name": name,
                       "slug": content["slug"],
                       "website": r[SITE_COL].strip()})
        minted += 1

    # Adapt.io: not in the CA file (checked: no Adapt.io registrant;
    # "StackAdapt Inc." is a different company). Minted from the
    # SOM-DOC-11145 case evidence, the second sanctioned source. The
    # case's channel is described there as the broker's privacy /
    # opt-out page; no URL is stated in the evidence, and the listing
    # URL the search pass found identifies a person, which the
    # registry schema cannot express — so optout_url stays empty.
    adapt = {
        "kind": "broker",
        "slug": fresh_slug("Adapt.io"),
        "name": "Adapt.io",
        "status": "untested",
        "optout_url": "",
        "source": "SOM-DOC-11145 case evidence (OMEN-02 workspace)",
    }
    append_record(adapt, "SOM-DOC-11145")
    id_map.append({"broker_id": None, "name": "Adapt.io",
                   "slug": adapt["slug"], "website": "adapt.io",
                   "source": "SOM-DOC-11145 case evidence"})

    for bid, (seed_name, rule) in matched.items():
        row = next(r for r in rows if r["Broker ID"] == bid)
        id_map.append({"broker_id": bid, "name": row[NAME_COL].strip(),
                       "slug": next(r["slug"] for r in existing
                                    if r["name"] == seed_name),
                       "website": row[SITE_COL].strip(),
                       "already_present_as": seed_name, "rule": rule})
    MAP_PATH.write_text(json.dumps(
        {"source_csv": "ca-data-broker-registry.csv",
         "csv_sha256": csv_hash, "fetched": FETCH_DATE,
         "entries": id_map}, indent=2) + "\n")

    lines = S.read_lines(str(RECORDS))
    counts, failures = S.verify_chain_lines(lines)
    manifest = json.loads(MANIFEST.read_text())
    # The registry head is the last record's hash field (the
    # definition ryd-sync and the mirror's registry_head view use;
    # the sha256 of the last raw line is a different value — see the
    # 2026-11-30 head_correction in MANIFEST.json).
    manifest.update({
        "records": len(lines),
        "head_hash": json.loads(lines[-1])["hash"] if lines else None,
        "chain": counts,
        "chain_failures": failures,
    })
    manifest["expansion"] = {
        "stamp": "SOM-DOC-11147",
        "date": FETCH_DATE,
        "source": source_ca,
        "csv_sha256": csv_hash,
        "fetched_rows": fetched_rows,
        "distinct_broker_ids": distinct_ids,
        "already_present": len(matched),
        "minted_from_csv": minted,
        "minted_from_case_evidence": 1,
        "total_before": len(existing),
        "total_after": len(lines),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"fetched {fetched_rows} rows, {distinct_ids} distinct "
          f"Broker IDs, csv sha256 {csv_hash}")
    print(f"already present: {len(matched)}; minted from CSV: {minted}; "
          f"minted from case evidence: 1 (Adapt.io)")
    print(f"registry: {len(existing)} -> {len(lines)} records; "
          f"chain {counts}; failures {failures}; "
          f"head {manifest['head_hash'][:16]}…")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
