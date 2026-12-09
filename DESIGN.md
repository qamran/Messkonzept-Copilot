---
name: Messkonzept-Copilot
description: Control-room UI for LBS-keyed Messkonzept records, with a page citation on every answer.
colors:
  signal: "#FFB000"
  signal-hover: "#FFC640"
  on-signal: "#140F00"
  signal-ink-light: "#754600"
  ground-dark: "#0B0E11"
  surface-dark: "#11151A"
  raise-dark: "#181D24"
  selected-dark: "#1E262F"
  read-dark: "#161B21"
  line-dark: "#252C35"
  control-dark: "#66737F"
  ink-dark: "#E8EDF2"
  ink-2-dark: "#C3CCD5"
  muted-dark: "#96A3B0"
  success-dark: "#4CC38A"
  destructive-dark: "#FF7A6B"
  ground-light: "#E9EDF1"
  surface-light: "#FCFDFD"
  raise-light: "#F1F4F6"
  selected-light: "#DDE4EA"
  read-light: "#FAFAF8"
  line-light: "#CDD5DD"
  control-light: "#6B7783"
  ink-light: "#0D1217"
  ink-2-light: "#2C3640"
  muted-light: "#4A5662"
  success-light: "#17663A"
  destructive-light: "#B3261E"
typography:
  headline:
    fontFamily: "IBM Plex Sans Variable, IBM Plex Sans, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
  body:
    fontFamily: "IBM Plex Sans Variable, IBM Plex Sans, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
  label:
    fontFamily: "IBM Plex Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    letterSpacing: "0.05em"
  code:
    fontFamily: "IBM Plex Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
rounded:
  sm: "2px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.signal}"
    textColor: "{colors.on-signal}"
    rounded: "{rounded.sm}"
    height: "32px"
    padding: "0 10px"
  button-primary-hover:
    backgroundColor: "{colors.signal-hover}"
  button-outline:
    backgroundColor: "transparent"
    textColor: "{colors.ink-dark}"
    rounded: "{rounded.sm}"
    height: "32px"
  panel-header:
    backgroundColor: "{colors.raise-dark}"
    textColor: "{colors.ink-2-dark}"
    typography: "{typography.label}"
    padding: "6px 12px"
  panel:
    backgroundColor: "{colors.surface-dark}"
    textColor: "{colors.ink-dark}"
    rounded: "{rounded.sm}"
  status-badge-awaiting:
    backgroundColor: "{colors.signal}"
    textColor: "{colors.on-signal}"
    typography: "{typography.label}"
    height: "24px"
---

# Design System: Messkonzept-Copilot

## Overview

<!-- markdownlint-disable-next-line MD036 -->
**Creative North Star: "The Control Room"**

A metering operator's control room: slate surfaces stacked in tones, hairline borders, one amber signal that means "act here" or "look here", and codes set in mono. The UI is a working instrument for people who read LBS codes, page numbers and run states all day. Density is moderate and rows are aligned; nothing floats, glows or tilts.

Dark is the default theme (set in `index.html`); light is a full peer, switched in the header. Both are built from the same roles, so every rule below holds in both.

The source of truth is code: tokens in `frontend/src/index.css`, components in `frontend/src/components/ui`. The user chose this direction (direction B) from five mockups; the plan is `docs/superpowers/plans/081220261410-mkc-595-ui-direction-b.md`.

**Key Characteristics:**

- Tonal slate layers instead of shadows.
- One amber signal, for action and attention only.
- Panels with a raised slate header and a 2 px amber top line.
- Mono for codes, panel headers and table column headers.
- 2 px corners everywhere.

## Colors

Cool slate neutrals in two themes, one saturated amber, and two state colours (green for done, red for failed).

### Primary

- **Control Amber** (signal): the primary button fill, the active nav underline, the panel header's top line, the awaiting and needs-review badges, the brand square. In light, amber text and edges switch to **Deep Amber Ink** (signal-ink-light) so they pass 4.5:1; the fill stays Control Amber.
- **Amber Hover** (signal-hover): the primary button's hover fill.
- **Amber Ink On Fill** (on-signal): text on an amber fill.

### Neutral

- **Night Ground / Fog Ground** (ground-dark / ground-light): the page canvas.
- **Panel Slate / Panel White** (surface-dark / surface-light): panels, header bar, cards.
- **Raised Slate** (raise-dark / raise-light): panel headers and inset option groups.
- **Selected Slate** (selected-dark / selected-light): hover and selected rows, loading bars.
- **Reading Slate / Reading Paper** (read-dark / read-light): long text taken from operator PDFs.
- **Hairline** (line-dark / line-light): every border and divider.
- **Control Grey** (control-dark / control-light): outlines of buttons, inputs and tags.
- **Ink, Ink 2, Muted** (ink / ink-2 / muted, per theme): primary text, secondary text, captions.

### Named Rules

**The One Signal Rule.** Amber marks action or attention, nothing else. It is never decoration and never the "inferred" mark.

**The Dashed Inference Rule.** An inferred LBS code is shown in brackets with a dashed underline and a dashed tag. The dashed mark is used for nothing else in the app.

## Typography

**Body Font:** IBM Plex Sans Variable (with IBM Plex Sans, system-ui)
**Label/Mono Font:** IBM Plex Mono (400, 500, 600)

**Character:** an engineering pairing: a neutral grotesque for reading, its mono sibling for codes and labels, so an LBS code and the text around it share one voice.

### Hierarchy

- **Headline** (600, 1.5rem): the page title, one per page.
- **Title** (500–600, 0.875–1rem): row titles, card titles, the brand.
- **Body** (400, 0.875rem): most text. Captions at 0.75rem in Muted. Prose at most about 65ch.
- **Label** (Mono 500, 0.75rem, wider tracking, uppercase): panel headers and table column headers only. Badges use Mono 11px uppercase.
- **Code** (Mono 400, 0.875rem, tabular numbers): LBS codes, IDs, counts in status cells.

### Named Rules

**The Mono Uppercase Rule.** Mono uppercase is for panel headers, table column headers and badges only. Never for body text or buttons.

## Layout

- The frame is centred at max 1440 px (Review: 1800 px), with 16 px side padding, 24 px from `sm`.
- The header is one bar: brand, main nav, page status cells, theme switch, sign-in or user button. The footer carries the public demo link.
- Pages stack panels with 24 px between them; panel bodies use 12–16 px padding.
- Lists are divided rows (hairline dividers) with a fixed-width status column on the left and the action on the right.
- Two-column grids from `sm` for entry points; single column below.

## Elevation & Depth

Flat. No shadows. Depth comes from tonal layers: ground, then panel surface, then raised header, then selected. Every layer is outlined with a hairline.

**The Flat Panel Rule.** Panels never cast shadows; a raised slate header and a hairline do the work.

## Shapes

Near-square: a 2 px radius on panels, buttons, inputs and badges. Status marks are 8 px squares (hollow, filled, half, barred, crossed). The brand mark is a 10 px amber square.

## Components

### Buttons

- **Shape:** near-square (2 px).
- **Primary:** Control Amber fill, Amber Ink text, 28–32 px high. One primary per view.
- **Outline:** a Control Grey border, no fill, ink text; Selected Slate on hover.
- **Focus:** a ring in the theme's ring colour (amber in dark, deep amber in light).

### Panels (signature)

- A section with a raised slate header, a 2 px amber top line, a mono uppercase label (Ink 2), an optional right slot (count, badge, button), and a Panel Slate body with a hairline border. The label is the section's accessible name.

### Status badges

- Mono 11px uppercase with a leading 8 px mark; the variant differs by fill and mark shape, never by colour alone. Awaiting and needs review: amber fill. Stopped: inverse fill. Running: outline. Done: outlined green. Failed: outlined red.

### LBS code

- The 13-digit code in mono with tabular numbers and a provenance tag: a solid "stated" tag, or brackets, a dashed underline and a dashed "inferred" tag.

### Source link

- "Open the operator's PDF, page N" in Deep Amber Ink (light) or amber (dark), underlined; the compact form is "p. N ↗".

### Inputs / option groups

- Native inputs and selects restyled: Control Grey border, 2 px corners. Option groups sit inset in a Raised Slate track.

### Navigation

- Text links in the header; the current page gets full ink and a 2 px amber underline, the others Muted with ink on hover.

## Do's and Don'ts

### Do

- **Do** put every section in a Panel with the raised header and amber top line.
- **Do** show an LBS code with `LbsCode`, always with its stated or inferred tag.
- **Do** check both themes; text pairs stay at 4.5:1 or more.
- **Do** carry status with shape as well as colour.

### Don't

- **Don't** use amber for "inferred", for decoration, or for more than the action and attention cues.
- **Don't** add shadows, gradients, glows or rounded-pill shapes.
- **Don't** set body text or buttons in mono uppercase.
- **Don't** use the dashed mark for anything but an inferred code.
