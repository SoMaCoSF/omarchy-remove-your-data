#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-10975 | somacomarchy.removeyourdata registry | SoMaCoSF
"""Mint registry v0: one provisional imbuuid per broker family.

Source of truth for the seed set is upstream's STATUS.md (per-family
status + official opt-out), pinned at the plugin's engine pin. Each
record is appended to records.jsonl through the substrate's own
hash-chained store (prev + hash), and each broker's UUID tail is the
sha256 commitment to its canonical record, so the identity can be
re-derived and checked by anyone holding the source.

PROVISIONAL, like every estate lane today: the lane is defined here,
not in lanes.json, and graduates when the founder's K1 rulings land
(dialect pin, codetable revision, mint authority). A later status
change is a NEW record superseding the old one; records are never
edited. This script refuses to run over an existing registry.
"""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace" / "substrate"))
import substrate as S  # noqa: E402

HERE = Path(__file__).parent
RECORDS = HERE / "records.jsonl"
MANIFEST = HERE / "MANIFEST.json"
UPSTREAM = Path.home() / "workspace" / "harvest" / "remove-your-data" / "repo"
PIN = "e5d69b239b13b1802d8812d37926b46a3cea90de"

LANE = {
    "id": "ryd-broker",
    "type": "0x520",
    "type_name": "RYD broker (registry entity)",
    "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:broker"},
    "tail": "sha256-low42",
    "status": "PROVISIONAL",
}


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "broker"


def parse_status_md(path: Path):
    rows = []
    in_broker_table = False
    for line in path.read_text().splitlines():
        if line.startswith("| Broker / family |") or line.startswith("| Broker |"):
            in_broker_table = True
            continue
        if in_broker_table:
            if not line.startswith("|"):
                in_broker_table = False
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3 or cells[0].startswith("---"):
                continue
            name, status, optout = cells[0], cells[1], cells[2]
            url = ""
            m = re.search(r"https?://\S+", optout)
            if m:
                url = m.group(0).rstrip(")")
            rows.append({"name": name, "status": status, "optout_url": url})
    return rows


def main() -> int:
    if RECORDS.exists():
        print("registry already exists; v0 mint refused (append-only). "
              "Status changes are new records via the writer, not a re-mint.")
        return 1
    rows = parse_status_md(UPSTREAM / "STATUS.md")
    ts = int(time.time())
    seen = set()
    for row in rows:
        slug = slugify(row["name"])
        if slug in seen:
            slug = slug + "-2"
        seen.add(slug)
        content = {
            "kind": "broker",
            "slug": slug,
            "name": row["name"],
            "status": row["status"],
            "optout_url": row["optout_url"],
            "source": f"k7cfo/remove-your-data@{PIN[:7]} STATUS.md",
        }
        uuid = S.mint(LANE, ts_field=ts, fractal=S.fractal_pack(0, 0, 0),
                      content=content)
        record = dict(content)
        record.update({
            "uuid": uuid,
            "lane": "ryd-broker",
            "provisional": True,
            "source_pin": PIN,
        })
        S.append(str(RECORDS), record)
    lines = S.read_lines(str(RECORDS))
    counts, failures = S.verify_chain_lines(lines)
    manifest = {
        "registry": "ryd-broker",
        "records": len(lines),
        "head_hash": S.sha256_hex(lines[-1]) if lines else None,
        "chain": counts,
        "chain_failures": failures,
        "lane": LANE,
        "source_pin": PIN,
        "provisional": True,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"minted {len(lines)} broker identities; chain {counts}; "
          f"failures {failures}; head {manifest['head_hash'][:16]}…")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
