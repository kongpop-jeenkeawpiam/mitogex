---
version: 1
slug: "src-main-java-com-mitogex-main-windows-java"
primary_target: "src/main/java/com/mitogex/Main_windows.java"
related_targets: []
---

---
version: 1
slug: "src-main-java-com-mitogex-main-windows-java"
primary_target: "src/main/java/com/mitogex/Main_windows.java"
related_targets: ["scripts/Web/web_sample.sh","scripts/Web/web_index.sh"]
---

# MitoGEx desktop shell and reports

Scope: the Swing main window, the new-analysis window, the run view, sharing, and the generated pages index, sample, variants, haplogroup and tree. Mode: Operate. Audience: clinicians/researchers without command-line habits, and bioinformaticians, on the same screens. Constraints: script arguments and Results/ paths unchanged; pages must work offline and as single files; brand blue #355BF1 and wordmark kept; English UI. The user chose the "Route map" sketch (.impeccable/mocks/decision/route-map.html) and asked that Advanced values really reach the tools.

## Direction contract

- THESIS: An mtDNA analysis is one line with stops. Steps of a run and variants on the genome are drawn the same way, so progress and position read at a glance. Refuses the grey-sidebar card dashboard.
- OWN-WORLD: Full-strength brand-blue rail, white work area, deep navy ink, Fira Sans throughout. Line colours carry gene groups (blue ND, green CO, orange ATP, magenta CYB, violet rRNA, slate D-loop and tRNA). Stops are white discs with a navy ring; flat colour, no shadows or gradients.
- STORY: Pick a folder, see what will run, watch the line fill, then open a sample and see which variants carry a disease record and where they sit.
- FIRST VIEWPORT: 270 px blue rail with New analysis, the sample list and the running line; right of it the sample name, report tabs, the genome line with labelled stops, one filter row, the variant table.
- FORM: metro route map, candidate 5 of 7. seed:16d67bab4db4dc30
- FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
