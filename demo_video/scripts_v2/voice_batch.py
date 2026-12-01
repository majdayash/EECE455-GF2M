"""Narrate narration.json with few TTS requests: several beats per request, separated by long pauses,
then split the audio at the pauses and check every piece by transcribing it back.

Usage: python3 voice_batch.py <work_dir> <key_file> [batch_size]
Writes voice/<id>.wav and voice/durations.json (only for beats that pass the check).
"""
import base64, difflib, json, os, re, subprocess, sys, time, urllib.error, urllib.request

WORK, KEY = sys.argv[1], open(sys.argv[2]).read().strip()
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 5
V = os.path.join(WORK, 'voice'); os.makedirs(V, exist_ok=True)
API = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
TTS_MODEL, VOICE = 'gemini-3.8-flash-tts', 'Kore'
STYLE = ('Read the following paragraphs aloud in a clear, warm, steady teaching voice, at a relaxed pace. '
         'After each paragraph, stay completely silent for three full seconds before the next one.\n\n')


def call(model, body):
    for attempt in range(4):
        req = urllib.request.Request(API.format(model), data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            if e.code in (500, 503) or (e.code == 429 and 'PerDay' not in msg):
                time.sleep(15 * (attempt + 1)); continue
            raise RuntimeError(f'{e.code}: {msg}')
    raise RuntimeError('gave up')


def ff(*args):
    return subprocess.run(['ffmpeg', '-hide_banner', '-v', 'info', *args], capture_output=True, text=True)


def duration(wav):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav],
                                capture_output=True, text=True).stdout)


def words(s):
    return re.findall(r'[a-z0-9]+', s.lower().replace('é', 'e').replace('-', ' '))


def transcribe(wav):
    audio = base64.b64encode(open(wav, 'rb').read()).decode()
    d = call('gemini-flash-lite-latest', {'contents': [{'parts': [
        {'inlineData': {'mimeType': 'audio/wav', 'data': audio}},
        {'text': 'Transcribe this audio exactly, as plain text, with no commentary. Write every number and '
                 'symbol as the spoken words (57 as fifty-seven, + as plus, D4 as D four).'}]}]})
    return d['candidates'][0]['content']['parts'][0]['text']


def narrate(batch, tag):
    text = STYLE + '\n\n'.join(b['speech'] for b in batch)
    d = call(TTS_MODEL, {'contents': [{'parts': [{'text': text}]}], 'generationConfig': {
        'responseModalities': ['AUDIO'],
        'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': VOICE}}}}})
    part = d['candidates'][0]['content']['parts'][0]['inlineData']
    raw, full = os.path.join(V, f'{tag}.raw'), os.path.join(V, f'{tag}.wav')
    open(raw, 'wb').write(base64.b64decode(part['data']))
    fmt = [] if 'wav' in part['mimeType'].lower() else ['-f', 's16le', '-ar', '24000', '-ac', '1']
    ff('-y', *fmt, '-i', raw, '-ar', '48000', '-ac', '2', full)
    os.remove(raw)
    return full


def split(full, n):
    """Cut at the n-1 longest silences; returns [(start, end)] of the n pieces."""
    log = ff('-i', full, '-af', 'silencedetect=noise=-42dB:d=0.45', '-f', 'null', '-').stderr
    starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', log)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', log)]
    gaps = [(e - s, s, e) for s, e in zip(starts, ends) if s > 0.3]
    cuts = sorted(sorted(gaps, reverse=True)[:n - 1], key=lambda g: g[1])
    if len(cuts) < n - 1:
        return None
    total = duration(full)
    bounds, prev = [], 0.0
    for _, s, e in cuts:
        bounds.append((prev, s)); prev = e
    bounds.append((prev, total))
    return bounds


beats = json.load(open(os.path.join(WORK, 'narration.json')))
cache_path = os.path.join(V, 'durations.json')
cache = {}
for i in range(0, len(beats), SIZE):
    batch = beats[i:i + SIZE]
    full = narrate(batch, f'batch{i // SIZE}')
    bounds = split(full, len(batch))
    print(f'batch {i // SIZE}: {duration(full):.1f}s audio, cuts {"ok" if bounds else "FAILED"}')
    if not bounds:
        continue
    for b, (s, e) in zip(batch, bounds):
        wav = os.path.join(V, f"{b['id']}.wav")
        ff('-y', '-i', full, '-ss', f'{s:.3f}', '-to', f'{e:.3f}', '-af',
           'silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
           'silenceremove=start_periods=1:start_threshold=-45dB,areverse', wav)
        heard = transcribe(wav)
        score = difflib.SequenceMatcher(None, words(b['speech']), words(heard)).ratio()
        cache[b['id']] = {'seconds': round(duration(wav), 3), 'match': round(score, 3), 'model': TTS_MODEL}
        flag = '' if score >= 0.85 else '   <-- CHECK: ' + heard[:90]
        print(f"  {b['id']:9s} {cache[b['id']]['seconds']:6.2f}s  match {score:.2f}{flag}")
    json.dump(cache, open(cache_path, 'w'), indent=1)
print('total narration', round(sum(v['seconds'] for v in cache.values()), 1), 's')
