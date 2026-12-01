"""GF2M: polynomial arithmetic in GF(2^m), m = 2..8 (EECE 455/632 Project 2).

Run with: python3 app.py   (standard library only; macOS, Windows, Linux)

A calm, light utility in the spirit of the macOS Calculator and System Settings:
pick an operation, type A and B, read the answer; the worked steps sit beside it.
Everything recalculates as you type.
"""
import json
import math
import os
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import font as tkfont, ttk

from gf2m import LABEL, Field, polynomial, parse_input
import tutor

# Palette: the presentation deck's deep navy, with one vivid colour per operation.
WINDOW = '#0D1422'     # window background (the deck's slide background)
CARD = '#172238'       # card surface
FIELD = '#0F1828'      # inset surfaces: input interiors, segmented tracks
TEXT = '#F0F5FF'       # primary text, 13.9:1 on CARD
TEXT2 = '#ADC0D6'      # secondary text, 8.2:1 on CARD
TEXT3 = '#6B7F99'      # placeholders and disabled
HAIR = '#2B4260'       # hairlines and card borders
TRACK = FIELD          # segmented-control track
THUMB = '#2E4568'      # neutral segmented thumb
THUMB_EDGE = '#3A5579'
CODE_BG = '#111B2E'    # step blocks
CODE_RULE = '#2B4260'
ACCENT = '#62E0C8'     # focus rings and links (the deck's teal)
ACCENT_SOFT = '#24515A'
ERROR = '#FF7A70'
ERROR_SOFT = '#4A2430'
INK = '#0D1422'        # text on a vivid fill

# Each operation has its own colour; it marks the chosen operation, the answer and the steps.
OP_COLORS = {
    'add': '#62E0C8',       # teal
    'subtract': '#6CC4FF',  # sky
    'multiply': '#A78BFA',  # violet
    'divide': '#FFB547',    # amber
    'inverse': '#FF7AB6',   # pink
    'reduce': '#B5E36B',    # lime
}
LOGO = ('#62E0C8', '#A78BFA', '#FFB547', '#FF7AB6')   # the four tiles of the GF2M mark

OPERATIONS = [  # key, label on the control, caption under it
    ('add', '+', 'Addition: A + B, which is bitwise XOR'),
    ('subtract', '−', 'Subtraction: A − B, the same as addition in GF(2ᵐ)'),
    ('multiply', '×', 'Multiplication: A × B mod p(x)'),
    ('divide', '÷', 'Division: A × B⁻¹ mod p(x)'),
    ('inverse', 'A⁻¹', 'Inverse: the A⁻¹ with A × A⁻¹ = 1'),
    ('reduce', 'mod p', 'Reduction: A mod p(x), A can be any length'),
]
CAPTION = {k: c for k, _, c in OPERATIONS}
SYMBOL = {'add': '+', 'subtract': '−', 'multiply': '×', 'divide': '÷'}
UNARY = {'inverse', 'reduce'}
EXAMPLES = [  # the live-demo script from the report, all in GF(2^8), hexadecimal
    ('57 × 83', 'multiply', '57', '83'),
    ('53⁻¹', 'inverse', '53', None),
    ('57 ÷ 83', 'divide', '57', '83'),
    ('1FFFF mod p', 'reduce', '1FFFF', None),
    ('57 ÷ 0', 'divide', '57', '0'),
]
TUTOR_PROMPTS = [  # suggestion buttons in the Ask Galois tab: label, message sent
    ('Explain this result', 'Explain how the calculator got the current result.'),
    ('Teach me step by step', 'Teach me how to do the current operation by hand, one step at a time.'),
    ('Quiz me', 'Quiz me: give me a practice problem to solve by hand.'),
]
LATEX = {r'\cdot': '·', r'\oplus': '⊕', r'\times': '×', r'\equiv': '≡', r'\pmod': ' mod ', r'\bmod': ' mod ', r'\mod': ' mod ',
         r'\to': '→', r'\rightarrow': '→', r'\neq': '≠', r'\leq': '≤', r'\geq': '≥', '{': '', '}': ''}

_SUP = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')


def pretty(text):
    """x^13 -> x¹³ and ^(-1) -> ⁻¹."""
    text = text.replace('^(-1)', '⁻¹')
    return re.sub(r'\^(\d+)', lambda g: g.group(1).translate(_SUP), text)


def sup(n):
    return str(n).translate(_SUP)


def round_rect(canvas, x1, y1, x2, y2, r, fill='', outline='', width=1, tags=()):
    """A crisp rounded rectangle (Tk has no native one), drawn as ONE plain polygon whose corners
    are traced point by point. Tk's smoothed polygon wobbles on long edges, and separate arc and
    rectangle pieces leave hairline seams where they meet."""
    x1, y1, x2, y2 = round(x1), round(y1), round(x2), round(y2)
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = []
    for cx, cy, start in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for k in range(9):   # 8 segments per quarter circle
            angle = math.radians(start + k * 90 / 8)
            pts += [cx + r * math.cos(angle), cy + r * math.sin(angle)]
    return canvas.create_polygon(pts, fill=fill, outline=outline, width=width, tags=tags)


def pick_font(root, names, fallback):
    installed = {f.lower(): f for f in tkfont.families(root)}
    return next((installed[n.lower()] for n in names if n.lower() in installed), fallback)


def mix(c1, c2, t):
    """The colour a fraction t of the way from c1 to c2 (both #RRGGBB)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02X%02X%02X' % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def ease(t):
    return 1 - (1 - t) ** 3           # ease-out cubic: quick start, soft landing


class Tween:
    """Runs step(t) for t from 0 to 1 over `ms` milliseconds on a widget; starting a new one cancels it."""
    FRAME = 16

    def __init__(self, widget):
        self.widget, self.job = widget, None

    def run(self, ms, step):
        self.cancel()
        frames = max(1, ms // self.FRAME)

        def tick(i=1):
            t = i / frames
            step(ease(t))
            self.job = self.widget.after(self.FRAME, tick, i + 1) if i < frames else None
        tick()

    def cancel(self):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None


class Card(tk.Canvas):
    """A rounded navy card on the window background. Put content in .inner.
    With fill=True the inner frame takes the card's full height (for the Steps card).
    set_accent(colour) fades in a coloured border with a thicker top edge."""

    def __init__(self, parent, pad=20, fill=False):
        super().__init__(parent, bg=WINDOW, highlightthickness=0, bd=0, height=40)
        self.pad, self.fill, self.accent = pad, fill, None
        self.edge, self.top = HAIR, 1          # what is drawn now; differs from accent mid-fade
        self.tween = Tween(self)
        self.inner = tk.Frame(self, bg=CARD)
        self.win = self.create_window(pad, pad, window=self.inner, anchor='nw')
        self.bind('<Configure>', self._layout)
        if not fill:
            self.inner.bind('<Configure>', self._fit)

    def _layout(self, e=None):
        w, h = (e.width, e.height) if e else (self.winfo_width(), self.winfo_height())
        if w < 10:
            return
        self.delete('shape')
        side = 2 if self.top > 1 else 1
        round_rect(self, 0, 0, w - 1, h - 1, 12, fill=self.edge, outline='', tags='shape')
        round_rect(self, side, self.top, w - 1 - side, h - 1 - side, 11, fill=CARD, outline='', tags='shape')
        self.tag_lower('shape')
        self.itemconfig(self.win, width=max(1, w - 2 * self.pad))
        if self.fill:
            self.itemconfig(self.win, height=max(1, h - 2 * self.pad))

    def set_accent(self, color):
        if color == self.accent:
            return
        self.accent = color
        start, end = self.edge, color or HAIR
        top0, top1 = self.top, 5 if color else 1

        def step(t):
            self.edge = mix(start, end, t)
            self.top = round(top0 + (top1 - top0) * t)
            self._layout()
        self.tween.run(260, step)

    def _fit(self, _e):
        want = self.inner.winfo_reqheight() + 2 * self.pad
        if int(self.cget('height')) != want:
            self.config(height=want)


class Segmented(tk.Canvas):
    """A segmented control: dark track, a thumb on the chosen item that slides when the choice changes.
    Click, or Tab to it and use the arrow keys."""

    def __init__(self, parent, items, command, font, bg=CARD, height=34, width=None, colors=None):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=height,
                         width=width or 200, takefocus=1, cursor='hand2')
        self.items, self.command, self.font = items, command, font
        self.colors = colors or {}        # value -> vivid thumb colour (the operation picker)
        self.value, self.hover, self.h = items[0][0], None, height
        self.pos, self.fill = 0.0, self._thumb_color(self.value)   # thumb position (in items) and colour now
        self.tween = Tween(self)
        self.bind('<Configure>', lambda e: self.redraw())
        self.bind('<Button-1>', self._click)
        self.bind('<Motion>', self._motion)
        self.bind('<Leave>', lambda e: self._set_hover(None))
        self.bind('<FocusIn>', lambda e: self.redraw())
        self.bind('<FocusOut>', lambda e: self.redraw())
        self.bind('<Left>', lambda e: self._step(-1))
        self.bind('<Right>', lambda e: self._step(1))

    def _thumb_color(self, value):
        return self.colors.get(value, THUMB)

    def set(self, value):
        keys = [v for v, *_ in self.items]
        self.value = value
        target, color = float(keys.index(value)), self._thumb_color(value)
        if not self.winfo_ismapped():         # first layout: no slide
            self.tween.cancel()
            self.pos, self.fill = target, color
            self.redraw()
            return
        p0, c0 = self.pos, self.fill

        def step(t):
            self.pos, self.fill = p0 + (target - p0) * t, mix(c0, color, t)
            self.redraw()
        self.tween.run(200, step)

    def choose(self, value):
        if value != self.value:
            self.set(value)
            self.command(value)

    def _index_at(self, x):
        w = self.winfo_width()
        return max(0, min(len(self.items) - 1, int((x - 3) // ((w - 8) / len(self.items)))))

    def _click(self, e):
        self.focus_set()
        self.choose(self.items[self._index_at(e.x)][0])

    def _motion(self, e):
        self._set_hover(self._index_at(e.x))

    def _set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self.redraw()

    def _step(self, d):
        keys = [v for v, *_ in self.items]
        self.choose(keys[(keys.index(self.value) + d) % len(keys)])

    def redraw(self):
        self.delete('all')
        w, h = self.winfo_width(), self.h
        if w < 10:
            return
        focused = self.focus_get() is self
        round_rect(self, 0, 0, w - 1, h - 1, 9, fill=TRACK, outline=ACCENT if focused else '',
                   width=2 if focused else 1)
        seg = (w - 8) / len(self.items)   # thumbs span 3 .. w-5: a visible 3px inset at both ends
        vivid = self.fill != THUMB
        x1 = 3 + self.pos * seg
        round_rect(self, x1, 3, x1 + seg, h - 4, 7, fill=self.fill, outline=self.fill if vivid else THUMB_EDGE)
        for i, (value, label, *_) in enumerate(self.items):
            xa, xb = 3 + i * seg, 3 + (i + 1) * seg
            if i and abs(self.pos - (i - 0.5)) >= 1:       # no divider next to the thumb
                self.create_line(xa, 10, xa, h - 10, fill=HAIR)
            under = abs(self.pos - i) < 0.5
            if under:
                color = INK if vivid else TEXT
            elif i == self.hover:
                color = self.colors.get(value, TEXT)
            else:
                color = TEXT2
            self.create_text((xa + xb) / 2, h / 2 - 1, text=label, font=self.font, fill=color)


class Pill(tk.Canvas):
    """A small rounded button (used for the demo examples)."""

    def __init__(self, parent, text, command, font, bg=WINDOW, dot=None, widest=None, filled=None, pad=28):
        f = tkfont.Font(parent, font=font)
        w, h = f.measure(widest or text) + pad + (14 if dot else 0), f.metrics('linespace') + 14
        super().__init__(parent, bg=bg, width=w, height=h, highlightthickness=0, bd=0,
                         takefocus=1, cursor='hand2')
        self.text, self.font, self.command, self.w, self.h, self.hover = text, font, command, w, h, False
        self.dot, self.filled = dot, filled      # filled: a solid primary button in that colour
        self.bind('<Button-1>', lambda e: command())
        for key in ('<space>', '<Return>'):
            self.bind(key, lambda e: command())
        self.bind('<Enter>', lambda e: self._set(True))
        self.bind('<Leave>', lambda e: self._set(False))
        self.bind('<FocusIn>', lambda e: self.redraw())
        self.bind('<FocusOut>', lambda e: self.redraw())
        self.redraw()

    def _set(self, hover):
        self.hover = hover
        self.redraw()

    def set_text(self, text):
        self.text = text
        self.redraw()

    def redraw(self):
        self.delete('all')
        focused = self.focus_get() is self
        if self.filled:
            fill = mix(self.filled, '#FFFFFF', 0.18) if self.hover else self.filled
            round_rect(self, 1, 1, self.w - 1, self.h - 1, self.h / 2, fill=fill,
                       outline=TEXT if focused else fill, width=2 if focused else 1)
            self.create_text(self.w / 2, self.h / 2, text=self.text, font=self.font, fill=INK)
            return
        edge = ACCENT if focused else (self.dot if self.hover and self.dot else THUMB_EDGE)
        round_rect(self, 1, 1, self.w - 1, self.h - 1, self.h / 2, fill=THUMB if self.hover else CARD,
                   outline=edge, width=2 if focused else 1)
        x = self.w / 2
        if self.dot:
            r, cx = 4, 16
            self.create_oval(cx - r, self.h / 2 - r, cx + r, self.h / 2 + r, fill=self.dot, outline='')
            x += 7
        self.create_text(x, self.h / 2, text=self.text, font=self.font, fill=TEXT)


class InputField(tk.Canvas):
    """A rounded text field: grey hairline at rest, blue ring when focused, red when invalid."""

    def __init__(self, parent, var, font, height=42):
        super().__init__(parent, bg=CARD, highlightthickness=0, bd=0, height=height)
        self.h, self.state = height, 'normal'
        self.entry = tk.Entry(self, textvariable=var, font=font, bg=FIELD, fg=TEXT, relief='flat', bd=0,
                              highlightthickness=0, insertbackground=TEXT, selectbackground=ACCENT_SOFT,
                              selectforeground=TEXT, disabledbackground=CODE_BG, disabledforeground=TEXT3)
        self.win = self.create_window(14, height / 2, window=self.entry, anchor='w')
        self.bind('<Configure>', lambda e: self.redraw())
        self.entry.bind('<FocusIn>', lambda e: self.redraw())
        self.entry.bind('<FocusOut>', lambda e: self.redraw())
        self.bind('<Button-1>', lambda e: self.entry.focus_set())

    def set_state(self, state):
        if state != self.state:
            self.state = state
            self.entry.config(state='disabled' if state == 'disabled' else 'normal')
            self.redraw()

    def redraw(self):
        self.delete('ring')
        w, h = self.winfo_width(), self.h
        if w < 10:
            return
        focused = self.focus_get() is self.entry
        if self.state == 'disabled':
            round_rect(self, 0, 0, w - 1, h - 1, 9, fill=CODE_BG, outline=HAIR, tags='ring')
        elif self.state == 'error':
            round_rect(self, 0, 0, w - 1, h - 1, 9, fill=ERROR_SOFT, outline='', tags='ring')
            round_rect(self, 2, 2, w - 3, h - 3, 8, fill=FIELD, outline=ERROR, width=2, tags='ring')
        elif focused:
            round_rect(self, 0, 0, w - 1, h - 1, 9, fill=ACCENT_SOFT, outline='', tags='ring')
            round_rect(self, 2, 2, w - 3, h - 3, 8, fill=FIELD, outline=ACCENT, width=2, tags='ring')
        else:
            round_rect(self, 0, 0, w - 1, h - 1, 9, fill=FIELD, outline=HAIR, tags='ring')
        self.tag_lower('ring')
        self.itemconfig(self.win, width=w - 28)


class Check(tk.Frame):
    """A small rounded checkbox with a clickable label, drawn to match the navy theme."""

    def __init__(self, parent, text, var, font):
        super().__init__(parent, bg=parent.cget('bg'), cursor='hand2')
        self.var = var
        self.box = tk.Canvas(self, width=18, height=18, bg=parent.cget('bg'), highlightthickness=0, bd=0)
        self.box.pack(side='left')
        lab = tk.Label(self, text=text, font=font, fg=TEXT2, bg=parent.cget('bg'), padx=8, bd=0)
        lab.pack(side='left')
        for w in (self, self.box, lab):
            w.bind('<Button-1>', lambda e: self.var.set(not self.var.get()))
        var.trace_add('write', lambda *_: self.redraw())
        self.redraw()

    def redraw(self):
        c = self.box
        c.delete('all')
        on = self.var.get()
        round_rect(c, 1, 1, 17, 17, 5, fill=ACCENT if on else FIELD, outline=ACCENT if on else THUMB_EDGE)
        if on:
            c.create_line(5, 9.5, 8, 12.5, 13.5, 6, fill=INK, width=2.2, capstyle='round', joinstyle='round')


def wrap_to_width(label):
    """Wrap a label's text at the width it actually gets, not at a guessed pixel count."""
    label.bind('<Configure>', lambda e: label.config(wraplength=max(1, e.width - 2)))


def autohide(scrollbar, **grid):
    """A scroll command that shows the scrollbar only while the content overflows."""
    def command(first, last):
        if float(first) <= 0.0 and float(last) >= 1.0:
            scrollbar.grid_remove()
        else:
            scrollbar.grid(**grid)
        scrollbar.set(first, last)
    return command


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        if sys.platform == 'darwin':
            # Tk on macOS maps 1pt to 1px; use the 96-dpi mapping so sizes match Windows/Linux
            try:
                if float(self.tk.call('tk', 'scaling')) < 1.3:
                    self.tk.call('tk', 'scaling', 96 / 72)
            except tk.TclError:
                pass
        self.title('GF2ᵐ')
        try:   # a dark title bar, to match the navy window
            self.tk.call('::tk::unsupported::MacWindowStyle', 'appearance', self._w, 'darkaqua')
        except tk.TclError:
            pass
        self.configure(bg=WINDOW)
        self._style_scrollbars()
        self.geometry('1280x740')
        self.minsize(1180, 700)
        sans = tkfont.nametofont('TkDefaultFont').actual()['family']   # SF Pro / Segoe UI / DejaVu Sans
        mono = pick_font(self, ('SF Mono', 'Menlo', 'Consolas', 'DejaVu Sans Mono', 'Liberation Mono'), 'TkFixedFont')
        self.f = {
            'app': (sans, 19, 'bold'), 'subtitle': (sans, 12), 'label': (sans, 12, 'bold'),
            'body': (sans, 13), 'small': (sans, 12), 'seg': (sans, 13), 'seg_op': (sans, 15),
            'card_title': (sans, 18, 'bold'), 'entry': (mono, 16), 'expr': (sans, 14),
            'answer': (sans, 40), 'step': (sans, 13, 'bold'), 'prose': (sans, 13),
            'code': (mono, 13), 'code_b': (mono, 13, 'bold'),
        }
        self.mono = mono
        self.m, self.mode, self.op = 8, 'Hexadecimal', 'multiply'
        self.a = tk.StringVar(value='57')
        self.b = tk.StringVar(value='83')
        self._pending = None
        self.tutor = tutor.Tutor()
        self.tutor_busy = False
        self.ui_queue = queue.Queue()     # work the tutor thread hands to the Tk thread
        self._build()
        self._poll_id = self.after(50, self._poll_ui_queue)
        self.welcome = None
        if self._welcome_at_startup():
            self.after(120, self.show_welcome)
        for var in (self.a, self.b):
            var.trace_add('write', lambda *_: self.schedule())
        self.compute()
        self.field_a.entry.focus_set()
        self.field_a.entry.icursor('end')

    def _style_scrollbars(self):
        """Slim navy scrollbars: the native ones are white and glare on the dark window."""
        style = ttk.Style(self)
        style.theme_use('clam')            # the one built-in theme whose colours can be set everywhere
        for orient in ('Vertical', 'Horizontal'):
            name = f'Dark.{orient}.TScrollbar'
            style.configure(name, troughcolor=CARD, background=THUMB, bordercolor=CARD, lightcolor=THUMB,
                            darkcolor=THUMB, arrowcolor=TEXT2, gripcount=0, arrowsize=10)
            style.map(name, background=[('active', THUMB_EDGE)])

    def _wordmark(self, parent, size=None):
        """The name as it reads aloud, "GF 2 to the m": GF2 with a raised italic m."""
        box = tk.Frame(parent, bg=parent.cget('bg'))
        family, size = self.f['app'][0], size or self.f['app'][1]
        tk.Label(box, text='GF2', font=(family, size, 'bold'), fg=TEXT, bg=parent.cget('bg'), padx=0, bd=0,
                 highlightthickness=0).pack(side='left', anchor='s')
        tk.Label(box, text='m', font=(family, round(size * 0.62), 'bold', 'italic'), fg=TEXT,
                 bg=parent.cget('bg'), padx=0, bd=0, highlightthickness=0).pack(side='left', anchor='n', padx=(1, 0))
        return box

    def _logo(self, parent, size=13):
        """The GF2M mark: four rounded tiles, one per operation colour, like the bits of a field element."""
        gap = round(size * 0.3)
        c = tk.Canvas(parent, width=2 * size + gap, height=2 * size + gap, bg=parent.cget('bg'),
                      highlightthickness=0, bd=0)
        for i, color in enumerate(LOGO):
            x, y = (i % 2) * (size + gap), (i // 2) * (size + gap)
            round_rect(c, x, y, x + size, y + size, max(3, size * 0.3), fill=color)
        return c

    def label(self, parent, text='', font='body', fg=TEXT, **kw):
        for key, value in (('padx', 0), ('bd', 0), ('highlightthickness', 0)):
            kw.setdefault(key, value)   # no hidden padding, so text edges line up with the controls
        return tk.Label(parent, text=text, font=self.f[font], bg=parent.cget('bg'), fg=fg, **kw)

    # ---- layout ------------------------------------------------------------
    def _build(self):
        page = tk.Frame(self, bg=WINDOW, padx=28, pady=20)
        page.pack(fill='both', expand=True)

        bar = tk.Frame(page, bg=WINDOW)
        bar.pack(fill='x', pady=(0, 18))
        self._logo(bar).pack(side='left', padx=(0, 10))
        self._wordmark(bar).pack(side='left')
        self.modulus_label = self.label(bar, '', 'subtitle', TEXT2)
        self.modulus_label.pack(side='left', padx=(14, 0), pady=(4, 0))
        self.about_pill = Pill(bar, 'About', self.show_welcome, self.f['small'], bg=WINDOW)
        self.about_pill.pack(side='right', padx=(22, 0))
        self.format_seg = Segmented(bar, [('Hexadecimal', 'Hex'), ('Binary', 'Binary')], self.set_mode,
                                    self.f['seg'], bg=WINDOW, width=170)
        self.format_seg.pack(side='right')
        self.label(bar, 'Format', 'small', TEXT2).pack(side='right', padx=(26, 10))
        self.field_seg = Segmented(bar, [(m, str(m)) for m in range(2, 9)], self.set_field,
                                   self.f['seg'], bg=WINDOW, width=290)
        self.field_seg.pack(side='right')
        self.label(bar, 'Field  m =', 'small', TEXT2).pack(side='right', padx=(0, 10))

        body = tk.Frame(page, bg=WINDOW)
        body.pack(fill='both', expand=True)
        body.grid_columnconfigure(0, minsize=470, weight=0)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = tk.Frame(body, bg=WINDOW, width=470)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 20))
        right = tk.Frame(body, bg=WINDOW)
        right.grid(row=0, column=1, sticky='nsew')
        self._build_calculation(left)
        self._build_result(left)
        self._build_examples(left)
        self._build_steps(right)

        self.field_seg.set(self.m)
        self.format_seg.set(self.mode)
        self.op_seg.set(self.op)
        self.view_seg.set('steps')

    def _build_calculation(self, parent):
        card = Card(parent)
        card.pack(fill='x')
        c = card.inner
        self.op_seg = Segmented(c, [(k, lab) for k, lab, _ in OPERATIONS], self.set_operation,
                                self.f['seg_op'], height=38, colors=OP_COLORS)
        self.op_seg.pack(fill='x')
        self.op_caption = self.label(c, '', 'body', TEXT2, anchor='w')
        self.op_caption.pack(fill='x', pady=(8, 0))
        tk.Frame(c, bg=HAIR, height=1).pack(fill='x', pady=(14, 12))
        self.row_a, self.field_a, self.hint_a, self.note_a, _ = self._operand(c, 'A', self.a)
        self.row_b, self.field_b, self.hint_b, self.note_b, head_b = self._operand(c, 'B', self.b)
        swap = self.swap_label = self.label(head_b, 'Swap A and B', 'small', ACCENT, cursor='hand2', takefocus=1)
        swap.pack(side='right', padx=(0, 14))
        # keyboard focus shows as an underline, like a native text link (no square box)
        swap.bind('<FocusIn>', lambda e: swap.config(font=self.f['small'] + ('underline',)))
        swap.bind('<FocusOut>', lambda e: swap.config(font=self.f['small']))
        for seq in ('<Button-1>', '<space>', '<Return>'):
            swap.bind(seq, lambda e: self.swap())
        for key, op in (('<plus>', 'add'), ('<minus>', 'subtract'), ('<asterisk>', 'multiply'),
                        ('<slash>', 'divide')):
            self.field_a.entry.bind(key, lambda e, op=op: self._operator_key(op))

    def _operand(self, parent, name, var):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill='x', pady=(0, 10 if name == 'A' else 0))
        head = tk.Frame(row, bg=CARD)
        head.pack(fill='x')
        name_label = self.label(head, name, 'label')
        name_label.pack(side='left')
        hint = self.label(head, '', 'small', TEXT2)
        hint.pack(side='right')
        field = InputField(row, var, self.f['entry'])
        field.pack(fill='x', pady=(6, 0))
        # A's note reserves two lines (a long "mod p" polynomial); B's one, so the card has no dead space
        note = self.label(row, '', 'small', TEXT2, anchor='nw', justify='left', height=2 if name == 'A' else 1)
        note.pack(fill='x', pady=(5, 0))
        wrap_to_width(note)
        if name == 'B':
            self.b_name = name_label
        return row, field, hint, note, head

    def _build_result(self, parent):
        card = self.result_card = Card(parent)
        card.pack(fill='x', pady=(16, 0))
        c = card.inner
        self.expr_label = self.label(c, '', 'expr', TEXT2, anchor='w')
        self.expr_label.pack(fill='x')
        row = tk.Frame(c, bg=CARD)
        row.pack(fill='x')
        self.answer_label = self.label(row, '', 'answer', ACCENT, anchor='w')
        self.answer_label.pack(side='left', fill='x', expand=True)
        self.copy_pill = Pill(row, 'Copy', self.copy_result, self.f['small'], bg=CARD, widest='Copied ✓')
        self.copy_pill.pack(side='right')
        self._copy_reset = None
        self.answer_note = self.label(c, '', 'body', TEXT2, anchor='w', justify='left')
        self.answer_note.pack(fill='x')
        wrap_to_width(self.answer_note)

    def _build_examples(self, parent):
        box = tk.Frame(parent, bg=WINDOW)
        box.pack(fill='x', pady=(18, 0))
        self.label(box, 'Try an example', 'small', TEXT2, anchor='w').pack(fill='x', pady=(0, 8))
        row = tk.Frame(box, bg=WINDOW)
        row.pack(fill='x')
        for text, op, a, b in EXAMPLES:
            Pill(row, text, lambda op=op, a=a, b=b: self.load_example(op, a, b), self.f['small'],
                 dot=OP_COLORS[op]).pack(
                side='left', padx=(0, 8))

    def _build_steps(self, parent):
        card = Card(parent, pad=22, fill=True)
        card.pack(fill='both', expand=True)
        c = card.inner
        head = tk.Frame(c, bg=CARD)
        head.pack(fill='x')
        self.view_seg = Segmented(head, [('steps', 'Steps'), ('tutor', 'Ask Galois')], self.show_view,
                                  self.f['seg'], height=32, width=230)
        self.view_seg.pack(side='left')
        self.steps_title = self.label(head, '', 'body', TEXT2)
        self.steps_title.pack(side='left', padx=(14, 0))
        self.replay_pill = Pill(head, '▶ Replay', self.replay_or_skip, self.f['small'], bg=CARD, widest='▶ Replay')
        self._anim, self._events = None, []
        frame = self.steps_view = tk.Frame(c, bg=CARD)
        frame.pack(fill='both', expand=True, pady=(12, 0))
        self.tutor_view = tk.Frame(c, bg=CARD)
        self._build_tutor(self.tutor_view)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        ys = ttk.Scrollbar(frame, style='Dark.Vertical.TScrollbar')
        xs = ttk.Scrollbar(frame, orient='horizontal', style='Dark.Horizontal.TScrollbar')
        t = self.work = tk.Text(frame, wrap='none', width=40, height=10, bg=CARD, fg=TEXT, relief='flat', bd=0,
                                highlightthickness=0, padx=0, pady=0, cursor='arrow', insertwidth=0,
                                selectbackground=ACCENT_SOFT, selectforeground=TEXT, font=self.f['prose'],
                                yscrollcommand=autohide(ys, row=0, column=1, sticky='ns'),
                                xscrollcommand=autohide(xs, row=1, column=0, sticky='ew'))
        t.grid(row=0, column=0, sticky='nsew')
        ys.config(command=t.yview)
        xs.config(command=t.xview)
        hang = tkfont.Font(self, font=self.f['step']).measure('Step 0   ')
        t.tag_config('stepno', font=self.f['step'], foreground=TEXT2, wrap='word', lmargin2=hang, spacing1=2)
        t.tag_config('title', font=self.f['step'], foreground=TEXT, wrap='word', lmargin2=hang, spacing1=2)
        t.tag_config('desc', font=self.f['prose'], foreground=TEXT2, wrap='word', spacing1=3, spacing3=8)
        t.tag_config('note', font=self.f['prose'], foreground=TEXT, wrap='word', spacing1=2, spacing3=2)
        t.tag_config('prose', font=self.f['prose'], foreground=TEXT2, background=CODE_BG, lmargin1=14,
                     lmargin2=14, lmargincolor=CODE_BG, wrap='word', spacing1=2, spacing3=4)
        block = dict(background=CODE_BG, lmargin1=14, lmargincolor=CODE_BG, spacing1=1, spacing3=1)
        t.tag_config('code', font=self.f['code'], foreground=TEXT, **block)
        t.tag_config('code_dim', font=self.f['code'], foreground=TEXT2, **block)
        t.tag_config('code_b', font=self.f['code_b'], foreground=TEXT, **block)
        t.tag_config('code_out', font=self.f['code_b'], foreground=ACCENT, **block)
        t.tag_config('th', font=self.f['code_b'], foreground=TEXT, **block)
        t.tag_config('pad', font=(self.mono, 4), background=CODE_BG, lmargincolor=CODE_BG)
        t.tag_config('rule', font=(self.mono, 1), background=CODE_RULE, lmargin1=14, lmargincolor=CODE_BG)
        t.tag_config('gap', font=(self.mono, 9))
        t.tag_config('empty', font=self.f['prose'], foreground=TEXT2, spacing1=4)
        # hovering a bit lights up its whole column (one power of x) through the block
        t.tag_config('colhl', background=THUMB, foreground=TEXT)
        t.bind('<Motion>', self._hover_bits)
        t.bind('<Leave>', lambda e: self._clear_bit_hover())
        self.bit_tip = tk.Label(t, font=self.f['code_b'], bg=ACCENT, fg=INK, padx=6, pady=1, bd=0)
        # reduction: the leading 1 about to be cancelled lights up, then stays struck through
        t.tag_config('lead', background=ACCENT, foreground=INK)
        t.tag_config('cancelled', overstrike=True, foreground=TEXT3)
        self._shown_lines = None

    # ---- welcome -----------------------------------------------------------
    SETTINGS = os.path.join(os.path.expanduser('~'), '.gf2m.json')
    AUDIENCE = [  # who it is for: colour, title, one line
        (OP_COLORS['add'], 'Students', 'Check homework and see every step worked out: the XOR columns, '
                                       'the reduction and the Euclidean table.'),
        (OP_COLORS['multiply'], 'Instructors', 'Demo on a projector: one colour per operation, and the '
                                               'working plays out step by step as you explain it.'),
        (OP_COLORS['divide'], 'Anyone curious about AES', '57 × 83 = C1 and 53⁻¹ = CA are the exact byte '
                                                          'arithmetic inside the AES cipher, in GF(2⁸).'),
    ]
    HOW = [
        (OP_COLORS['subtract'], 'Pick a field and a format', 'm = 2 … 8 at the top, then Hex or Binary.'),
        (OP_COLORS['inverse'], 'Pick an operation', '+  −  ×  ÷  A⁻¹  or  mod p.'),
        (OP_COLORS['reduce'], 'Type A and B', 'Or click an example. The answer and the steps update as you type.'),
    ]

    def _settings(self):
        try:
            with open(self.SETTINGS, encoding='utf-8') as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_settings(self, **changes):
        data = self._settings()
        data.update(changes)
        try:
            with open(self.SETTINGS, 'w', encoding='utf-8') as f:
                json.dump(data, f)
        except OSError:
            pass                              # a read-only home folder only costs the remembered choice

    def _welcome_at_startup(self):
        if os.environ.get('GF2M_WELCOME') == '0':   # scripted screenshots and recordings
            return False
        data = self._settings()
        return not data.get('welcome_seen') or data.get('welcome_always', False)

    def show_welcome(self):
        """A full-window introduction: what GF2ᵐ does, who it is for and how to start."""
        if self.welcome is not None:
            return
        ov = self.welcome = tk.Frame(self, bg=WINDOW)
        ov.place(x=0, y=0, relwidth=1, relheight=1)
        ov.bind('<Button-1>', lambda e: self.close_welcome())
        card = Card(ov, pad=34)
        card.set_accent(ACCENT)
        card.place(relx=0.5, rely=0.5, anchor='center', width=900)
        c = card.inner
        sans = self.f['body'][0]

        head = tk.Frame(c, bg=CARD)
        head.pack(fill='x')
        self._logo(head, size=22).pack(side='left', padx=(0, 16))
        self._wordmark(head, size=30).pack(side='left')
        self.label(c, 'Polynomial arithmetic in GF(2ᵐ), for m = 2 … 8, with every step shown.', 'expr', TEXT2,
                   anchor='w').pack(fill='x', pady=(12, 0))
        intro = self.label(c, 'GF2ᵐ adds, subtracts, multiplies, divides, inverts and reduces polynomials over '
                              'GF(2), the arithmetic behind AES. Every answer comes with its full working: the '
                              'XOR columns, the long-division reduction and the extended Euclidean table.',
                           'body', TEXT, anchor='w', justify='left')
        intro.pack(fill='x', pady=(14, 0))
        wrap_to_width(intro)

        self.label(c, 'WHO IT’S FOR', 'label', ACCENT, anchor='w').pack(fill='x', pady=(24, 10))
        row = tk.Frame(c, bg=CARD)
        row.pack(fill='x')
        for i, (color, title, text) in enumerate(self.AUDIENCE):
            row.grid_columnconfigure(i, weight=1, uniform='aud')
            tile = tk.Frame(row, bg=FIELD, padx=16, pady=14)
            tile.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 12, 0))
            tk.Frame(tile, bg=color, height=4).pack(fill='x', pady=(0, 10))
            tk.Label(tile, text=title, font=(sans, 14, 'bold'), fg=color, bg=FIELD, anchor='w').pack(fill='x')
            desc = tk.Label(tile, text=text, font=self.f['small'], fg=TEXT2, bg=FIELD, anchor='nw',
                            justify='left', height=3)
            desc.pack(fill='x', pady=(6, 0))
            wrap_to_width(desc)

        self.label(c, 'HOW IT WORKS', 'label', ACCENT, anchor='w').pack(fill='x', pady=(24, 10))
        row = tk.Frame(c, bg=CARD)
        row.pack(fill='x')
        for i, (color, title, text) in enumerate(self.HOW):
            row.grid_columnconfigure(i, weight=1, uniform='how')
            step = tk.Frame(row, bg=CARD)
            step.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 12, 0))
            badge = tk.Canvas(step, width=30, height=30, bg=CARD, highlightthickness=0, bd=0)
            badge.create_oval(1, 1, 29, 29, fill=color, outline='')
            badge.create_text(15, 15, text=str(i + 1), font=(sans, 13, 'bold'), fill=INK)
            badge.pack(side='left', anchor='n', padx=(0, 10))
            words = tk.Frame(step, bg=CARD)
            words.pack(side='left', fill='x', expand=True, anchor='n', pady=(4, 0))
            tk.Label(words, text=title, font=self.f['step'], fg=TEXT, bg=CARD, anchor='w').pack(fill='x')
            d = tk.Label(words, text=text, font=self.f['small'], fg=TEXT2, bg=CARD, anchor='w', justify='left')
            d.pack(fill='x')
            wrap_to_width(d)

        galois = tk.Frame(c, bg=FIELD, padx=16, pady=12)
        galois.pack(fill='x', pady=(24, 0))
        tk.Label(galois, text='Stuck?', font=self.f['step'], fg=ACCENT, bg=FIELD).pack(side='left')
        tk.Label(galois, text='  Open Ask Galois, the built-in tutor: it explains the result, teaches each '
                              'operation step by step and quizzes you.', font=self.f['small'], fg=TEXT2,
                 bg=FIELD, anchor='w').pack(side='left', fill='x')

        foot = tk.Frame(c, bg=CARD)
        foot.pack(fill='x', pady=(24, 0))
        self._welcome_always = tk.BooleanVar(value=bool(self._settings().get('welcome_always', False)))
        Check(foot, 'Show this every time GF2ᵐ starts', self._welcome_always, self.f['small']).pack(side='left')
        start = Pill(foot, 'Get started  →', self.close_welcome, (sans, 14, 'bold'), bg=CARD, filled=ACCENT, pad=48)
        start.pack(side='right')
        self.bind('<Escape>', lambda e: self.close_welcome(), add='+')
        self.bind('<Return>', self._welcome_return, add='+')
        ov.lift()
        start.focus_set()

    def _welcome_return(self, e):
        if self.welcome is not None and e.widget is not self.chat_field.entry:
            self.close_welcome()

    def close_welcome(self):
        if self.welcome is None:
            return
        self._save_settings(welcome_seen=True, welcome_always=bool(self._welcome_always.get()))
        self.welcome.destroy()
        self.welcome = None
        self.field_a.entry.focus_set()

    # ---- tutor -------------------------------------------------------------
    def _build_tutor(self, c):
        """The Ask Galois tab: a chat log, one-click prompts and a message field."""
        log = tk.Frame(c, bg=CARD)
        log.pack(fill='both', expand=True)
        log.grid_rowconfigure(0, weight=1)
        log.grid_columnconfigure(0, weight=1)
        ys = ttk.Scrollbar(log, style='Dark.Vertical.TScrollbar')
        t = self.chat = tk.Text(log, wrap='word', width=40, height=10, bg=CARD, fg=TEXT, relief='flat', bd=0,
                                highlightthickness=0, padx=0, pady=0, cursor='arrow', insertwidth=0,
                                selectbackground=ACCENT_SOFT, selectforeground=TEXT, font=self.f['prose'],
                                yscrollcommand=autohide(ys, row=0, column=1, sticky='ns'))
        t.grid(row=0, column=0, sticky='nsew')
        ys.config(command=t.yview)
        t.tag_config('who_you', font=self.f['step'], foreground=TEXT2, spacing1=10)
        t.tag_config('who_tutor', font=self.f['step'], foreground=ACCENT, spacing1=10)
        t.tag_config('msg', font=self.f['prose'], foreground=TEXT, spacing1=2, spacing3=2)
        t.tag_config('msg_you', font=self.f['prose'], foreground=TEXT2, spacing1=2, spacing3=2)
        t.tag_config('bold', font=self.f['step'])
        t.tag_config('icode', font=self.f['code'], background=CODE_BG)
        t.tag_config('cblock', font=self.f['code'], foreground=TEXT, background=CODE_BG, lmargin1=14,
                     lmargincolor=CODE_BG, wrap='none', spacing1=1, spacing3=1)
        t.tag_config('cpad', font=(self.mono, 4), background=CODE_BG, lmargincolor=CODE_BG)
        t.tag_config('error', font=self.f['prose'], foreground=ERROR, spacing1=2, spacing3=2)
        t.tag_config('hint', font=self.f['prose'], foreground=TEXT2, spacing1=2, spacing3=6)

        self.tutor_status = self.label(c, '', 'small', TEXT2, anchor='w')
        self.tutor_status.pack(fill='x', pady=(6, 0))
        chips = tk.Frame(c, bg=CARD)
        chips.pack(fill='x', pady=(6, 8))
        self.tutor_pills = []
        for text, message in TUTOR_PROMPTS:
            pill = Pill(chips, text, lambda m=message: self.tutor_send(m), self.f['small'], bg=CARD)
            pill.pack(side='left', padx=(0, 8))
            self.tutor_pills.append(pill)
        Pill(chips, 'New chat', self.tutor_reset, self.f['small'], bg=CARD).pack(side='right')

        row = tk.Frame(c, bg=CARD)
        row.pack(fill='x')
        self.chat_var = tk.StringVar()
        self.chat_field = InputField(row, self.chat_var, self.f['body'], height=40)
        self.chat_field.pack(side='left', fill='x', expand=True)
        Pill(row, 'Send', lambda: self.tutor_send(self.chat_var.get()), self.f['small'], bg=CARD).pack(
            side='left', padx=(8, 0))
        self.chat_field.entry.bind('<Return>', lambda e: self.tutor_send(self.chat_var.get()))
        self._tutor_intro()

    def _tutor_intro(self):
        if self.tutor.ready:
            self._chat_add('tutor', 'Hi, I’m Galois, named after Évariste Galois: the GF in GF(2ᵐ) stands for '
                                    '**Galois Field**. I can explain the calculation on the left, teach any '
                                    'operation one step at a time, or quiz you. Pick a button below or type a '
                                    'question, for example “how do I find the inverse of 53?”')
        else:
            self._chat_add('error', 'Galois needs a Gemini API key. Get a free one at aistudio.google.com, '
                                    'then either set the GEMINI_API_KEY environment variable or paste the key '
                                    'into a file named gemini_key.txt next to app.py, and restart GF2M.')
            self.chat_field.set_state('disabled')

    def show_view(self, view):
        if view == 'tutor':
            self.steps_view.pack_forget()
            self.steps_title.pack_forget()
            self.replay_pill.pack_forget()
            self.tutor_view.pack(fill='both', expand=True, pady=(12, 0))
            if self.tutor.ready:
                self.chat_field.entry.focus_set()
        else:
            self.tutor_view.pack_forget()
            self.steps_title.pack(side='left', padx=(14, 0))
            if self._shown_lines is not None:
                self.replay_pill.pack(side='right')
            self.steps_view.pack(fill='both', expand=True, pady=(12, 0))

    def calculator_state(self):
        """One line describing what the calculator shows, sent with each message to the tutor."""
        op = dict((k, c) for k, _, c in OPERATIONS)[self.op].split(':')[0]
        parts = [f'GF(2^{self.m}), {self.mode.lower()}, {op}', f'A = {self.a.get().strip() or "(empty)"}']
        if self.op not in UNARY:
            parts.append(f'B = {self.b.get().strip() or "(empty)"}')
        answer = self.answer_label.cget('text')
        if answer in ('', '—'):
            errors = [n.cget('text') for n in (self.note_a, self.note_b) if n.cget('fg') == ERROR]
            parts.append('no result; error: ' + ' '.join(errors) if errors else 'no result')
        else:
            parts.append(f'result = {answer}')
        return ', '.join(parts)

    def tutor_send(self, text):
        text = text.strip()
        if not text or self.tutor_busy or not self.tutor.ready:
            return 'break'
        self.view_seg.set('tutor')
        self.show_view('tutor')
        self.chat_var.set('')
        self._chat_add('you', text)
        self._set_busy(True)
        state = self.calculator_state()
        threading.Thread(target=self._tutor_worker, args=(text, state), daemon=True).start()
        return 'break'

    def _tutor_worker(self, text, state):
        """Runs off the Tk thread: network calls must not freeze the window."""
        cheers = []
        try:
            reply, kind = self.tutor.ask(text, state, show=self._show_from_thread,
                                         celebrate=lambda: cheers.append(True)), 'tutor'
        except tutor.TutorError as e:
            reply, kind = str(e), 'error'
        except Exception as e:   # never leave the panel stuck on "thinking"
            reply, kind = f'Something went wrong: {e}', 'error'
        self.ui_queue.put(lambda: (self._chat_add(kind, reply), self._set_busy(False),
                                   cheers and kind == 'tutor' and self.confetti()))

    def _show_from_thread(self, op, m, a, b, fmt):
        done = threading.Event()
        self.ui_queue.put(lambda: (self.show_calculation(op, m, a, b, fmt), done.set()))
        done.wait(5)

    def _poll_ui_queue(self):
        try:
            while True:
                self.ui_queue.get_nowait()()
        except queue.Empty:
            pass
        self._poll_id = self.after(50, self._poll_ui_queue)

    def destroy(self):
        for job in self.tk.call('after', 'info'):   # animations and fades still scheduled
            self.tk.call('after', 'cancel', job)     # Tk itself removes their commands below
        super().destroy()

    def show_calculation(self, op, m, a, b, fmt):
        """Load a calculation the tutor asked for into the calculator."""
        mode = 'Binary' if fmt == 'binary' else 'Hexadecimal'
        if mode != self.mode:
            self.set_mode(mode)
        self.m, self.op = m, op
        self.field_seg.set(m)
        self.op_seg.set(op)
        self.a.set(self.fmt(a))
        if b is not None:
            self.b.set(self.fmt(b))
        self.compute()

    def tutor_reset(self):
        if self.tutor_busy:
            return
        self.tutor.reset()
        self.chat.config(state='normal')
        self.chat.delete('1.0', 'end')
        self.chat.config(state='disabled')
        self._tutor_intro()

    def _set_busy(self, busy):
        self.tutor_busy = busy
        self.tutor_status.config(text='Galois is thinking…' if busy else '')

    def _chat_add(self, kind, text):
        t = self.chat
        t.config(state='normal')
        if kind == 'you':
            t.insert('end', 'You\n', 'who_you')
            t.insert('end', text + '\n', 'msg_you')
        elif kind == 'error':
            t.insert('end', 'Galois\n', 'who_tutor')
            t.insert('end', text + '\n', 'error')
        else:
            t.insert('end', 'Galois\n', 'who_tutor')
            self._insert_markdown(text)
        t.config(state='disabled')
        t.see('end')

    def _insert_markdown(self, text):
        """The small subset of Markdown the tutor uses: ``` blocks, **bold**, `code`, - bullets."""
        t = self.chat
        for i, chunk in enumerate(re.split(r'```[a-zA-Z]*\n?', text)):
            if i % 2:                                     # inside a fenced block: keep columns exact
                t.insert('end', '\n', 'cpad')
                for line in chunk.rstrip('\n').split('\n'):
                    t.insert('end', line + '\n', 'cblock')
                t.insert('end', '\n', 'cpad')
                continue
            chunk = re.sub(r'\$+([^$]*)\$+', lambda g: self._unlatex(g.group(1)), chunk)
            in_code = False
            for line in chunk.strip('\n').split('\n'):
                # unfenced bit columns: an indented line, or an "xor ..."/"= ..." row of bits
                code = bool(re.match(r'( {4}|\t)\S', line) or
                            (re.match(r'(xor|=|⊕|\+)\s', line) and re.search(r'[01]{3,}', line)))
                if code != in_code:
                    t.insert('end', '\n', 'cpad')
                    in_code = code
                if code:
                    t.insert('end', line + '\n', 'cblock')
                    continue
                line = re.sub(r'^(\s*)[-*] ', r'\1• ', line)
                for j, piece in enumerate(re.split(r'(\*\*[^*]+\*\*|`[^`]+`)', line)):
                    if j % 2 == 0:
                        t.insert('end', pretty(piece), 'msg')
                    elif piece.startswith('**'):
                        t.insert('end', pretty(piece[2:-2]), ('msg', 'bold'))
                    else:
                        t.insert('end', piece[1:-1], ('msg', 'icode'))
                t.insert('end', '\n', 'msg')
            if in_code:
                t.insert('end', '\n', 'cpad')

    @staticmethod
    def _unlatex(s):
        for k in sorted(LATEX, key=len, reverse=True):
            s = s.replace(k, LATEX[k])
        return re.sub(r'  +', ' ', s.replace('\\', ''))

    # ---- actions -----------------------------------------------------------
    def schedule(self):
        self._typed = True                    # the inputs changed: wait for a pause before animating
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(40, self.compute)

    def set_field(self, m):
        self.m = m
        self.compute()

    def set_operation(self, op):
        self.op = op
        self.compute()

    def set_mode(self, mode):
        """Rewrite A and B in the new format so the inputs stay the same polynomials."""
        old, self.mode = self.mode, mode
        for var in (self.a, self.b):
            try:
                var.set(self.fmt(parse_input(var.get(), old)))
            except ValueError:
                pass
        self.format_seg.set(mode)
        self.compute()

    def fmt(self, value):
        if self.mode != 'Binary':
            return f'{value:X}'
        width = self.m if value <= (1 << self.m) - 1 else 0   # field elements show all m bits
        return format(value, f'0{width}b')

    def _operator_key(self, op):
        self.op_seg.choose(op)
        self.field_b.entry.focus_set()
        self.field_b.entry.select_range(0, 'end')
        return 'break'

    def swap(self):
        if self.op in UNARY:          # B isn't used, so there is nothing to swap with
            return
        a, b = self.a.get(), self.b.get()
        self.a.set(b)
        self.b.set(a)

    def _fade_in_answer(self, color):
        """A new answer (or a new operation colour) fades up from the card instead of snapping in."""
        shown = (self.answer_label.cget('text'), color)
        if shown == getattr(self, '_answer_shown', None):
            return
        self._answer_shown = shown
        if not hasattr(self, '_answer_tween'):
            self._answer_tween = Tween(self.answer_label)
        self._answer_tween.run(280, lambda t: self.answer_label.config(fg=mix(CARD, color, t)))

    def copy_result(self):
        """Put the answer on the clipboard exactly as shown (hex or binary), and say so on the button."""
        answer = self.answer_label.cget('text')
        if answer in ('', '—'):
            return
        self.clipboard_clear()
        self.clipboard_append(answer)
        self.update_idletasks()
        self.copy_pill.set_text('Copied ✓')
        if self._copy_reset:
            self.after_cancel(self._copy_reset)
        self._copy_reset = self.after(1400, lambda: self.copy_pill.set_text('Copy'))

    def load_example(self, op, a, b):
        if self.mode != 'Hexadecimal':
            self.set_mode('Hexadecimal')   # rewrites B too, so an operand the example leaves alone stays valid
        self.m, self.op = 8, op
        self.field_seg.set(8)
        self.op_seg.set(op)
        self.a.set(a)
        if b is not None:
            self.b.set(b)
        self.compute()

    # ---- calculation -------------------------------------------------------
    def read_operand(self, text, name, field, any_degree):
        """Return (value, error). Messages say what is wrong and how to fix it."""
        s = text.strip().replace(' ', '').replace('_', '')
        if not s:
            return None, f'Enter a value for {name}.'
        binary = self.mode == 'Binary'
        digits = '01' if binary else '0123456789abcdefABCDEF'
        body = s[2:] if s[:2].lower() == ('0b' if binary else '0x') else s
        bad = next((c for c in body if c not in digits), None)
        if bad is not None or not body:
            allowed = 'only 0 and 1' if binary else '0–9 and A–F'
            shown = f'“{bad}” isn’t' if bad is not None else 'That isn’t'
            return None, f'{shown} a {"binary" if binary else "hex"} digit. Use {allowed}.'
        value = parse_input(s, self.mode)
        if not any_degree and value > field.max_value:
            return None, (f'Too large for GF(2{sup(field.m)}): {name} must fit in {field.m} bits, at most '
                          f'{self.fmt(field.max_value)}. To reduce a longer polynomial, choose “mod p”.')
        return value, None

    def hint_for(self, name, field):
        if name == 'A' and self.op == 'reduce':
            return 'any length'
        if self.mode == 'Binary':
            return f'binary, up to {field.m} bits'
        return f'hex, 0 to {field.max_value:X}'

    def compute(self):
        self._pending = None
        typed, self._typed = getattr(self, '_typed', False), False
        f = Field(self.m)
        op, unary = self.op, self.op in UNARY
        color = OP_COLORS[op]
        self.op_caption.config(text=CAPTION[op])
        self.work.tag_config('stepno', foreground=color)
        self.work.tag_config('code_out', foreground=color)
        self.work.tag_config('lead', background=color)
        self.modulus_label.config(text=f'GF(2{sup(f.m)})   ·   p(x) = {pretty(polynomial(f.modulus))}')

        a, err_a = self.read_operand(self.a.get(), 'A', f, any_degree=(op == 'reduce'))
        b, err_b = (None, None) if unary else self.read_operand(self.b.get(), 'B', f, False)
        if err_a is None and op == 'inverse' and a == 0:
            err_a = '0 has no inverse: no value t gives t × 0 = 1. Enter a nonzero A.'
        if err_b is None and op == 'divide' and b == 0:
            err_b = 'You can’t divide by 0, because 0 has no inverse. Enter a nonzero B.'

        self._show_operand(self.field_a, self.hint_a, self.note_a, a, err_a, self.hint_for('A', f))
        if unary:
            self.field_b.set_state('disabled')
            self.hint_b.config(text='')
            self.note_b.config(text=f'B isn’t used by {dict((k, l) for k, l, _ in OPERATIONS)[op]}.', fg=TEXT3)
            self.b_name.config(fg=TEXT3)
            self.swap_label.config(fg=TEXT3, cursor='', takefocus=0)
        else:
            self.b_name.config(fg=TEXT)
            self.swap_label.config(fg=ACCENT, cursor='hand2', takefocus=1)
            self._show_operand(self.field_b, self.hint_b, self.note_b, b, err_b, self.hint_for('B', f))

        if err_a or err_b:
            self.expr_label.config(text='Result')
            self.answer_label.config(text='—', fg=TEXT3)
            self.result_card.set_accent(None)
            self.copy_pill.pack_forget()
            self.answer_note.config(text='Fix the highlighted input to see the answer.', fg=TEXT2)
            self.steps_title.config(text='')
            self._render_steps(None)
            return

        result, lines = f.steps(op, a, b)
        expr = self.describe(op, a, b)
        self.expr_label.config(text=f'{expr} =')
        self.result_card.set_accent(color)
        if not self.copy_pill.winfo_ismapped():
            self.copy_pill.pack(side='right')
        if self.mode == 'Binary':
            self.answer_label.config(text=format(result, f'0{f.m}b'), fg=color)
            other = f'Hex 0x{result:X}'
        else:
            self.answer_label.config(text=f'{result:X}', fg=color)
            other = f'Binary {format(result, f"0{f.m}b")}'
        self.answer_note.config(text=f'{other}   ·   {pretty(polynomial(result))}', fg=TEXT2)
        self._fade_in_answer(color)
        self.steps_title.config(text=f'{expr} in GF(2{sup(f.m)})')
        self._render_steps(lines, typed)

    def _show_operand(self, field, hint, note, value, error, hint_text):
        hint.config(text=hint_text)
        if error:
            field.set_state('error')
            note.config(text=error, fg=ERROR)
        else:
            field.set_state('normal')
            note.config(text=pretty(polynomial(value)), fg=TEXT2)

    def describe(self, op, a, b):
        if op == 'inverse':
            return f'{self.fmt(a)}⁻¹'
        if op == 'reduce':
            return f'{self.fmt(a)} mod p(x)'
        return f'{self.fmt(a)} {SYMBOL[op]} {self.fmt(b)}'

    # ---- steps panel -------------------------------------------------------
    SKIP = ('Field:', 'Modulus:', 'A = ', 'B = ', 'Result:', 'Binary:', 'Hexadecimal:')
    PROSE = ('Row i', 'r reached', 'B = 0', 'B⁻¹ = 0', 'Degree', 'The value is', '(Degree')

    # Pace of the animated working, in milliseconds after each kind of row.
    PACE = {'step': 320, 'row': 170, 'sum': 260, 'xor': 480, 'cancel': 300, 'prose': 140, 'note': 220, 'end': 160}

    TYPING_PAUSE = 550                        # ms of no typing before the working animates

    def _render_steps(self, lines, typed=False):
        """Show the working. A new result plays out row by row; the same result is not replayed.
        While the user is typing, the animation waits for a pause, so it plays once, for the final value."""
        if getattr(self, '_typing_job', None):
            self.after_cancel(self._typing_job)
            self._typing_job = None
        if lines is not None and lines == getattr(self, '_shown_lines', None):
            return
        if typed and lines is not None:
            self._typing_job = self.after(self.TYPING_PAUSE, lambda: self._render_steps(lines))
            return
        self._shown_lines = lines
        self._play(lines, animate=lines is not None)

    def _hover_bits(self, e):
        """Over a bit in the working: light up that column in every row of the block and name its power of x."""
        t = self.work
        line, col = map(int, t.index(f'@{e.x},{e.y}').split('.'))
        run = self._bit_run(line)
        if not run or not run[0] <= col < run[1] or t.bbox(f'{line}.{col}') is None:
            return self._clear_bit_hover()
        if getattr(self, '_hovered', None) == (line, col):
            return
        self._clear_bit_hover()
        self._hovered = (line, col)
        bottom = line
        for step in (-1, 1):                  # walk up and down while the rows share the same columns
            ln = line if step == 1 else line - 1
            while self._bit_run(ln) == run:
                t.tag_add('colhl', f'{ln}.{col}')
                if step == 1:
                    bottom = ln
                ln += step
        power = run[1] - 1 - col
        self.bit_tip.config(text={0: '1', 1: 'x'}.get(power, 'x' + sup(power)) + f'  ·  bit {power}',
                            bg=OP_COLORS[self.op])
        box = t.bbox(f'{bottom}.{col}') or t.bbox(f'{line}.{col}')
        x, y, w, h = box                      # just under the column, so no bit is hidden
        self.bit_tip.place(x=x + w / 2, y=y + h + 6, anchor='n')

    def _bit_run(self, line):
        """(start, end) columns of the bit string in a working row, or None if the row has none."""
        t = self.work
        if line < 1 or not set(t.tag_names(f'{line}.{LABEL}')) & {'code', 'code_dim', 'code_b', 'code_out'}:
            return None
        text = t.get(f'{line}.0', f'{line}.end')
        end = LABEL
        while end < len(text) and text[end] in '01':
            end += 1
        return (LABEL, end) if end - LABEL >= 2 and text[LABEL - 1] == ' ' else None

    def _clear_bit_hover(self):
        self.work.tag_remove('colhl', '1.0', 'end')
        self.bit_tip.place_forget()
        self._hovered = None

    def confetti(self):
        """A burst of confetti in the operation colours, just under the tutor's latest reply."""
        import random
        t = self.chat
        w = max(200, t.winfo_width() - 8)
        c = tk.Canvas(t, width=w, height=120, bg=CARD, highlightthickness=0, bd=0)
        self._bursts = getattr(self, '_bursts', 0) + 1
        mark = f'confetti{self._bursts}'      # each burst removes only its own strip
        t.config(state='normal')
        t.mark_set(mark, 'end-1c')
        t.mark_gravity(mark, 'left')
        t.window_create('end', window=c)
        t.insert('end', '\n')
        t.config(state='disabled')
        t.see('end')
        rng = random.Random()
        colors = list(OP_COLORS.values())
        bits = []
        for _ in range(70):
            size = rng.uniform(4, 8)
            item = c.create_rectangle(0, 0, size, size * rng.uniform(1, 1.8), fill=rng.choice(colors), outline='')
            bits.append([item, w / 2, 104.0, rng.uniform(-7, 7), rng.uniform(-11, -5)])

        def frame(n=0):
            if not c.winfo_exists():          # the chat was cleared mid-burst
                return
            for b in bits:
                item, x, y, vx, vy = b
                b[1], b[2], b[4] = x + vx, y + vy, vy + 0.55
                b[3] *= 0.98
                c.move(item, b[1] - x, b[2] - y)
            if n < 70:
                c.after(16, frame, n + 1)
            else:                             # done: take the confetti strip out of the chat again
                t.config(state='normal')
                t.delete(mark, f'{mark} + 2c')
                t.mark_unset(mark)
                t.config(state='disabled')
                c.destroy()
        for b in bits:
            c.move(b[0], b[1], b[2])
        frame()

    def replay_or_skip(self):
        if self._anim:
            self._finish_animation()
        elif self._shown_lines is not None:
            self._play(self._shown_lines, animate=True)

    def _play(self, lines, animate):
        t = self.work
        self._stop_animation()
        t.config(state='normal')
        t.delete('1.0', 'end')
        t.config(state='disabled')
        if lines is None:
            self._write([('The steps appear here once the inputs are valid.', 'empty')])
            self.replay_pill.pack_forget()
            return
        if not self.replay_pill.winfo_ismapped() and self.view_seg.value == 'steps':
            self.replay_pill.pack(side='right')
        self._events = self._script(lines)
        if animate:
            self.replay_pill.set_text('Skip »')
            self._advance()
        else:
            self._finish_animation()

    def _stop_animation(self):
        if self._anim:
            self.after_cancel(self._anim)
        self._anim = None

    def _finish_animation(self):
        """Write every remaining row at once (Skip, or a result shown without animation)."""
        self._stop_animation()
        while self._events:
            self._run_event(self._events.pop(0))
        self.replay_pill.set_text('▶ Replay')

    def _advance(self):
        self._anim = None
        if not self._events:
            self.replay_pill.set_text('▶ Replay')
            return
        event = self._events.pop(0)
        self._run_event(event)
        self.work.see('end')
        self._anim = self.after(event['delay'], self._advance)

    def _write(self, pieces):
        t = self.work
        t.config(state='normal')
        for text, tag in pieces:
            t.insert('end', text, tag)
        t.config(state='disabled')

    def _run_event(self, event):
        t = self.work
        if event.get('lead'):                 # light up the leading 1 that this p(x)·xᵏ row will cancel
            self._lead = []
        line = int(t.index('end-1c').split('.')[0])
        self._write(event['pieces'])
        if event.get('value'):                # a row whose leading 1 the next reduction step targets
            self._value_line = (line, event['value'])
        if event.get('lead') and self._value_line:
            for ln, text in (self._value_line, (line, event['lead'])):
                col = self._lead_col(text)
                if col is not None:
                    t.tag_add('lead', f'{ln}.{col}', f'{ln}.{col + 1}')
                    self._lead.append((ln, col))
        if event.get('cancel'):               # the XOR happened: those two 1s are now struck through
            for ln, col in getattr(self, '_lead', []):
                t.tag_remove('lead', f'{ln}.{col}', f'{ln}.{col + 1}')
                t.tag_add('cancelled', f'{ln}.{col}', f'{ln}.{col + 1}')
            self._lead = []

    @staticmethod
    def _lead_col(row):
        i = row.find('1', LABEL)
        return i if i >= 0 else None

    def _script(self, lines):
        """Turn the explanation into timed events: one per heading, row or remark."""
        pace, events, step = self.PACE, [], 0
        self._value_line, self._lead = None, []
        for entry in lines:
            if entry.startswith(self.SKIP):
                continue
            first, *rows = entry.split('\n')
            if not rows:                       # a one-line remark: a check, a quotient, a bridge
                events.append({'pieces': [(pretty(first) + '\n', 'note'), ('\n', 'gap')], 'delay': pace['note']})
                continue
            step += 1
            title, desc = self._split_title(first)
            head = [(f'Step {step}   ', 'stepno'), (pretty(title) + '\n', 'title')]
            head += [(pretty(desc) + '\n', 'desc')] if desc else [('\n', 'gap')]
            events.append({'pieces': head + [('\n', 'pad')], 'delay': pace['step']})
            reduction = any(r.startswith('xor') and 'p·' in r for r in rows)
            for i, row in enumerate(rows):
                if row.startswith(self.PROSE):
                    events.append({'pieces': [(pretty(row) + '\n', 'prose')], 'delay': pace['prose']})
                elif row.startswith('Step '):
                    events.append({'pieces': [(row + '\n', 'th'), ('\n', 'rule')], 'delay': pace['row']})
                elif not row.strip('- '):
                    continue
                elif row.startswith('='):
                    tag = 'code_out' if '   = 0x' in row else 'code_b'
                    event = {'pieces': [(row + '\n', tag)], 'delay': pace['cancel' if reduction else 'sum']}
                    if reduction:
                        event.update(value=row, cancel=True)
                    events.append(event)
                elif row.startswith('xor'):
                    event = {'pieces': [(row + '\n', 'code_dim')], 'delay': pace['xor']}
                    if 'p·' in row:
                        event['lead'] = row
                    events.append(event)
                elif '  1  (0x1)' in row:      # the Euclid row where the remainder reaches 1
                    events.append({'pieces': [(row + '\n', 'code_b')], 'delay': pace['row']})
                else:
                    event = {'pieces': [(row + '\n', 'code')], 'delay': pace['row']}
                    if reduction and i == 0:   # the value about to be reduced
                        event['value'] = row
                    events.append(event)
            events.append({'pieces': [('\n', 'pad'), ('\n', 'gap')], 'delay': pace['end']})
        return events

    @staticmethod
    def _split_title(line):
        """Split 'Title: detail' or 'Title. Detail' at whichever separator comes first."""
        cuts = [i for i in (line.find(': '), line.find('. ')) if i >= 0]
        if not cuts:
            return line.rstrip('.:'), ''
        i = min(cuts)
        return line[:i], line[i + 2:]


def main():
    if sys.platform == 'win32':  # crisp text on high-DPI laptops and projectors
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    App().mainloop()


if __name__ == '__main__':
    main()
