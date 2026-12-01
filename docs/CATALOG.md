<!-- SOM-DOC-10974-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-10974 | Remove Your Data plugin catalog | SoMaCoSF -->

# Ghost Catalog: the Remove Your Data plugin

Every file SoMaCoSF authors carries a Ghost Catalog entry: a
stable number, a version, and a place in this table. The catalog is
how the estate keeps its documents addressable — a reader who finds
any one file can find the whole set, and a number, once assigned,
is never reused. Files by other authors are cataloged by reference
and never edited: upstream's code keeps upstream's voice.

```mermaid
flowchart TD
  CAT["SOM-DOC-10974<br/>this catalog"] --> DES["SOM-DOC-10970 + 10973<br/>DESIGN.md"]
  CAT --> PAT["SOM-DOC-10971<br/>PATCHES.md"]
  CAT --> SKL["SOM-DOC-10972<br/>SKILL.md"]
  CAT --> CODE["panel, probe, service,<br/>bins, systemd units"]
  CAT --> FORK["fork GHOST-CATALOG.md<br/>plugin-baseline branch"]
```

## The entries

| Stamp | File | What it is |
|---|---|---|
| SOM-DOC-10970 | docs/DESIGN.md | The design record: layers, probe contract, reminder seam, v0.2.0 tranche |
| SOM-DOC-10973 | docs/DESIGN.md, Tessera section | The Tessera tie-in: ryd-ask, counts and drive modes |
| SOM-DOC-10971 | docs/PATCHES.md | The disclosed patch queue against the pinned upstream engine |
| SOM-DOC-10972 | SKILL.md | The agent skill: how an agent drives this plugin |
| SOM-DOC-10997 | docs/IMBUEMENT.md | First-class imbuement: the two-zone identity model, the ryd lane and type table, the commit and outcome pattern |
| SOM-DOC-10997 | lib/ryd_identity.py, bin/ryd-imbue, tests/test_identity.py | The identity layer: the shared adapter, the index bin, and its test suite (cataloged here, entries by filename) |
| SOM-DOC-10974 | docs/CATALOG.md | This catalog |
| SOM-DOC-10974 | Panel.qml, BarWidget.qml, Probe.qml, Service.qml | The panel surface (cataloged here, entries by filename) |
| SOM-DOC-10974 | bin/ryd-probe, bin/ryd-serve, bin/ryd-next, bin/ryd-remind, bin/ryd-ask, bin/ryd-install, bin/ryd-update, bin/ryd-dashboard-open | The bins (cataloged here, entries by filename) |
| SOM-DOC-10974 | systemd/remove-your-data-remind.service, .timer | The reminder units (cataloged here) |
| SOM-DOC-10974 | GHOST-CATALOG.md in SoMaCoSF/remove-your-data, branch plugin-baseline | The fork's catalog: the baseline branch and its patch commits, by reference |

## The rule

New SoMaCoSF files in this project get a header line naming this
catalog and an entry in the table above, in the same commit that
creates them. Upstream files (Nick Newsom's engine, Fred Nix's
patches) are listed by reference only; their contents are never
stamped, so the diff against upstream stays exactly what it claims
to be.
