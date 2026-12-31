---
name: MitoGEx
description: Mitochondrial DNA analysis drawn as a route map, one line with stops.
colors:
  blue: "#355bf1"
  blue-deep: "#2443c4"
  ink: "#14245c"
  ink-2: "#465383"
  paper: "#ffffff"
  wash: "#edf1fd"
  rule: "#dde4f5"
  edge: "#7888b8"
  rail-muted: "#f0f3ff"
  nd: "#355bf1"
  co: "#0b8a6a"
  atp: "#c97a00"
  cyb: "#d6336c"
  rna: "#7a5ae0"
  plain: "#7583a8"
  harm: "#b3202c"
  mid: "#a65300"
  unsure: "#7a6400"
  benign: "#0b7358"
typography:
  headline:
    fontFamily: "Fira Sans Web, Fira Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Fira Sans Web, Fira Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.25
  subtitle:
    fontFamily: "Fira Sans Web, Fira Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "Fira Sans Web, Fira Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Fira Sans Web, Fira Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  check: "4px"
  r: "6px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "12px"
  s4: "16px"
  s5: "24px"
  s6: "32px"
components:
  button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r}"
    padding: "0 14px"
    height: "38px"
  button-hover:
    backgroundColor: "{colors.wash}"
  button-pressed:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    padding: "7px 16px"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r}"
    padding: "0 12px"
    height: "38px"
  rail:
    backgroundColor: "{colors.blue}"
    textColor: "{colors.paper}"
    padding: "22px 20px"
    width: "270px"
  rail-item:
    textColor: "{colors.paper}"
    rounded: "{rounded.r}"
    padding: "9px 12px"
  rail-item-hover:
    backgroundColor: "{colors.blue-deep}"
  rail-item-current:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
  table-head:
    backgroundColor: "{colors.wash}"
    textColor: "{colors.ink}"
    padding: "10px 12px"
  row-detail:
    backgroundColor: "{colors.wash}"
    padding: "0 12px 24px"
  tooltip:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.r}"
    padding: "8px 12px"
---

# Design System: MitoGEx

## Overview

**Creative North Star: "The Route Map"**

An analysis is one line with stops. The steps of a run, the variants on the genome and the samples on a tree are all drawn as thick flat lines with round stops, so progress and position read the same way everywhere. A full-strength blue rail sits beside a white work area. Text is navy, set in Fira Sans.

The system has two implementations that must look like one product: static HTML reports (`scripts/Web/assets/report.css`) and the Swing desktop app (`src/main/java/com/mitogex/Theme.java`), which shows the reports in a WebView. Inside the app the page gets the class `in-app` and hides its own rail, because the app draws one.

Each report page is a single file. `report_lib.sh` inlines the styles, scripts, icons and font, so a page opens offline and can be sent on its own. Links to other reports are relative.

**Key Characteristics:**
- Blue rail, white work area, navy ink
- Lines with round stops as the only illustration
- Dense tables under one filter row
- Flat surfaces separated by hairlines and one pale wash
- Every state has a word or a shape as well as a colour

## Colors

One brand blue at full strength, navy for text and action, and two reserved sets that carry data.

### Primary
- **Route Blue** (`blue`, #355bf1): the rail, the run line, the tree, sort and tab underlines, checked boxes, quantity bars.
- **Deep Route Blue** (`blue-deep`, #2443c4): links, and hover on the rail.

### Secondary: gene lines
- **Complex I Blue** (`nd`, #355bf1): ND genes. The same value as Route Blue.
- **Complex IV Green** (`co`, #0b8a6a): CO genes.
- **Complex V Orange** (`atp`, #c97a00): ATP genes.
- **Complex III Magenta** (`cyb`, #d6336c): CYB.
- **Ribosomal Violet** (`rna`, #7a5ae0): RNR1 and RNR2.
- **Slate** (`plain`, #7583a8): D-loop, tRNA and the thin base line.

### Tertiary: predictor calls
- **Harm Red** (`harm`, #b3202c): damaging calls. Also failed steps and errors in the app.
- **Middle Amber** (`mid`, #a65300): probably or possibly damaging, medium impact.
- **Unsure Olive** (`unsure`, #7a6400): uncertain, ambiguous, low impact.
- **Benign Green** (`benign`, #0b7358): benign, neutral, tolerated.

### Neutral
- **Navy Ink** (`ink`, #14245c): text, stop rings, primary actions, pressed toggles, tooltips.
- **Quiet Ink** (`ink-2`, #465383): secondary text, placeholders, missing values.
- **Paper** (`paper`, #ffffff): work area and controls.
- **Wash** (`wash`, #edf1fd): table heads, open rows, hover.
- **Rule** (`rule`, #dde4f5): row hairlines and pane borders.
- **Edge** (`edge`, #7888b8): borders of anything the user can operate.
- **Rail Mist** (`rail-muted`, #f0f3ff): headings and quiet text on the rail.

### Named Rules
**The Gene Line Rule.** On the genome line, colour always means a gene group. Green, orange, magenta and violet never decorate anything else. Blue is the one shared value: on the genome it means ND, and on a run or a tree it is the plain line colour.

**The Word And Mark Rule.** A predictor call shows the tool's own word plus a mark: filled for harm, half for middle, dotted for unsure, empty for benign. An unrecognised word appears in navy with no mark. Colour never carries severity alone, and MitoGEx never replaces the word with its own verdict.

**The Two Places Rule.** Token values live in `report.css` and in `Theme.java`. Change both in the same commit. `Theme.java` repeats hex values as FlatLaf strings below its constants, and `tree.js` repeats ink, quiet ink and blue so an exported SVG stands alone.

The ten population colours on the haplogroup page (`POPULATIONS` in `report.js`) are a separate data palette. Use them only there, always with the legend.

## Typography

**Body Font:** Fira Sans at 400, 500 and 700 (with Liberation Sans, Arial, sans-serif)
**Log Font:** the platform monospace at 13px, for command output in the app only

One family does every job. Weight and size make the hierarchy.

### Hierarchy
- **Headline** (700, 1.875rem, 1.15): sample or page name, one per screen. 30px in the app.
- **Title** (700, 1.25rem, 1.25): sections in a report. Form sections in the app use 17px, dialogs 20px.
- **Subtitle** (700, 1rem, 1.3): groups inside an open row.
- **Body** (400, 0.9375rem, 1.45): tables and text. Controls and column heads use weight 500. The app's default is 14px.
- **Label** (400, 0.8125rem): fact names and notes under a stop.

Numbers in tables and counts use tabular figures. Text blocks stop between 60 and 80 characters.

### Named Rules
**The Two Font Files Rule.** Reports embed a WOFF2 Latin subset as "Fira Sans Web" (`fonts.css`). The app registers the TTF files in `src/main/resources/fonts/` as "Fira Sans", because its WebView cannot read WOFF2. Keep both names in the stack, in that order, and add any new weight to both sets.

## Layout

- The shell is a fixed 270px rail and a fluid work area. Work padding is 24px top, 32px sides, 40px bottom.
- A report screen reads top to bottom: page name, line, one filter row, table.
- The spacing scale is 4, 8, 12, 16, 24, 32px. Sections in a report are 40px apart.
- Table heads stick to the top. Below an 880px work area the table scrolls inside its own container, and an opened row's detail stays at the visible width.
- Below 900px the rail becomes a top bar with a menu, and the genome line scrolls sideways at a minimum of 760px (600px in the app).
- Below 640px each table row becomes a labelled block.
- Print hides the rail, the filter row and expand buttons, and keeps colours.
- The app window has a minimum of 1000 by 640. Its dimensions go through `UIScale`.

## Elevation & Depth

Flat. Depth comes from the blue rail, the pale wash and 1px hairlines.

### Shadow Vocabulary
- **Menu** (`box-shadow: 0 10px 24px -8px rgb(20 36 92 / .3)`): the open Columns or Export menu, which covers the table. Nothing else has a shadow.

## Shapes

- Controls, rail items, panes and tooltips have gently rounded corners (6px). Checkboxes and menu rows use 4px. Swing and FlatLaf `arc` values are diameters, so a 6px corner needs arc 12.
- Controls have a 1.5px `edge` border. Static containers have a 1px `rule` border.
- Circles belong to stops, call marks and the expand button.
- Icons are 24-unit line drawings, stroke 2, round caps, defined once as symbols in `report_lib.sh`.

## Components

### Stops and run line
The signature component. `RouteView` draws it at two sizes: on white (7px line) and on the rail (4px line, white on blue).

| State | Stop | Line leading to it | Text |
|---|---|---|---|
| Done | Filled, with a tick | Full colour | Done |
| Running | Ring with a centre dot, 1.25 times larger | Full colour | Bold name, Running |
| Waiting | Hollow, pale ring | Pale | Quiet name, Waiting |
| Not run | Pale ring, about half size | Pale | Quiet name, Not run |
| Failed | Filled with a cross, 1.25 times larger | Full colour | Bold name, Failed |

Failed is red with a white cross on white, and white with a red cross on the rail. The pale line is #c3cff5 on white and #8ca3f8 on the rail. In the new-analysis form nothing has run yet, so included steps are white discs with a navy ring and excluded steps are smaller and pale.

### Genome line
A 12px line over the 16,569 bases of chrM, with gene names below. Every variant is a white stop with a navy ring. A MITOMAP disease record makes the stop larger (radius 8 against 5) and labels its position. A stop fills with navy on hover or while its row is open, and fades to 18% when filtered out. Here a filled stop means selected, not done. The sample list uses a small version. The table below always lists the same variants.

### Tree
Blue 3px branches ending in white stops with navy rings. A match fills with navy and others fade to 30%.

### Buttons
- **Default:** white, navy text at weight 500, `edge` border. Hover takes the wash and a navy border.
- **Toggle:** a pressed filter or chosen segment is solid navy with white text.
- **Primary:** solid navy, app only (New analysis, Start analysis, View results). Hover #22357c, pressed #0d1840.
- **Focus:** a 3px navy outline with a 2px gap in reports, white on the rail. The app uses FlatLaf's 2px ring in #8fa6fa with a blue border.
- **Disabled:** wash background and a pale border.

### Inputs
White with an `edge` border. A focused search field takes a 3px blue outline. In the app, a problem appears below the field in red at weight 500, as a sentence.

### Navigation
- **Rail:** white text on blue. The current item is a white pill with bold navy text. A report that was missing when the page was written says so under its name.
- **Report tabs (app):** 16px at weight 500 with a 4px blue underline. A missing report keeps its tab in quiet ink.

### Tables
Wash head, hairline rows, no zebra stripes. The sorted column has an arrow and a 3px blue underline. A variant with a disease record is bold across its row. Missing values are a quiet dash and sort last. A row opens in place on the wash, one at a time.

### Predictor calls
The predictor name on the left, its mark and word on the right, one hairline per call. Predictors without a score are named in one sentence below the group.

## Do's and Don'ts

### Do:
- **Do** draw progress and position as a line with stops.
- **Do** pair every status colour with a word and a shape.
- **Do** change `report.css` and `Theme.java` together, then look at both.
- **Do** inline every asset in a report page and open it offline before shipping.
- **Do** check pages in the app's WebView as well as a browser.
- **Do** say in words when a result is missing or a step was not run.

### Don't:
- **Don't** use a gene-group colour for a button, heading, tag or chart that is not about genes.
- **Don't** show severity by colour alone or reword a predictor's call.
- **Don't** link a stylesheet, script, font or image from a network. The only request a page makes is for PubMed titles on the shared online version, and the link still works when that fails.
- **Don't** add shadows, gradients or cards to separate content. Use a hairline or the wash.
- **Don't** restyle the embedded FastQC, fastp, MultiQC and Qualimap pages.
