# GF2M — EECE 455/632 Project 2

A standalone educational desktop calculator for polynomial-basis arithmetic in **GF(2^m)**, for **m = 2 through 8**. Implements precisely the irreducible polynomials prescribed in the Fall 2026 course project list.

## Quick start (macOS / Windows / Linux)

1. Install Python 3.10 or later from python.org. For macOS, use the python.org installer with Tk support if your installed Python lacks Tkinter.
2. Extract the ZIP file.
3. Open Terminal in the project folder.
4. Run `python3 app.py` (on Windows, `py app.py` or `python app.py`).

No `pip install` or external Python packages are needed to run the program.

## How to use

On first launch a welcome card explains what the app does, who it is for and how to start; the **About** button at the top right opens it again. Tick *Show this every time GF2ᵐ starts* to keep it (the choice is saved in `~/.gf2m.json`; set `GF2M_WELCOME=0` to skip it, e.g. for scripted recordings).

The window uses a deep navy theme with one colour per operation (teal +, sky −, violet ×, amber ÷, pink A⁻¹, lime mod p): the chosen operation's colour marks its button, the answer card, the step numbers and the final row of the working. The calculation is on the left and the worked steps on the right. Everything recalculates as you type; there is no Calculate button. A **Copy** button on the answer card copies the result as shown, and hovering any bit in the working lights up its column and names its power of x.

1. **Field and format** (top right): pick the degree m from 2 to 8, and Hex or Binary. The field's irreducible polynomial p(x) is shown next to the app name. Switching format converts what you have already typed.
2. **Operation**: pick +, −, ×, ÷, A⁻¹ or mod p. The line underneath says what it computes. For A⁻¹ and mod p, B is greyed out (it isn't used) but stays in place, so nothing on screen moves.
3. **A and B**: type the values. The polynomial each one represents is shown under it. Typing `+ - * /` in A picks that operation and jumps to B, like a calculator. For field arithmetic A and B must fit in m bits; **mod p** accepts any length.
4. **Result**: the expression, the answer in large type, and the other format and polynomial under it.
5. **Steps**: the working as done by hand: the XOR column for addition and subtraction, the shifted partial products of the carry-less multiplication, each `p(x)·xᵏ` cancellation of the reduction, and the extended-Euclidean table (q, r, t per row) for inverses and division. Each new result plays out row by row: in a reduction, the leading 1 about to be cancelled lights up in the operation's colour and then stays struck through. **Skip »** shows everything at once; **▶ Replay** plays it again.

6. **Ask Galois** (the Steps | Ask Galois switch above the steps): Galois, an AI tutor named after Évariste Galois (GF = Galois Field), that explains the current result, teaches any operation one step at a time, quizzes you and checks your answers. See *Galois, the AI tutor* below.

The **Try an example** buttons load the presentation script in one click: 57 × 83, 53⁻¹, 57 ÷ 83, 1FFFF mod p and 57 ÷ 0.

Mistakes are explained under the input that caused them (a non-hex digit, a value too large for the field, inverse of 0, division by 0), with the field outlined in red; the answer and steps stay blank until it is fixed. Keyboard: Tab moves between controls, the arrow keys move within a segmented control.

**Examples:** In GF(2^8), `57 × 83 = C1`; the inverse of `53` is `CA`. In this field the modulus is `x^8 + x^4 + x^3 + x + 1`.

## Galois, the AI tutor (optional)

The Ask Galois tab is a chat with Galois, a tutor powered by Google Gemini. The calculator works fully without it.

- **Setup:** get a free API key at [aistudio.google.com](https://aistudio.google.com), then either set the `GEMINI_API_KEY` environment variable or paste the key into a file named `gemini_key.txt` next to `app.py`. That file is git-ignored; never commit a key.
- **Requirements:** an internet connection. Still no `pip install`: the Gemini API is called with Python's built-in `urllib`.
- **Correctness:** the model never does the arithmetic. Through function calling it asks `gf2m.py` for every result, partial product, reduction row and Euclid table it quotes, so the numbers come from the verified code. The tutor can also load a calculation into the calculator.
- **Use:** *Explain this result*, *Teach me step by step* (one step per message; reply with your attempt or "next"), *Quiz me* (a practice problem it checks), or any question in your own words.
- Set `GEMINI_MODEL` to use a specific model; by default it uses Gemini Flash-Lite and falls back to other Flash models when one is busy.

## Algorithms

- Elements are represented as nonnegative integers; the binary bits encode polynomial coefficients over GF(2).
- Addition and subtraction use bitwise XOR.
- Multiplication uses carryless polynomial multiplication followed by polynomial long-division remainder.
- Reduction uses repeated cancellation of leading terms with the modulus.
- Inverses use the polynomial extended Euclidean algorithm.
- Division is multiplication by the inverse of the denominator.

## Project structure

- `app.py` — Tkinter GUI (pure Python standard library)
- `tutor.py` — the AI tutor: Gemini REST client and the tools it calls in `gf2m.py`
- `PRODUCT.md`, `DESIGN.md` — who the interface is for and the design system it follows
- `gf2m.py` — mathematical implementation (separate from GUI)
- `test_gf2m.py` — unit and randomized property tests
- `test_tutor.py` — offline tests of the tutor's tools and conversation loop (no network)
- `REPORT_v2.pdf` — written technical report
- `PRESENTATION_v2.pptx` — slide deck for the live presentation

## Testing

Run `python3 -m unittest -v test_gf2m` (14 tests, about 1 second). The tutor has its own offline suite: `python3 -m unittest -v test_tutor` (9 tests). The suite includes:

- **Exhaustive comparison with an independent reference implementation**, written from the assignment's polynomial list and sharing no code with `gf2m.py` (shift-and-reduce multiplication, bit-by-bit reduction, brute-force search for inverses and quotients). Every operand pair of all seven fields (87,376 pairs) is checked for +, −, ×, ÷, plus every inverse, uniqueness of inverses and quotients, and reduction of all inputs below 2^12 and 500 random 200-bit polynomials per field.
- Checks that the step-by-step explanations give the same answers as the direct operations and reproduce the AES worked examples.
- FIPS-197 reference values, randomized algebraic properties, input parsing, and error handling.

## Submission and presentation recommendations

Verify that your instructor approves Project 2 and check whether a particular report format, programming language, or live demonstration is required. Run the GUI on the computer you will use for your presentation. Demonstrate hexadecimal multiply, inverse, division, modulo reduction, and binary mode. Be ready to explain XOR, modular reduction, and why zero has no inverse.

## Scope and security

This is an **educational polynomial arithmetic tool**, not a production cryptographic library. It does not implement AES encryption, authentication, or key storage.
