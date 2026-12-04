"""Narrate every beat in narration.json with Gemini TTS, check each clip by transcribing it back,
and write voice/<id>.wav plus voice/durations.json. Clips whose text is unchanged are reused.

Usage: python3 voice.py <work_dir> <key_file>
"""
import base64, difflib, hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request

WORK, KEY = sys.argv[1], open(sys.argv[2]).read().strip()
V = os.path.join(WORK, 'voice'); os.makedirs(V, exist_ok=True)
API = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
TTS_MODEL, VOICE = os.environ.get('TTS_MODEL', 'gemini-3.1-flash-tts-preview'), 'Kore'
STYLE = 'Read aloud in a clear, warm, steady teaching voice, at a relaxed pace:\n'


def call(model, body, timeout=120):
    for attempt in range(6):
        req = urllib.request.Request(API.format(model), data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode()
            if e.code == 429 and 'PerDay' in msg:
                raise SystemExit('daily voice quota still used up: ' + msg[:160])
            if e.code in (429, 500, 503):
                time.sleep(8 * (attempt + 1))
                continue
            raise
    raise RuntimeError('gave up after retries')


def tts(text, wav):
    d = call(TTS_MODEL, {'contents': [{'parts': [{'text': STYLE + text}]}], 'generationConfig': {
        'responseModalities': ['AUDIO'],
        'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': VOICE}}}}})
    part = d['candidates'][0]['content']['parts'][0]['inlineData']
    data, mime = base64.b64decode(part['data']), part['mimeType'].lower()
    raw = wav + '.raw'
    open(raw, 'wb').write(data)
    fmt = [] if 'wav' in mime else ['-f', 's16le', '-ar', '24000', '-ac', '1']
    # trim leading/trailing silence so the timing is exact, keep 48 kHz stereo for the final mix
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *fmt, '-i', raw,
                    '-af', 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                           'silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                    '-ar', '48000', '-ac', '2', wav], check=True)
    os.remove(raw)


def transcribe(wav):
    audio = base64.b64encode(open(wav, 'rb').read()).decode()
    d = call('gemini-flash-lite-latest', {'contents': [{'parts': [
        {'inlineData': {'mimeType': 'audio/wav', 'data': audio}},
        {'text': 'Transcribe this audio exactly, as plain text, with no commentary. Write every number and '
                 'symbol as the spoken words (57 as fifty-seven, + as plus, D4 as D four, x as x).'}]}]})
    return d['candidates'][0]['content']['parts'][0]['text']


def words(s):
    s = s.lower().replace('é', 'e').replace('-', ' ')
    return re.findall(r'[a-z0-9]+', s)


def duration(wav):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav],
                         capture_output=True, text=True).stdout
    return float(out)


beats = json.load(open(os.path.join(WORK, 'narration.json')))
cache_path = os.path.join(V, 'durations.json')
cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
ONLY = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None
for b in beats:
    if not b.get('voice', True) or (ONLY and b['id'] not in ONLY):
        continue
    h = hashlib.sha1((VOICE + TTS_MODEL + b['speech']).encode()).hexdigest()[:12]
    wav = os.path.join(V, f"{b['id']}.wav")
    if cache.get(b['id'], {}).get('hash') == h and os.path.exists(wav):
        continue
    best = -1
    for attempt in range(3):                  # keep the best take, not the last one
        tts(b['speech'], wav + '.try.wav')
        heard = transcribe(wav + '.try.wav')
        score = difflib.SequenceMatcher(None, words(b['speech']), words(heard)).ratio()
        if score > best:
            best = score
            os.replace(wav + '.try.wav', wav)
        if score >= 0.88:
            break
        print(f"  retry {b['id']}: match {score:.2f}: {heard[:90]}")
    score = best
    cache[b['id']] = {'hash': h, 'seconds': round(duration(wav), 3), 'match': round(score, 3)}
    json.dump(cache, open(cache_path, 'w'), indent=1)
    print(f"{b['id']:9s} {cache[b['id']]['seconds']:6.2f}s  match {score:.2f}")
print('total narration', round(sum(v['seconds'] for v in cache.values()), 1), 's')
