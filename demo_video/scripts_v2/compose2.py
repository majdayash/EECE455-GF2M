"""Compose the narrated demo from raw.mov + timeline.json (+ voice/*.wav when present).

Usage: python3 compose2.py <work_dir> <out_file> [--no-voice]
"""
import glob, json, os, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WORK, OUTFILE = sys.argv[1], sys.argv[2]
USE_VOICE = '--no-voice' not in sys.argv
tl = json.load(open(os.path.join(WORK, 'timeline.json')))
RAW = os.path.join(WORK, 'raw.mov')
RW, RH = tl['region'][2], tl['region'][3]
TITLE_LEN, XF, INTRO_AT = tl['title_len'], tl['xfade'], tl['intro_at']
FPS, VW, VH = 60, 1920, 1080
SF = '/System/Library/Fonts/SFNS.ttf'
TOP, BOT = (17, 24, 40), (30, 40, 64)
A = os.path.join(WORK, 'assets'); os.makedirs(A, exist_ok=True)
VOICE = os.path.join(WORK, 'voice')


def run(cmd):
    subprocess.run(cmd, check=True)


def font(size, weight='Regular'):
    f = ImageFont.truetype(SF, size)
    f.set_variation_by_name(weight)
    return f


def duration(path):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                                capture_output=True, text=True).stdout)


# ---- find the sync marker: the first frame with the magenta square in the window's corner ----
def marker_on():
    d = os.path.join(A, 'marker'); os.makedirs(d, exist_ok=True)
    for f in glob.glob(f'{d}/*.png'):
        os.remove(f)
    scale = 2                                                  # retina capture
    y0 = (tl['marker']['y'] + 10) * scale
    run(['ffmpeg', '-v', 'error', '-y', '-t', '8', '-i', RAW, '-vf', f'crop=60:60:20:{y0}',
         '-fps_mode', 'passthrough', f'{d}/%05d.png'])
    pts = subprocess.run(['ffprobe', '-v', 'error', '-read_intervals', '%+8', '-select_streams', 'v',
                          '-show_entries', 'frame=pts_time', '-of', 'csv=p=0', RAW],
                         capture_output=True, text=True).stdout.split()
    for i, t in enumerate(pts):
        path = f'{d}/{i + 1:05d}.png'
        if not os.path.exists(path):
            break
        r, g, b = Image.open(path).convert('RGB').resize((1, 1)).getpixel((0, 0))
        if r > 200 and b > 200 and g < 80:
            return float(t)
    raise SystemExit('sync marker not found')


MON = marker_on()
TRIM = MON + tl['start'] + 0.05
OFFSET = MON - TRIM                                            # main time = log time + OFFSET
MAIN_DUR = tl['end'] + MON - TRIM
MAIN_AT = TITLE_LEN - XF                                       # where the main part starts in the final video


def gradient():
    img = Image.new('RGB', (VW, VH))
    d = ImageDraw.Draw(img)
    for y in range(VH):
        k = y / (VH - 1)
        d.line([(0, y), (VW, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(TOP, BOT)))
    return img


def layout(height, top):
    s = height / RH
    w = round(RW * s / 2) * 2
    return {'s': s, 'w': w, 'h': round(height / 2) * 2, 'x': (VW - w) // 2, 'y': top}


L = layout(852, 24)


def window_assets():
    r = round(11 * L['s'])
    mask = Image.new('L', (L['w'], L['h']), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, L['w'] - 1, L['h'] - 1], r, fill=255)
    mask.save(f'{A}/mask.png')
    pad = 70
    sh = Image.new('RGBA', (L['w'] + 2 * pad, L['h'] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 16, pad + L['w'], pad + L['h'] + 16], r, fill=(0, 0, 0, 170))
    sh.filter(ImageFilter.GaussianBlur(30)).save(f'{A}/shadow.png')
    return pad


def caption_png(i, title, detail):
    img = Image.new('RGBA', (VW, 196), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ft, fd = font(40, 'Semibold'), font(29, 'Regular')
    sup = lambda s: s.replace('ᵐ', '^m^')
    raised(d, VW / 2, 40, sup(title), ft, (255, 255, 255, 255))
    for k, line in enumerate(textwrap.wrap(detail, 96)[:2]):
        raised(d, VW / 2, 96 + k * 40, sup(line), fd, (196, 208, 228, 255), weight='Regular')
    path = f'{A}/cap_{i:02d}.png'
    img.save(path)
    return path


def raised(d, x_center, y, text, f, color, weight='Semibold'):
    """Draw text where ^...^ marks a raised, smaller part (GF2^m^)."""
    parts = text.split('^')
    small = font(int(f.size * 0.6), weight)
    widths = [(small if i % 2 else f).getlength(s) for i, s in enumerate(parts)]
    x = x_center - sum(widths) / 2
    for i, s in enumerate(parts):
        d.text((x, y - (f.size * 0.38 if i % 2 else 0)), s, font=small if i % 2 else f, fill=color, anchor='lm')
        x += widths[i]


def logo(d, cx, cy, size):
    gap = size * 0.3
    colors = [(98, 224, 200), (167, 139, 250), (255, 181, 71), (255, 122, 182)]
    x0, y0 = cx - size - gap / 2, cy - size - gap / 2
    for i, c in enumerate(colors):
        x, y = x0 + (i % 2) * (size + gap), y0 + (i // 2) * (size + gap)
        d.rounded_rectangle([x, y, x + size, y + size], size * 0.3, fill=c)


def card(path, lines, foot=None, mark=True):
    img = gradient()
    d = ImageDraw.Draw(img)
    total = sum(h for _, _, h, _ in lines) + 26 * (len(lines) - 1) + (150 if mark else 0)
    y = (VH - total) / 2
    if mark:
        logo(d, VW / 2, y + 55, 50); y += 150
    for text, f, h, color in lines:
        raised(d, VW / 2, y + h / 2, text, f, color)
        y += h + 26
    if foot:
        d.text((VW / 2, VH - 86), foot, font=font(27), fill=(150, 164, 190), anchor='mm')
    img.save(path)


# ---- cursor and click ripples as an ASS overlay ---------------------------------------------
def ass_time(t):
    t = max(0.0, t)
    return f'{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}'


ARROW = 'm 0 0 l 0 25 l 6 19.5 l 10.2 29 l 14.4 27.2 l 10.3 17.9 l 18 17.9'


def cursor_ass(path):
    P = lambda p: (L['x'] + p[0] * L['s'], L['y'] + p[1] * L['s'])
    k = L['s'] / 1.15
    style = r'{\an7\bord2.2\shad0\1c&H151515&\3c&HFFFFFF&\p1\fscx%d\fscy%d' % (k * 100, k * 100)
    ev, moves = [], sorted(tl['moves'], key=lambda m: m['t0'])
    pos, t = P(moves[0]['from']), 0.0
    ease = lambda u: u * u * (3 - 2 * u)
    for m in moves:
        a, b = m['t0'] + OFFSET, m['t1'] + OFFSET
        if a > t:
            ev.append((t, a, style + r'\pos(%.1f,%.1f)}' % pos + ARROW))
        p0, p1 = P(m['from']), P(m['to'])
        for j in range(10):
            u0, u1 = j / 10, (j + 1) / 10
            q0 = (p0[0] + (p1[0] - p0[0]) * ease(u0), p0[1] + (p1[1] - p0[1]) * ease(u0))
            q1 = (p0[0] + (p1[0] - p0[0]) * ease(u1), p0[1] + (p1[1] - p0[1]) * ease(u1))
            ev.append((a + (b - a) * u0, a + (b - a) * u1, style + r'\move(%.1f,%.1f,%.1f,%.1f)}' % (*q0, *q1) + ARROW))
        pos, t = p1, b
    ev.append((t, MAIN_DUR + 1, style + r'\pos(%.1f,%.1f)}' % pos + ARROW))
    ring = 'm -20 0 b -20 -11 -11 -20 0 -20 b 11 -20 20 -11 20 0 b 20 11 11 20 0 20 b -11 20 -20 11 -20 0'
    for c in tl['clicks']:
        t0 = c['t'] + OFFSET
        x, y = P(c['at'])
        ev.append((t0, t0 + 0.45, r'{\an7\pos(%.1f,%.1f)\bord3\shad0\1a&HFF&\3c&HC8E062&\3a&H20&'
                   r'\fscx40\fscy40\t(0,450,\fscx150\fscy150\3a&HFF&)\p1}' % (x, y) + ring))
    with open(path, 'w') as f:
        f.write('[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 2\n\n' % (VW, VH))
        f.write('[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, '
                'BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, '
                'Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n')
        f.write('Style: D,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n\n')
        f.write('[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')
        for a, b, text in ev:
            f.write(f"Dialogue: {0 if 'fscx40' in text else 1},{ass_time(a)},{ass_time(b)},D,,0,0,0,,{text}\n")


def render_main():
    pad = window_assets()
    ass = f'{A}/cursor.ass'
    cursor_ass(ass)
    bg = f'{A}/bg.png'
    gradient().save(bg)
    inputs = ['-loop', '1', '-t', f'{MAIN_DUR:.3f}', '-i', bg,
              '-i', RAW,
              '-loop', '1', '-t', f'{MAIN_DUR:.3f}', '-i', f'{A}/shadow.png',
              '-loop', '1', '-t', f'{MAIN_DUR:.3f}', '-i', f'{A}/mask.png',
              '-loop', '1', '-i', f'{A}/patch_welcome.png', '-loop', '1', '-i', f'{A}/patch_main.png']
    # cover the real mouse pointer that sat still inside the recorded area (flat colour while the
    # welcome card is up, then a pointer-free still of the same spot)
    t_close = MON + tl['clicks'][0]['t'] + 0.12
    PX, PY = 250, 1274
    g = [f"[1:v]fps={FPS},delogo=x={PX + 2}:y={PY + 2}:w=46:h=56:enable='lt(t,{t_close:.3f})'[r1]",  # welcome: flat fill
         f"[r1][5:v]overlay={PX}:{PY}:enable='gte(t,{t_close:.3f})'[r2]",
         f'[r2]trim=start={TRIM:.4f}:duration={MAIN_DUR:.3f},setpts=PTS-STARTPTS,'
         f'scale={L["w"]}:{L["h"]}:flags=lanczos,format=rgba[win]',
         '[3:v]format=gray[m]', '[win][m]alphamerge[winm]',
         f'[0:v][2:v]overlay={L["x"] - pad}:{L["y"] - pad}[bs]',
         f'[bs][winm]overlay={L["x"]}:{L["y"]}:shortest=1[v0]']
    last, idx = 'v0', 6
    caps = tl['captions']
    for i, c in enumerate(caps):
        if not c['title']:
            continue
        a = max(0.0, c['t'] + OFFSET)
        b = (caps[i + 1]['t'] + OFFSET) if i + 1 < len(caps) else MAIN_DUR
        d = max(0.8, b - a)
        inputs += ['-loop', '1', '-t', f'{d:.3f}', '-i', caption_png(i, c['title'], c['detail'])]
        g.append(f'[{idx}:v]format=rgba,fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st={d - 0.3:.3f}:d=0.3:alpha=1,'
                 f'setpts=PTS+{a:.3f}/TB[c{idx}]')
        g.append(f'[{last}][c{idx}]overlay=0:{VH - 192}:eof_action=pass[v{idx}]')
        last, idx = f'v{idx}', idx + 1
    g.append(f"[{last}]subtitles='{ass}',format=yuv420p[out]")
    out = f'{A}/main.mp4'
    run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(g), '-map', '[out]',
         '-r', str(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-t', f'{MAIN_DUR:.3f}', out])
    return out


def voice_track(total, end_at):
    """One WAV with every narration line at its place in the final timeline."""
    events = [('intro', INTRO_AT)] + [(v['id'], v['t'] + OFFSET + MAIN_AT) for v in tl['voice']] + [('end', end_at)]
    inputs, chains = [], []
    for n, (vid, at) in enumerate(events):
        wav = os.path.join(VOICE, f'{vid}.wav')
        if not os.path.exists(wav):
            raise SystemExit(f'missing narration clip: {vid}.wav')
        inputs += ['-i', wav]
        ms = int(at * 1000)
        chains.append(f'[{n}:a]adelay={ms}|{ms}[a{n}]')
    mix = ''.join(f'[a{n}]' for n in range(len(events)))
    out = f'{A}/voice.wav'
    run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex',
         ';'.join(chains) + f';{mix}amix=inputs={len(events)}:normalize=0,apad,atrim=0:{total:.3f},'
         'loudnorm=I=-16:TP=-1.5:LRA=11[out]', '-map', '[out]', '-ar', '48000', out])
    return out


def finalize(main):
    end_voice = duration(os.path.join(VOICE, 'end.wav')) if USE_VOICE and os.path.exists(os.path.join(VOICE, 'end.wav')) else 0
    end_len = max(6.5, end_voice + 2.0)
    end_at = MAIN_AT + MAIN_DUR - XF + 0.6
    total = TITLE_LEN + MAIN_DUR + end_len - 2 * XF
    cmd = ['ffmpeg', '-v', 'error', '-y',
           '-loop', '1', '-t', str(TITLE_LEN), '-i', f'{A}/title.png', '-i', main,
           '-loop', '1', '-t', f'{end_len:.3f}', '-i', f'{A}/end.png']
    graph = (f'[0:v]fps={FPS},format=yuv420p,settb=AVTB[t];[1:v]fps={FPS},format=yuv420p,settb=AVTB[m];'
             f'[2:v]fps={FPS},format=yuv420p,settb=AVTB[e];'
             f'[t][m]xfade=transition=fade:duration={XF}:offset={TITLE_LEN - XF}[tm];'
             f'[tm][e]xfade=transition=fade:duration={XF}:offset={TITLE_LEN - XF + MAIN_DUR - XF}[out]')
    maps = ['-map', '[out]']
    if USE_VOICE:
        cmd += ['-i', voice_track(total, end_at)]
        maps += ['-map', '3:a', '-c:a', 'aac', '-b:a', '192k']
    run(cmd + ['-filter_complex', graph, *maps, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
               '-movflags', '+faststart', '-t', f'{total:.3f}', OUTFILE])
    print(f'{OUTFILE}: {total:.1f} s ({"with" if USE_VOICE else "without"} narration)')


white, soft, dim = (255, 255, 255), (198, 210, 230), (150, 164, 190)
card(f'{A}/title.png', [
    ('EECE 455/632  ·  PROJECT 2  ·  DEMO', font(26, 'Semibold'), 30, dim),
    ('GF2^m^', font(128, 'Bold'), 136, white),
    ('Polynomial arithmetic in GF(2^m^), for m = 2 … 8', font(44, 'Regular'), 52, soft),
])
card(f'{A}/end.png', [
    ('GF2^m^', font(96, 'Bold'), 104, white),
    ('6 operations  ·  7 fields  ·  binary and hexadecimal', font(40, 'Regular'), 48, soft),
    ('Animated step-by-step working  ·  Galois, the built-in AI tutor', font(34, 'Regular'), 42, soft),
    ('Every operand pair of every field verified exhaustively: 0 mismatches', font(30, 'Regular'), 38, dim),
], foot='github.com/majdayash/EECE455-GF2M')
print(f'marker at {MON:.3f} s, main part {MAIN_DUR:.1f} s')
finalize(render_main())
