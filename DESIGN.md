# MitoGEx Design System (`Route Map`)

MitoGEx uses a single, unified visual metaphor across both pipeline orchestration and mitochondrial genome exploration: **the metro route map**. Pipeline stages and rCRS genomic positions are drawn with the exact same line-and-stop visual grammar so run progress and clinical variant locations read at a glance without dashboard card clutter.

---

## 1. Visual Thesis & Principles

- **Thesis**: An mtDNA analysis is one line with stops. Pipeline stages (vertical/horizontal route map) and variants along the 16,569 bp mitochondrial genome share the same visual language.
- **Flat surface discipline**: Full-strength brand-blue rail (`#355BF1`), pure white work area (`#FFFFFF`), deep navy ink (`#14245C`), flat fills, crisp hairline dividers (`#DDE4F5`), zero gradients, and zero heavy drop shadows.
- **Honest states**: Never claim a setting is applied unless sent to the backend API. Missing or unavailable reports (e.g., BAM input skipping read QC, `<2` samples for Multi-Sample Qualimap, `<3` samples for IQ-TREE phylogeny) always display an explicit explanation rather than a dead link or blank screen.
- **Self-hosted typography**: `Fira Sans` (weights 400, 500, 700) loaded locally from `/fonts/FiraSans-*.ttf` so reports and interfaces render identically offline and online.

---

## 2. Color Tokens (`frontend/src/styles/tokens.css`)

### Structural Palette

| Token | Hex | Role |
|---|---|---|
| `--brand-blue` | `#355BF1` | Left navigation rail, active tab underline, heteroplasmy bars, ND gene line |
| `--brand-blue-hover` | `#284BD9` | Hover state on brand-blue interactive controls |
| `--navy` | `#14245C` | Primary ink, primary CTA on blue rail (`New analysis`), active toggle pills, genome stop rings |
| `--ink-muted` | `#3A4668` | Secondary labels, gene segment labels, metadata text |
| `--ink-subtle` | `#5A668A` | Input placeholders, secondary captions (5.76:1 contrast on `#FFFFFF`) |
| `--surface` | `#FFFFFF` | Main analysis workspace background |
| `--surface-tint` | `#EDF1FD` | Table headers, guest demo banner, dialog headers, subtle callouts |
| `--border-hairline` | `#DDE4F5` | Table row separators, panel frames, tab dividers |
| `--border-input` | `#B9C3E0` | Inputs, selects, secondary buttons, filter pills |

### Mitochondrial Genome Gene-Group Line Colors (16,569 bp rCRS)

| Token | Hex | Genomic Regions |
|---|---|---|
| `--gene-dloop` / `--gene-trna` | `#8A94AD` | D-loop (`1–576`, `16024–16569`), tRNA loci |
| `--gene-rrna` | `#7A5AE0` | `MT-RNR1`, `MT-RNR2` (`577–3229`) |
| `--gene-nd` | `#355BF1` | `MT-ND1`, `MT-ND2`, `MT-ND3–4`, `MT-ND5`, `MT-ND6` |
| `--gene-co` | `#0B8A6A` | `MT-CO1`, `MT-CO2`, `MT-CO3` |
| `--gene-atp` | `#E38B00` | `MT-ATP6`, `MT-ATP8` (`8366–9207`) |
| `--gene-cyb` | `#D6336C` | `MT-CYB` (`14747–15887`) |

---

## 3. Typography & Numeric Precision

- **Primary Font**: `Fira Sans` (`400`, `500`, `700`), self-hosted in `frontend/public/fonts/`.
- **Monospace Font**: System monospace stack (`ui-monospace, SFMono-Regular, Cascadia Code, Menlo, Consolas, monospace`) used exclusively for live pipeline logs, CLI flags, and share URLs.
- **Tabular Numerals**: `font-variant-numeric: tabular-nums` is enforced on all genomic positions, heteroplasmy fractions (`0.000`–`1.000`), variant counts, storage quotas, quality percentages, and durations.

---

## 4. Accessibility Compliance (WCAG 2.2 AA)

1. **Contrast**: All foreground text exceeds 4.5:1 against its background (`#14245C` on `#FFFFFF` = 13.7:1; `#FFFFFF` on `#355BF1` = 4.9:1; `#5A668A` on `#FFFFFF` = 5.76:1).
2. **Non-color-only severity encoding (`SeverityBadge`)**: In-silico predictor severity and clinical status are NEVER conveyed by color alone. Every badge pairs a distinct geometric shape + explicit text label + accessible ARIA label:
   - `▲ Pathogenic` (`#9B1C1C` on `#FDF2F2`)
   - `◆ Likely pathogenic` (`#92400E` on `#FFFBEB`)
   - `● Uncertain` (`#3730A3` on `#EEF2FF`)
   - `✓ Benign` (`#065F46` on `#ECFDF5`)
   - `— N/A` (`#475569` on `#F1F5F9`)
3. **Keyboard & Focus Management**:
   - Visible `2px` focus rings (`:focus-visible`) on every button, link, table row, and SVG genome stop (`#355BF1` on light surfaces, `#FFFFFF` on the blue rail).
   - Native HTML `<dialog>` (`showModal()`) for Variant Detail, Share Online, and Auth modals, providing built-in Escape dismissal, inert background, and backdrop click-to-close.
   - Responsive rail collapses into an accessible slide-over drawer at `<= 960px` with Escape dismissal.

---

## 5. Core Component Catalog

| Component | Location | Responsibility |
|---|---|---|
| `AppShell` & `LeftRail` | `frontend/src/components/layout/` | 270px brand-blue rail, mobile slide-over drawer, project switcher, sample selector, storage quota bar, Guest Demo Cohort banner |
| `RouteMapStepper` | `frontend/src/components/layout/RouteMapStepper.tsx` | 9-stop SVG pipeline progress indicator (vertical rail variant & horizontal run-monitor variant) |
| `GenomeRouteMap` | `frontend/src/components/results/GenomeRouteMap.tsx` | Interactive 16,569 bp rCRS genome track with gene-colored segments, staggered disease-stop labels, hover readout, and click/keyboard selection |
| `VariantDetailDialog` | `frontend/src/components/results/VariantDetailDialog.tsx` | Accessible native `<dialog>` showing variant metadata, clinical/population databases, grouped MitImpact predictors, and live PubMed reference lookup |
| `HaplogroupsTab` | `frontend/src/components/results/HaplogroupsTab.tsx` | Interactive SVG doughnut chart (Clusters / Haplogroups toggle), Phylotree stacked population frequency bars, and searchable sample table |
| `PhylogeneticTreeTab` | `frontend/src/components/results/PhylogeneticTreeTab.tsx` | Zero-dependency Newick SVG renderer supporting Rectangular, Radial, and Circular layouts, bootstrap toggle, node search, pan/zoom, and PNG/SVG/Newick export |
| `ChunkedUploader` | `frontend/src/components/wizard/ChunkedUploader.tsx` | Resumable 2 MB chunked PUT uploader with Pause/Resume/Cancel, extension validation, and R1/R2 & BAM pair detection |
| `PipelineConfigForm` | `frontend/src/components/wizard/PipelineConfigForm.tsx` | Quick & Advanced pipeline parameter editor with automatic cascading dependencies and exact CLI flag tooltips |
| `RunMonitorPanel` | `frontend/src/components/monitor/RunMonitorPanel.tsx` | Live SSE log stream (with polling fallback), horizontal route map, per-step timing table, log search/download, and Cancel Run control |

---

## 6. Shipping Raster Asset Provenance

| Asset Path | Source / Provenance | Usage |
|---|---|---|
| `frontend/public/images/mitogex-logo.png` | Official MitoGEx project repository (`img/`), Prince of Songkla University | Favicon & left rail brand badge |
| `frontend/public/images/mitogex.png` | Official MitoGEx project repository (`src/main/resources/images/mitogex.png`) | Brand wordmark asset |
| `frontend/public/fonts/FiraSans-{Regular,Medium,Bold}.ttf` | Google Fonts / Mozilla Fira Sans (SIL Open Font License 1.1, license included at `frontend/public/fonts/OFL.txt`) | Self-hosted UI & report typography |
