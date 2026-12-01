"""Drive the real GF2^m app through the narrated demo while macOS records the window.

Usage: GF2M_WELCOME=0 HOME=<scratch> python3 drive_demo2.py <project_dir> <work_dir>
Reads <work_dir>/narration.json and <work_dir>/voice/slots.json (seconds per narration beat).
Writes <work_dir>/raw.mov and <work_dir>/timeline.json (moves, clicks, captions and voice starts, in
seconds after the sync marker, positions in window points).
"""
import json, math, os, signal, subprocess, sys, time, types
import tkinter as tk

PROJECT, WORK = sys.argv[1], sys.argv[2]
sys.path.insert(0, PROJECT)
import app as A  # noqa: E402

BEATS = {b['id']: b for b in json.load(open(os.path.join(WORK, 'narration.json')))}
SLOTS = json.load(open(os.path.join(WORK, 'voice', 'slots.json')))
DRY = os.environ.get('DRY') == '1'                  # fast rehearsal: no recording, short waits
if DRY:
    SLOTS = {k: {'seconds': v['seconds'] * 0.15} for k, v in SLOTS.items()}
TITLE_LEN, XFADE, INTRO_AT = 5.0, 0.7, 0.6          # must match compose2.py
GAP = 0.7                                           # breathing room after each narration line

W, H, TITLEBAR = 1240, 686, 28                      # shorter than the default so the Dock never overlaps
w = A.App()
w.minsize(1180, 680)
w.geometry(f'{W}x{H}+20+0')
w.update()
subprocess.run(['osascript', '-e', 'tell application "System Events" to set frontmost of '
                f'(first process whose unix id is {os.getpid()}) to true'], check=False)
w.lift(); w.focus_force()
for _ in range(40):
    w.update(); time.sleep(0.02)
OX, OY = w.winfo_rootx(), w.winfo_rooty() - TITLEBAR
log = {'region': [OX, OY, W, H + TITLEBAR], 'moves': [], 'clicks': [], 'captions': [], 'voice': [],
       'title_len': TITLE_LEN, 'xfade': XFADE, 'intro_at': INTRO_AT}
T0 = None
cursor = [W * 0.55, (H + TITLEBAR) * 0.62]
hovered = None


def now():
    return time.monotonic() - T0


def pills():
    found = []
    def walk(widget):
        for ch in widget.winfo_children():
            if isinstance(ch, A.Pill) and ch.winfo_ismapped():
                found.append(ch)
            walk(ch)
    walk(w)
    return found


def rel(widget, fx=0.5, fy=0.5):
    return (widget.winfo_rootx() - OX + widget.winfo_width() * fx,
            widget.winfo_rooty() - OY + widget.winfo_height() * fy)


def seg_point(seg, value):
    keys = [v for v, *_ in seg.items]
    i = keys.index(value)
    width = (seg.winfo_width() - 8) / len(keys)
    lx = 3 + (i + 0.5) * width
    return seg.winfo_rootx() - OX + lx, seg.winfo_rooty() - OY + seg.winfo_height() / 2, lx, i


def set_hover(target):
    global hovered
    if hovered is target:
        return
    if hovered is not None:
        widget, idx = hovered
        if widget.winfo_exists():             # e.g. the welcome card's button is gone after a click
            widget._set(False) if isinstance(widget, A.Pill) else widget._set_hover(None)
    hovered = target
    if target is not None:
        widget, idx = target
        widget._set(True) if isinstance(widget, A.Pill) else widget._set_hover(idx)


# ---- primitives: generators yielding delays in ms ------------------------------------------
def move(x, y, hover=None):
    sx, sy = cursor
    dur = min(0.95, max(0.35, 0.25 + math.hypot(x - sx, y - sy) / 1100))
    t1 = now()
    log['moves'].append({'t0': t1, 't1': t1 + dur, 'from': [sx, sy], 'to': [x, y]})
    set_hover(None)
    while (now() - t1) < dur:
        yield 16
    cursor[:] = [x, y]
    log['moves'][-1]['t1'] = now()
    set_hover(hover)
    yield 120


def click(widget, lx, ly):
    log['clicks'].append({'t': now(), 'at': list(cursor)})
    yield 60
    widget.event_generate('<Button-1>', x=int(lx), y=int(ly))
    yield 220


def pick(seg, value):
    x, y, lx, i = seg_point(seg, value)
    yield from move(x, y, hover=(seg, i))
    yield from click(seg, lx, seg.winfo_height() / 2)


def press(text):
    pill = next(p for p in pills() if p.text == text)
    x, y = rel(pill)
    yield from move(x, y, hover=(pill, None))
    yield from click(pill, pill.w / 2, pill.h / 2)


def point_at(widget, fx=0.5, fy=0.5):
    yield from move(*rel(widget, fx, fy))


def type_into(field, text, per_char=150, enter=False):
    x, y = rel(field, 0.30, 0.5)
    yield from move(x, y)
    yield from click(field, field.winfo_width() * 0.30, field.winfo_height() / 2)
    e = field.entry
    e.focus_set(); e.select_range(0, 'end'); e.icursor('end')
    yield 350
    e.delete(0, 'end')
    for ch in text:
        e.insert('end', ch); e.icursor('end')
        yield per_char
    yield 250
    if enter:
        log['clicks'].append({'t': now(), 'at': list(cursor)})
        e.event_generate('<Return>')
        yield 200


def caption(beat_id=None, title=None, detail=None):
    b = BEATS.get(beat_id, {})
    log['captions'].append({'t': now(), 'title': title if title is not None else b.get('title', ''),
                            'detail': detail if detail is not None else b.get('detail', '')})
    yield 0


class Beat:
    """One narration line: the voice starts now, and finish() waits until it has been spoken."""
    def __init__(self, beat_id):
        self.id, self.t = beat_id, now()
        self.end = self.t + SLOTS[beat_id]['seconds'] + GAP
        log['voice'].append({'t': self.t, 'id': beat_id})

    def remaining(self):
        return max(0.0, self.end - now())

    def at(self, fraction):
        """Wait until this fraction of the line has been spoken."""
        target = self.t + (self.end - self.t) * fraction
        while now() < target:
            yield 30

    def finish(self, extra=0.0):
        while now() < self.end + extra:
            yield 30


def hold(seconds):
    yield int(seconds * 1000)


def wait_until(pred, timeout=60.0):
    t = now()
    while not pred() and now() - t < timeout:
        yield 50


def scroll(text_widget, to=1.0, seconds=2.4):
    start = text_widget.yview()[0]
    t1 = now()
    while True:
        e = min(1.0, (now() - t1) / seconds)
        text_widget.yview_moveto(start + (to - start) * e * e * (3 - 2 * e))
        if e >= 1:
            break
        yield 16


def park():
    yield from move(W * 0.36, (H + TITLEBAR) * 0.9)


def hover_bit(search, offset):
    """Point at one bit of the working and light up its column, as a real hover would."""
    t = w.work
    idx = t.search(search, '1.0')
    line, col = map(int, idx.split('.'))
    t.see(f'{line}.{col + offset}')
    w.update_idletasks()
    bx, by, bw, bh = t.bbox(f'{line}.{col + offset}')
    x = t.winfo_rootx() - OX + bx + bw / 2
    y = t.winfo_rooty() - OY + by + bh / 2
    yield from move(x, y)
    w._hover_bits(types.SimpleNamespace(x=int(bx + bw / 2), y=int(by + bh / 2)))
    yield 50


def animation_done():
    return w._anim is None and not getattr(w, '_typing_job', None)


# ---- the demo ----------------------------------------------------------------------------
def demo():
    # the intro line is spoken over the title card and continues over the welcome card
    intro_left = INTRO_AT + SLOTS['intro']['seconds'] - (TITLE_LEN - XFADE) + GAP
    yield from caption(title='What is GF2ᵐ?',
                       detail='A calculator for the binary fields GF(2ᵐ), m = 2 … 8, that shows how every answer is found.')
    yield from hold(max(1.0, intro_left))

    b = Beat('welcome'); yield from caption('welcome')
    yield from b.at(0.55)
    yield from press('Get started  →')
    yield from b.finish()

    b = Beat('layout'); yield from caption('layout')
    yield from point_at(w.op_seg, 0.5, 0.5); yield from hold(1.6)
    yield from point_at(w.field_a, 0.35, 0.5); yield from hold(1.6)
    yield from point_at(w.answer_label, 0.15, 0.5); yield from hold(1.8)
    yield from point_at(w.work, 0.35, 0.25); yield from hold(1.0)
    yield from b.finish()

    b = Beat('fields'); yield from caption('fields')
    x, y, *_ = seg_point(w.field_seg, 8)
    yield from move(x, y); yield from hold(1.0)
    yield from move(*rel(w.modulus_label, 0.5, 0.5)); yield from hold(2.5)
    x, y, *_ = seg_point(w.format_seg, 'Hexadecimal')
    yield from move(x, y)
    yield from b.finish()

    b = Beat('add'); yield from caption('add')
    yield from pick(w.op_seg, 'add'); yield from park()
    yield from b.finish()

    b = Beat('sub'); yield from caption('sub')
    yield from pick(w.op_seg, 'subtract'); yield from park()
    yield from b.finish()

    b = Beat('mul'); yield from caption('mul')
    yield from pick(w.op_seg, 'multiply'); yield from park()
    yield from b.finish()

    b = Beat('reduce'); yield from caption('reduce')
    yield from wait_until(animation_done, 8)
    yield from press('▶ Replay'); yield from park()
    yield from b.finish()

    b = Beat('hover'); yield from caption('hover')
    yield from wait_until(animation_done, 8)
    yield from hover_bit('10001101100000', 4)          # the x⁹ column of the reduction
    yield from b.at(0.62)
    w._clear_bit_hover()
    yield from caption('copy')
    yield from press('Copy')
    yield from b.finish()

    b = Beat('inverse'); yield from caption('inverse')
    yield from pick(w.op_seg, 'inverse')
    yield from type_into(w.field_a, '53'); yield from park()
    yield from b.at(0.7)
    yield from wait_until(animation_done, 8)
    yield from scroll(w.work, 1.0, 2.0)
    yield from b.finish()

    b = Beat('divide'); yield from caption('divide')
    yield from pick(w.op_seg, 'divide')
    yield from type_into(w.field_a, '57'); yield from park()
    yield from b.at(0.55)
    yield from wait_until(animation_done, 10)
    yield from scroll(w.work, 1.0, 3.0)
    yield from b.finish()

    b = Beat('modp'); yield from caption('modp')
    yield from press('1FFFF mod p'); yield from park()
    yield from b.at(0.6)
    yield from wait_until(animation_done, 10)
    yield from scroll(w.work, 1.0, 2.4)
    yield from b.finish()

    b = Beat('binary'); yield from caption('binary')
    yield from pick(w.format_seg, 'Binary'); yield from hold(1.2)
    yield from pick(w.field_seg, 3)
    yield from type_into(w.field_a, '110')
    yield from pick(w.op_seg, 'multiply')
    yield from type_into(w.field_b, '101'); yield from park()
    yield from b.finish()

    b = Beat('div0'); yield from caption('div0')
    yield from press('57 ÷ 0'); yield from park()
    yield from b.at(0.4)
    yield from caption('badinput')
    yield from pick(w.field_seg, 4)
    yield from pick(w.op_seg, 'add')
    yield from type_into(w.field_a, '1F')
    yield from type_into(w.field_b, '1'); yield from hold(1.6)
    yield from type_into(w.field_a, '5G'); yield from park()
    yield from b.finish()

    b = Beat('galois'); yield from caption('galois')
    yield from press('57 × 83'); yield from hold(0.6)
    yield from pick(w.view_seg, 'tutor'); yield from hold(0.8)
    yield from press('Explain this result'); yield from park()
    yield from wait_until(lambda: not w.tutor_busy, 60)
    yield from hold(1.0)
    yield from b.finish(extra=max(0.0, 9.0 - b.remaining()))   # time to read the reply

    b = Beat('quiz'); yield from caption('quiz')
    yield from type_into(w.chat_field, 'Quiz me with one question: what is 110 × 101 in GF(2³), in binary?', per_char=50, enter=True)
    yield from park()
    yield from wait_until(lambda: not w.tutor_busy, 60)
    yield from hold(5.0)
    yield from type_into(w.chat_field, 'My final answer is 100.', per_char=70, enter=True)
    yield from park()
    yield from wait_until(lambda: not w.tutor_busy, 60)
    yield from hold(7.0)
    yield from b.finish()
    yield from caption(title='', detail='')
    yield from hold(0.8)


rec = types.SimpleNamespace(send_signal=lambda s: None, wait=lambda timeout: None) if DRY else subprocess.Popen(['screencapture', '-v', '-x', f'-R{OX},{OY},{W},{H + TITLEBAR}', os.path.join(WORK, 'raw.mov')],
                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
w.show_welcome()
for _ in range(75):                                      # let the recorder warm up (~1.5 s)
    w.update(); time.sleep(0.02)
marker = tk.Frame(w, bg='#FF00FF', width=60, height=60)
marker.place(x=0, y=0)
w.update_idletasks(); w.update()
T0 = time.monotonic()
log['marker'] = {'x': 0, 'y': TITLEBAR, 'size': 60}


def unmark():
    marker.destroy()
    log['start'] = now()
    run(demo())


def run(gen):
    try:
        w.after(max(1, next(gen)), run, gen)
    except Exception as exc:                  # any error: stop recording instead of hanging
        if not isinstance(exc, StopIteration):
            import traceback; traceback.print_exc(); log['error'] = repr(exc)
        log['end'] = now()
        log['tutor_history'] = [m for m in w.tutor.history if m['role'] in ('user', 'model')
                                and any('text' in p for p in m['parts'])]
        w.after(300, finish)


def finish():
    rec.send_signal(signal.SIGINT)
    rec.wait(timeout=60)
    with open(os.path.join(WORK, 'timeline.json'), 'w') as f:
        json.dump(log, f, indent=1, ensure_ascii=False, default=str)
    w.destroy()


w.after(400, unmark)
w.mainloop()
