"""Galois, the AI tutor for GF2M: a Gemini chat that teaches GF(2^m) arithmetic step by step.

Standard library only (urllib). The model never does the arithmetic itself: every number it
quotes comes from gf2m.py through function calling, so the tutor explains and the verified
code computes.

The API key is read from the GEMINI_API_KEY environment variable, or from gemini_key.txt next
to this file (git-ignored; never commit a key).
"""
import json
import os
import urllib.error
import urllib.request

from gf2m import MODULI, Field, parse_input, polynomial

HERE = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(HERE, 'gemini_key.txt')
API = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
# Tried in order; a model that is overloaded or retired is skipped. GEMINI_MODEL overrides.
# Flash-Lite first: it answers in about a second, and the arithmetic comes from gf2m.py anyway.
MODELS = ['gemini-flash-lite-latest', 'gemini-3.5-flash-lite', 'gemini-flash-latest']
OPERATIONS = ['add', 'subtract', 'multiply', 'divide', 'inverse', 'reduce']
MAX_TOOL_ROUNDS = 6
MAX_HISTORY = 40

FIELDS = '\n'.join(f'  m = {m}: p(x) = {polynomial(p)}  = hex {p:X} = binary {p:b}' for m, p in MODULI.items())

SYSTEM = f"""You are Galois, the tutor inside GF2M (named after Évariste Galois; GF means Galois Field), a calculator for polynomial arithmetic in GF(2^m), m = 2..8,
built for the course EECE 455/632 (Cryptography and Network Security). Your student is a university
student learning how to do these operations by hand.

The fields and their irreducible polynomials (polynomial basis):
{FIELDS}
An element is a polynomial of degree < m; its bits are the coefficients (0x57 = 01010111 = x^6+x^4+x^2+x+1).

THE ONE RULE: never do GF(2^m) arithmetic in your head. For every result, partial product, XOR, remainder,
inverse or table row you mention, call `calculate` and use its numbers and its `steps`. Copy every number
character for character from the tool result or from the field list above (p(x) for m = 8 is 11B, not 111B);
never retype one from memory. To check a student's
answer, call `calculate` and compare. If a tool returns an error, explain the error in plain words.

How to teach:
- When the student asks how to do an operation or says "teach me", go ONE step per message: explain the idea
  of that step, show its working, then stop and ask the student to try the next piece or say "next".
- When the student answers, check it with `calculate` and its steps. If wrong, point to the exact bit or row
  that is off and why (e.g. "1 + 1 = 0 in GF(2), no carry"), then let them retry.
- "Quiz me": invent a small problem (prefer m = 3 or 4 so it fits by hand, unless asked otherwise), call
  `calculate` privately to know the answer, and ask the student to solve it step by step. Don't reveal the answer early.
- When the student's answer to a quiz or practice question is completely correct, call `celebrate` once
  together with your reply. Never for a partly correct answer, and never for your own explanations.
- When the student asks for a specific calculation, also call `show_in_calculator` so the app's Steps panel
  shows the same thing.
- Concepts you may explain directly (no tool needed): why addition is XOR, why subtraction equals addition,
  irreducible polynomials, why 0 has no inverse, why division is multiplication by the inverse, how AES uses GF(2^8).

Style:
- Short: at most about 120 words per message. Friendly, precise, no filler.
- Plain text. Write exponents as x^3. Use hex without the 0x prefix the way the app does (57, 83, C1), and give
  binary when it helps.
- Put bit columns and tables in a ``` fenced block, right-aligned so the bits line up, like:
```
    A·1    00000001010111
    A·x    00000010101110
 xor ...
```
- No LaTeX and never $ signs: write x^3 + x + 1 as plain text. No headings. **bold** sparingly.
- The message may begin with [Calculator: ...]: that is what the app shows right now, so "this" or "explain
  this result" refers to it.
- Stay on GF(2^m), finite fields and their use in cryptography; steer other questions back briefly."""

FMT = {'type': 'string', 'enum': ['hex', 'binary'],
       'description': 'How a and b are written. Default hex.'}
OPERAND = 'Operand written in the given format, without spaces (e.g. "57" in hex or "01010111" in binary).'
TOOLS = [{'functionDeclarations': [
    {'name': 'calculate',
     'description': 'Compute one GF(2^m) operation exactly and return the result with the full worked steps '
                    '(partial products, XOR reduction rows, extended-Euclid table). Use for every number you state.',
     'parameters': {'type': 'object', 'properties': {
         'operation': {'type': 'string', 'enum': OPERATIONS,
                       'description': 'reduce = a mod p(x), a may have any degree; inverse uses only a.'},
         'm': {'type': 'integer', 'description': 'Field degree, 2 to 8.'},
         'a': {'type': 'string', 'description': OPERAND},
         'b': {'type': 'string', 'description': OPERAND + ' Required except for inverse and reduce.'},
         'format': FMT},
         'required': ['operation', 'm', 'a']}},
    {'name': 'show_in_calculator',
     'description': "Load a calculation into the app's calculator so its result and Steps panel show it.",
     'parameters': {'type': 'object', 'properties': {
         'operation': {'type': 'string', 'enum': OPERATIONS},
         'm': {'type': 'integer'},
         'a': {'type': 'string', 'description': OPERAND},
         'b': {'type': 'string', 'description': OPERAND},
         'format': FMT},
         'required': ['operation', 'm', 'a']}},
    {'name': 'celebrate',
     'description': 'Play a short confetti animation in the app. Call it once, only when the student has just '
                    'answered a quiz or practice question completely correctly (checked with calculate).',
     'parameters': {'type': 'object', 'properties': {}}},
]}]


def load_key():
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key and os.path.exists(KEY_FILE):
        with open(KEY_FILE, encoding='utf-8') as f:
            key = f.read().strip()
    return key or None


def _operand(text, fmt):
    mode = 'Binary' if str(fmt).lower().startswith('bin') else 'Hexadecimal'
    return parse_input(str(text), mode)


def _parse_call(args):
    """Validate tool arguments; return (op, m, a, b, format) or raise ValueError."""
    op = args.get('operation')
    if op not in OPERATIONS:
        raise ValueError(f'operation must be one of {", ".join(OPERATIONS)}')
    try:
        m = int(args.get('m', 8))
    except (TypeError, ValueError):
        raise ValueError('m must be an integer from 2 to 8') from None
    if m not in MODULI:
        raise ValueError('m must be an integer from 2 to 8')
    fmt = 'binary' if str(args.get('format', 'hex')).lower().startswith('bin') else 'hex'
    if args.get('a') in (None, ''):
        raise ValueError('a is required')
    a = _operand(args['a'], fmt)
    b = None
    if op not in ('inverse', 'reduce'):
        if args.get('b') in (None, ''):
            raise ValueError(f'b is required for {op}')
        b = _operand(args['b'], fmt)
    return op, m, a, b, fmt


def _describe(value, m):
    return {'hex': f'{value:X}', 'binary': format(value, f'0{m}b') if value < (1 << m) else format(value, 'b'),
            'polynomial': polynomial(value)}


def calculate(args):
    """The `calculate` tool: exact result plus the same worked steps the app's Steps panel shows."""
    try:
        op, m, a, b, _ = _parse_call(args)
        f = Field(m)
        if op == 'divide' and b == 0:
            return {'error': 'Division by 0 is undefined: 0 has no multiplicative inverse.'}
        if op == 'inverse' and a == 0:
            return {'error': '0 has no inverse: no t gives t × 0 = 1.'}
        result, lines = f.steps(op, a, b)
    except (ValueError, ZeroDivisionError) as e:
        return {'error': str(e)}
    out = {'field': f'GF(2^{m})', 'modulus': f'{polynomial(f.modulus)} (0x{f.modulus:X})',
           'operation': op, 'a': _describe(a, m)}
    if b is not None:
        out['b'] = _describe(b, m)
    out['result'] = _describe(result, m)
    out['steps'] = lines
    return out


def run_tool(name, args, show=None, celebrate=None):
    """Execute one function call. `show(op, m, a, b, fmt)` loads the calculator (UI thread's job);
    `celebrate()` asks the app for confetti."""
    if name == 'calculate':
        return calculate(args)
    if name == 'celebrate':
        if celebrate is not None:
            celebrate()
        return {'celebrated': celebrate is not None}
    if name == 'show_in_calculator':
        try:
            op, m, a, b, fmt = _parse_call(args)
        except ValueError as e:
            return {'error': str(e)}
        if show is None:
            return {'error': 'The calculator is not available.'}
        show(op, m, a, b, fmt)
        return {'shown': True}
    return {'error': f'Unknown tool {name}'}


class TutorError(Exception):
    """A failure to show the student in plain words."""


class Tutor:
    def __init__(self, key=None, models=None):
        self.key = key if key is not None else load_key()
        env = os.environ.get('GEMINI_MODEL')
        self.models = models or ([env] if env else list(MODELS))
        self.history = []

    @property
    def ready(self):
        return bool(self.key)

    def reset(self):
        self.history = []

    def ask(self, text, state=None, show=None, celebrate=None):
        """Send the student's message; run tool calls; return the tutor's reply text."""
        prefix = f'[Calculator: {state}]\n' if state else ''
        self.history.append({'role': 'user', 'parts': [{'text': prefix + text}]})
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                content = self._generate()
                self.history.append(content)
                parts = content.get('parts', [])
                calls = [p['functionCall'] for p in parts if 'functionCall' in p]
                if not calls:
                    reply = ''.join(p.get('text', '') for p in parts if not p.get('thought')).strip()
                    return reply or 'Sorry, I had nothing to say there. Could you rephrase?'
                responses = []
                for call in calls:
                    resp = {'name': call['name'], 'response': run_tool(call['name'], call.get('args') or {}, show, celebrate)}
                    if 'id' in call:
                        resp['id'] = call['id']
                    responses.append({'functionResponse': resp})
                self.history.append({'role': 'user', 'parts': responses})
            raise TutorError('The tutor got stuck in a loop of calculations. Please ask again.')
        except Exception:
            self._rollback()
            raise
        finally:
            self._trim()

    def _rollback(self):
        """Drop the unanswered turn so the conversation stays well formed."""
        while self.history:
            last = self.history.pop()
            if last['role'] == 'user' and any('text' in p for p in last['parts']):
                break

    def _trim(self):
        while len(self.history) > MAX_HISTORY:
            self.history.pop(0)
            while self.history and not (self.history[0]['role'] == 'user'
                                        and any('text' in p for p in self.history[0]['parts'])):
                self.history.pop(0)

    def _generate(self):
        if not self.key:
            raise TutorError('No Gemini API key found.')
        body = json.dumps({
            'systemInstruction': {'parts': [{'text': SYSTEM}]},
            'contents': self.history,
            'tools': TOOLS,
            'generationConfig': {'temperature': 0.4},
        }).encode()
        last = None
        for i, model in enumerate(self.models):
            req = urllib.request.Request(API.format(model=model), data=body, method='POST', headers={
                'Content-Type': 'application/json', 'x-goog-api-key': self.key})
            try:
                with urllib.request.urlopen(req, timeout=45) as r:
                    data = json.load(r)
            except urllib.error.HTTPError as e:
                last = e
                if e.code in (404, 429, 500, 503) and i + 1 < len(self.models):
                    continue          # overloaded or retired: try the next model
                raise TutorError(self._http_message(e)) from None
            except (urllib.error.URLError, TimeoutError, OSError):
                raise TutorError('Can’t reach Gemini. Check the internet connection and try again.') from None
            cands = data.get('candidates') or []
            if not cands or 'content' not in cands[0]:
                reason = (cands[0].get('finishReason') if cands else None) or \
                    data.get('promptFeedback', {}).get('blockReason', 'no answer')
                raise TutorError(f'Gemini returned no answer ({reason}). Try rephrasing.')
            content = cands[0]['content']
            content.setdefault('role', 'model')
            content.setdefault('parts', [])
            return content
        raise TutorError(self._http_message(last))

    @staticmethod
    def _http_message(e):
        if e is None:
            return 'Gemini did not answer.'
        if e.code in (400, 401, 403):
            return f'Gemini rejected the request ({e.code}). Check that the API key is valid.'
        if e.code == 429:
            return 'Gemini’s rate limit was reached. Wait a minute and try again.'
        if e.code in (500, 503):
            return 'Gemini is busy right now. Try again in a moment.'
        return f'Gemini error {e.code}.'
