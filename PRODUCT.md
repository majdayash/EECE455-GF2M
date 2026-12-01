# Product

<!-- impeccable:product-schema 1 -->

## Platform

desktop (Python Tkinter, stdlib only; macOS, Windows, Linux)

## Users
A student team presenting EECE 455/632 (Cryptography and Network Security) Project 2 live, driving the app on a projector in front of the instructor and class. The audience reads from the back of a room while the presenter talks through each operation.

## Product Purpose
A calculator for polynomial arithmetic in GF(2^m), 2 ≤ m ≤ 8, with the assignment's fixed irreducible polynomials: modulo reduction, multiplicative inverse, addition, subtraction, multiplication, division. Inputs and outputs in binary or hexadecimal. Success: the audience sees both the answer and how it was derived (XOR columns, long-division reduction, extended Euclidean table) without the presenter hunting for anything.

## Positioning
Shows the actual working, step by step, in the notation used in class, not just a result.

## Operating Context
Live demo following the script in REPORT_v2.pdf section 7 (57 × 83 = C1, 53⁻¹ = CA, 57 ÷ 83 = 38, reduce 1FFFF = 6B, switch to binary, divide by zero error). Projector: low contrast, washed-out colours, viewers far away.

## Capabilities and Constraints
- Math lives in gf2m.py and is verified exhaustively; the UI must not change it.
- Python standard library only (tkinter/ttk); no pip installs.
- The answer and the working carry equal weight on screen.
- Name is free to change (user confirmed); report/slide screenshots will need retaking.

## Brand Commitments
- 2026-12-01: the user asked for a more creative, colourful interface, superseding the calm light look below. The app now uses the presentation deck's deep navy with one vivid colour per operation (teal +, sky −, violet ×, amber ÷, pink A⁻¹, lime mod p); that colour marks the chosen operation, the answer card, the step numbers and the example buttons.
- 2026-11-26: the user rejected the dense black-and-white "IC datasheet" look as crammed, hard on the eyes and hard to understand, and chose the category standard: a clean, light, platform-native utility. Reference bar: macOS Calculator / System Settings, and Notion / Craft. Calm low-glare neutrals, one accent, lots of air, little on screen at once, no bit-box diagrams.

## Evidence on Hand
REPORT_v2.pdf, PRESENTATION_v2.pptx, test_gf2m.py (14 tests). No user testing or external claims.

## Product Principles
1. Readable from the back of the room.
2. Obvious next action: someone new can do the demo without being told.
3. The derivation is shown in the notation of the course, not paraphrased.
4. Errors explain what to fix, in place.
