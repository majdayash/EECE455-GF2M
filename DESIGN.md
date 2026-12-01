---
name: GF2M
description: A calm, light, native-style desktop calculator for polynomial arithmetic in GF(2^m), with the working shown beside the answer.
colors:
  window-grey: "#F2F2F0"
  card-white: "#FCFCFB"
  charcoal: "#2E3033"
  slate-secondary: "#6B6E73"
  disabled-grey: "#9A9DA1"
  hairline: "#E2E2DF"
  track-grey: "#E9E9E6"
  thumb-edge: "#D3D3CF"
  step-block: "#F3F3F0"
  step-rule: "#D8D8D4"
  answer-blue: "#2F6BD8"
  answer-blue-soft: "#BCD0F5"
  error-red: "#C2453B"
  error-red-soft: "#F6D9D6"
typography:
  app-name:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "19pt"
    fontWeight: 700
  answer:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "40pt"
    fontWeight: 400
    lineHeight: 1
  card-title:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "18pt"
    fontWeight: 700
  segment-operator:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "15pt"
    fontWeight: 400
  expression:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "14pt"
    fontWeight: 400
  body:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "13pt"
    fontWeight: 400
  step-title:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "13pt"
    fontWeight: 700
  label:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "12pt"
    fontWeight: 700
  small:
    fontFamily: "system UI (TkDefaultFont: SF Pro, Segoe UI, DejaVu Sans)"
    fontSize: "12pt"
    fontWeight: 400
  entry:
    fontFamily: "SF Mono, Menlo, Consolas, DejaVu Sans Mono, Liberation Mono, TkFixedFont"
    fontSize: "16pt"
    fontWeight: 400
  code:
    fontFamily: "SF Mono, Menlo, Consolas, DejaVu Sans Mono, Liberation Mono, TkFixedFont"
    fontSize: "13pt"
    fontWeight: 400
  code-bold:
    fontFamily: "SF Mono, Menlo, Consolas, DejaVu Sans Mono, Liberation Mono, TkFixedFont"
    fontSize: "13pt"
    fontWeight: 700
rounded:
  thumb: "7px"
  control: "9px"
  card: "12px"
  pill: "9999px"
spacing:
  hairline-gap: "8px"
  pill-gap: "8px"
  control-gap: "10px"
  card-gap: "16px"
  section-gap: "18px"
  column-gap: "20px"
  card-pad: "20px"
  steps-pad: "22px"
  page-x: "28px"
  page-y: "20px"
components:
  card:
    backgroundColor: "{colors.card-white}"
    rounded: "{rounded.card}"
    padding: "20px"
  card-steps:
    backgroundColor: "{colors.card-white}"
    rounded: "{rounded.card}"
    padding: "22px"
  segmented-track:
    backgroundColor: "{colors.track-grey}"
    textColor: "{colors.slate-secondary}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "34px"
  segmented-track-operation:
    backgroundColor: "{colors.track-grey}"
    textColor: "{colors.slate-secondary}"
    typography: "{typography.segment-operator}"
    rounded: "{rounded.control}"
    height: "38px"
  segmented-thumb:
    backgroundColor: "{colors.card-white}"
    textColor: "{colors.charcoal}"
    rounded: "{rounded.thumb}"
  input-field:
    backgroundColor: "{colors.card-white}"
    textColor: "{colors.charcoal}"
    typography: "{typography.entry}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "42px"
  input-field-focus:
    backgroundColor: "{colors.card-white}"
    textColor: "{colors.charcoal}"
    rounded: "{rounded.control}"
  input-field-error:
    backgroundColor: "{colors.card-white}"
    textColor: "{colors.charcoal}"
    rounded: "{rounded.control}"
  input-field-disabled:
    backgroundColor: "{colors.step-block}"
    textColor: "{colors.disabled-grey}"
    rounded: "{rounded.control}"
  pill:
    backgroundColor: "{colors.card-white}"
    textColor: "{colors.charcoal}"
    typography: "{typography.small}"
    rounded: "{rounded.pill}"
    padding: "7px 14px"
  pill-hover:
    backgroundColor: "{colors.track-grey}"
    textColor: "{colors.charcoal}"
    rounded: "{rounded.pill}"
  answer:
    textColor: "{colors.answer-blue}"
    typography: "{typography.answer}"
  step-block:
    backgroundColor: "{colors.step-block}"
    textColor: "{colors.charcoal}"
    typography: "{typography.code}"
    padding: "0 0 0 14px"
  text-action:
    textColor: "{colors.answer-blue}"
    typography: "{typography.small}"
---

# Design System: GF2M

> **Update 2026-12-01: "Navy and Six Colours".** At the user's request the light, single-accent look described below was replaced. The window now uses the presentation deck's deep navy (window #0D1422, cards #172238, inset fields #0F1828, hairlines #2B4260, text #F0F5FF / #ADC0D6) with teal #62E0C8 for focus and links. Each operation owns a vivid colour (add #62E0C8, subtract #6CC4FF, multiply #A78BFA, divide #FFB547, inverse #FF7AB6, reduce #B5E36B) that fills its segment, borders the answer card, colours the answer, the step numbers and the final row of the working, and dots its example button. Errors use #FF7A70. The GF2M mark is four rounded colour tiles. Layout, type and spacing below are unchanged; read the colour sections below as history. The source of truth for colours is the palette at the top of app.py.

## Overview

**Creative North Star: "The Quiet Desk Utility"**

GF2M is a single-window desktop calculator built to the bar of macOS Calculator and System Settings, with the soft card calm of Notion and Craft. It shows one question and one answer at a time: pick an operation, type A and B, read the answer, follow the steps. Everything recalculates as you type, so the screen never asks for a "Compute" press and never hides the result behind a dialog.

The material is warm light grey and near-white, never pure white or black, chosen for a washed-out classroom projector where glare and harsh contrast tire the room. Flat white cards with hairline borders sit on a grey window; a single calm blue marks focus and the answer, and red appears only where an input is wrong. The density is deliberately low: generous padding, few controls visible, no diagrams. This world replaced a dense black-and-white "IC datasheet" design the user rejected as crammed and hard on the eyes; nothing from it carries over.

Type is the platform's own UI face (SF Pro, Segoe UI, DejaVu Sans via TkDefaultFont) so the app reads as native on every OS. Monospace is reserved for bit strings, where columns must line up and 0 must not read as O.

**Key Characteristics:**
- Warm light-grey window, near-white rounded cards, charcoal text; no pure black or white.
- One accent (blue) for focus and the answer only; red only for invalid input.
- Flat surfaces, hairline borders, no shadows anywhere.
- System UI font for all prose and controls; monospace only for bit strings.
- Live recalculation; fixed positions; errors explained in place under the field.

## Colors

A warm, low-glare neutral ramp carrying one calm blue and one muted red, each with a soft companion tint.

### Primary
- **Answer Blue** (answer-blue): the answer numeral in the Result card, the final result row inside the Steps blocks, the 2px focus ring on fields, segmented controls and pills, and the "Swap A and B" text action. 5.0:1 on card white.
- **Answer Blue Soft** (answer-blue-soft): the outer focus halo around a focused field and the text-selection background. Never a fill for content.

### Secondary
- **Muted Error Red** (error-red): the 2px ring on an invalid field and the explanatory note under it.
- **Error Red Soft** (error-red-soft): the outer halo around an invalid field.

### Neutral
- **Window Grey** (window-grey): the window and page background, the top bar, the examples area.
- **Card White** (card-white): every card surface, input interior, segmented thumb and resting pill.
- **Charcoal** (charcoal): primary text, entry text, selected segment labels, code rows. 12.9:1 on card white.
- **Slate Secondary** (slate-secondary): captions, hints, polynomial notes under fields, unselected segment labels, step numbers, step descriptions, the subtitle. 5.0:1 on card white.
- **Disabled Grey** (disabled-grey): disabled state only (the B label, field text and note when B is unused, the em-dash placeholder answer). Never for readable content.
- **Hairline** (hairline): card borders and the divider inside the Calculation card.
- **Track Grey** (track-grey): segmented-control tracks and the pill hover fill.
- **Thumb Edge** (thumb-edge): the 1px edge of the segmented thumb, segment dividers, resting field and pill outlines.
- **Step Block** (step-block): the grey band behind each step's working; also the disabled field fill.
- **Step Rule** (step-rule): the 1px rule under a table header row inside a step block.

### Named Rules
**The One Accent Rule.** Blue means "focus" or "the answer". It is never decoration, never a heading colour, never a fill behind content.

**The No Glare Rule.** No pure #000 or #FFF anywhere. The lightest surface is card white, the darkest ink is charcoal.

**The Red Means Fix Rule.** Red appears only on an invalid input and its note; the Result card goes neutral ("—" in disabled grey with "Fix the highlighted input to see the answer.") rather than turning red itself.

## Typography

**Display Font:** system UI face via TkDefaultFont (SF Pro / Segoe UI / DejaVu Sans)
**Body Font:** the same system UI face
**Label/Mono Font:** SF Mono, falling back to Menlo, Consolas, DejaVu Sans Mono, Liberation Mono, TkFixedFont

**Character:** One native sans in a handful of sizes, with bold only for names and titles; a mono face appears only where bits must align in columns.

Sizes are Tk points with Tk scaling forced to 96 dpi (1pt = 1.33px) on macOS, so the same numbers render the same size on macOS, Windows and Linux.

### Hierarchy
- **Answer** (regular, 40pt): the result numeral in the Result card, in answer blue. The single largest thing on screen.
- **App name** (bold, 19pt): "GF2M" at the top left.
- **Card title** (bold, 18pt): "Steps", followed by the expression in body slate.
- **Entry** (mono regular, 16pt): A and B fields.
- **Segment operator** (regular, 15pt): the operation control's symbols (+ − × ÷ A⁻¹ mod p).
- **Expression** (regular, 14pt): "57 × 83 =" above the answer, in slate.
- **Body** (regular, 13pt): captions, segmented labels in the top bar, step descriptions and prose, the answer's binary/polynomial line.
- **Step title** (bold, 13pt): "Step n" in slate, then the title in charcoal, with a hanging indent.
- **Code** (mono regular / bold, 13pt): rows inside step blocks; bold for result rows and table headers.
- **Label** (bold, 12pt): the operand names A and B.
- **Small** (regular, 12pt): hints, notes, field labels in the top bar, pills, "Try an example", the subtitle.

### Named Rules
**The Mono Is For Bits Rule.** Monospace is used for the A/B entries and the step-block rows, nowhere else. Labels, captions, buttons and the answer stay in the system face.

**The Pretty Exponent Rule.** Polynomials are shown with Unicode superscripts (x⁸ + x⁴ + x³ + x + 1, A⁻¹), never caret notation.

## Layout

A fixed two-column window: 1280 × 740 default, minimum 1180 × 700. Page padding is 28px horizontally and 20px vertically on window grey.

- **Top bar:** "GF2M" left, then the field subtitle (GF(2⁸) · p(x) = …) in slate small type, 14px after it. Right-aligned: the label "Field m =" with a 7-item segmented control (290px), then 26px of air, then "Format" with a Hex/Binary segmented control (170px). 18px below the bar.
- **Left column (470px fixed):** the Calculation card (operation control, caption, hairline divider, A, B), 16px gap, the Result card (expression, answer, binary/polynomial note), 18px gap, then "Try an example" and a row of pills spaced 8px apart, directly on the window grey.
- **Right column (flexible):** the Steps card at full height, 20px from the left column. Only this column grows with the window.

Spacing is a small set of steps: 5–6px (label to field, field to note), 8px (caption, pill gap), 10px (between A and B rows), 14px (divider breathing room), 16–20px (between cards and columns, card padding), 26–28px (top-bar group gap, page margin).

### Named Rules
**The Fixed Seat Rule.** Nothing moves when state changes. B is disabled, never hidden, for one-operand operations; A's note reserves two lines and B's one; the Result card keeps its height when it falls back to "—". The answer is always in the same spot.

**The Wrap To Width Rule.** Notes wrap at the width they actually receive (measured on resize), never at a guessed pixel count.

## Elevation & Depth

The system is flat. There are no shadows. Depth is conveyed only by tone: near-white cards on a warm grey window, each with a 1px hairline border; the segmented thumb lifts by being card-white on a darker track with a 1px thumb-edge outline. State is shown by rings and fills (blue focus ring with a soft blue halo, red error ring with a soft red halo), not elevation.

### Named Rules
**The Flat Card Rule.** Cards are a fill plus a hairline. If a surface needs to stand out, it changes tone; it never gains a shadow.

## Shapes

Gently rounded throughout, drawn as a single polygon per shape with each corner traced in eight segments, so long edges stay straight and no seams appear between corner and edge pieces. Radii step down with size: cards 12px; fields and segmented tracks 9px; the inner ring of a focused or invalid field 8px; segmented thumbs 7px with a 3px inset from the track; pills fully rounded (half their height). Dividers and rules are 1px straight lines. Step blocks are square-edged grey bands with a 14px left inset.

## Components

### Segmented Controls
Native-feeling, quiet, keyboard-reachable.
- **Shape:** track-grey track (9px radius); the chosen item sits on a card-white thumb (7px radius) with a 1px thumb-edge outline, inset 3px.
- **Labels:** charcoal when selected or hovered, slate otherwise. Thin thumb-edge dividers separate unselected neighbours and disappear beside the thumb.
- **Focus:** a 2px answer-blue ring around the whole track. Tab to it, arrow keys step through items.
- **Sizes:** 34px tall in the top bar (body type), 38px for the operation control (15pt operator symbols), full card width.

### Cards / Containers
- **Corner Style:** 12px.
- **Background:** card white on window grey.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** 1px hairline.
- **Internal Padding:** 20px; the Steps card 22px and stretches to full column height.

### Inputs / Fields
- **Style:** 42px tall, 9px radius, card-white interior, 1px thumb-edge outline at rest, mono 16pt charcoal text inset 14px. Labelled with the operand name (bold) on the left and a slate format hint on the right ("hex, 0 to FF", "binary, up to 8 bits", "any length"). The slate polynomial note sits under the field.
- **Focus:** a soft answer-blue-soft halo with a 2px answer-blue ring inset 2px (8px radius). Selection uses the soft blue.
- **Error:** the same construction in error-red-soft and error-red; the note under the field turns red and says what is wrong and how to fix it.
- **Disabled:** step-block fill, hairline outline, disabled-grey text; the label and note go disabled grey and the note says why ("B isn't used by A⁻¹.").
- **Keyboard:** typing + − * / in A selects that operation and moves focus to B with its contents selected.

### Pills (example buttons)
- **Style:** fully rounded, card-white with a 1px thumb-edge outline, small charcoal text, 14px side padding, on window grey.
- **State:** hover fills track grey; focus swaps the outline to a 2px answer-blue ring; Space or Return activates.

### Result Card
The answer numeral at 40pt in answer blue, the expression above it in slate ("57 × 83 ="), and the other base plus the polynomial below it, separated by a spaced middle dot. When inputs are invalid it shows "Result", a disabled-grey "—", and a one-line instruction.

### Steps Card (signature)
- **Header:** "Steps" card title plus the expression and field in slate body type.
- **Step heading:** "Step n" bold slate, three spaces, title bold charcoal, wrapping with a hanging indent; a slate description line follows.
- **Working:** each step's rows sit in a full-width step-block grey band, 14px left inset, mono 13pt; XOR rows in slate, intermediate results bold charcoal, the final result row bold answer blue. Table headers are bold with a 1px step-rule under them. Prose rows inside a block use the system face in slate.
- **Remarks:** one-line checks sit outside the blocks in charcoal body type.
- **Empty state:** "The steps appear here once the inputs are valid." in slate.
- **Scrolling:** scrollbars appear only while content overflows. Long rows scroll horizontally rather than wrap.

### Platform behaviour
The macOS title bar is held in light (aqua) appearance even in system dark mode. Tk scaling is forced to 96/72 on macOS and the process is DPI-aware on Windows, so sizes match across platforms and stay crisp on projectors.

## Do's and Don'ts

### Do:
- **Do** keep every surface warm grey or near-white, with charcoal ink (no #000, no #FFF).
- **Do** reserve answer blue for focus rings, the answer and the final step row, plus the single "Swap A and B" text action.
- **Do** draw every rounded shape with the single-polygon traced-corner method, using the 12 / 9 / 8 / 7px radius steps and full rounding for pills.
- **Do** show invalid input in place: red ring plus halo on the field, a red note under it that names the bad character or limit and the fix.
- **Do** disable, never hide, controls that do not apply, and say why in the note.
- **Do** use monospace only for bit strings (entries and step blocks), in the SF Mono stack.
- **Do** set notes to wrap to their measured width and let scrollbars auto-hide.

### Don't:
- **Don't** add shadows, gradients or elevated layers; depth is tone and hairlines.
- **Don't** reintroduce the rejected "IC datasheet" look: dense black-and-white panels, bit-box diagrams, or many things on screen at once.
- **Don't** use disabled grey for anything a viewer is meant to read.
- **Don't** move the Result card or reflow the Calculation card when an operation changes or an error appears.
- **Don't** add a second accent colour, or use blue for headings and decoration.
