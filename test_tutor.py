"""Offline tests for tutor.py: the tools the model calls, and the function-calling loop.
No network or API key is needed; Gemini is replaced by a scripted fake."""
import unittest

import tutor
from gf2m import Field


class ToolTests(unittest.TestCase):
    def test_calculate_matches_field(self):
        r = tutor.calculate({'operation': 'multiply', 'm': 8, 'a': '57', 'b': '83'})
        self.assertEqual(r['result']['hex'], 'C1')
        self.assertEqual(r['result']['binary'], '11000001')
        self.assertTrue(any('0x2B79' in line for line in r['steps']))
        r = tutor.calculate({'operation': 'inverse', 'm': 8, 'a': '0x53'})
        self.assertEqual(r['result']['hex'], 'CA')

    def test_calculate_binary_and_every_operation(self):
        f = Field(3)
        expect = {'add': f.add(6, 5), 'subtract': f.subtract(6, 5), 'multiply': f.multiply(6, 5),
                  'divide': f.divide(6, 5), 'inverse': f.inverse(6), 'reduce': f.reduce(0b11010)}
        a = {'reduce': '11010'}
        for op, value in expect.items():
            r = tutor.calculate({'operation': op, 'm': 3, 'a': a.get(op, '110'), 'b': '101', 'format': 'binary'})
            self.assertEqual(int(r['result']['hex'], 16), value, op)

    def test_calculate_errors_are_reported_not_raised(self):
        cases = [{'operation': 'divide', 'm': 8, 'a': '57', 'b': '0'},
                 {'operation': 'inverse', 'm': 8, 'a': '0'},
                 {'operation': 'multiply', 'm': 9, 'a': '1', 'b': '1'},
                 {'operation': 'multiply', 'm': 4, 'a': '1F', 'b': '1'},
                 {'operation': 'add', 'm': 8, 'a': '5G', 'b': '1'},
                 {'operation': 'add', 'm': 8, 'a': '5'},
                 {'operation': 'power', 'm': 8, 'a': '5'}]
        for args in cases:
            self.assertIn('error', tutor.calculate(args), args)

    def test_show_in_calculator(self):
        seen = []
        r = tutor.run_tool('show_in_calculator', {'operation': 'divide', 'm': 8, 'a': '57', 'b': '83'},
                           show=lambda *a: seen.append(a))
        self.assertEqual(r, {'shown': True})
        self.assertEqual(seen, [('divide', 8, 0x57, 0x83, 'hex')])
        self.assertIn('error', tutor.run_tool('nope', {}))

    def test_celebrate(self):
        fired = []
        self.assertEqual(tutor.run_tool('celebrate', {}, celebrate=lambda: fired.append(1)), {'celebrated': True})
        self.assertEqual(fired, [1])
        self.assertEqual(tutor.run_tool('celebrate', {}), {'celebrated': False})
        t = FakeTutor([{'role': 'model', 'parts': [{'functionCall': {'name': 'celebrate', 'args': {}}}]},
                       text('Correct!')])
        self.assertEqual(t.ask('6', celebrate=lambda: fired.append(2)), 'Correct!')
        self.assertEqual(fired, [1, 2])


class FakeTutor(tutor.Tutor):
    """Replays scripted model turns instead of calling Gemini."""

    def __init__(self, turns):
        super().__init__(key='test')
        self.turns = list(turns)
        self.sent = []

    def _generate(self):
        self.sent.append([dict(c) for c in self.history])
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        return turn


def call(name, **args):
    return {'role': 'model', 'parts': [{'functionCall': {'name': name, 'args': args, 'id': 'c1'}}]}


def text(s):
    return {'role': 'model', 'parts': [{'text': s}]}


class LoopTests(unittest.TestCase):
    def test_tool_round_trip(self):
        t = FakeTutor([call('calculate', operation='multiply', m=8, a='57', b='83'), text('It is C1.')])
        self.assertEqual(t.ask('57 x 83?', state='GF(2^8)'), 'It is C1.')
        response = t.history[2]['parts'][0]['functionResponse']
        self.assertEqual(response['id'], 'c1')
        self.assertEqual(response['response']['result']['hex'], 'C1')
        self.assertTrue(t.history[0]['parts'][0]['text'].startswith('[Calculator: GF(2^8)]'))

    def test_failure_rolls_back_the_turn(self):
        t = FakeTutor([text('Hello.'), tutor.TutorError('offline')])
        t.ask('hi')
        with self.assertRaises(tutor.TutorError):
            t.ask('again')
        self.assertEqual(len(t.history), 2)          # the failed question is not left dangling

    def test_runaway_tool_loop_stops(self):
        t = FakeTutor([call('calculate', operation='add', m=8, a='1', b='2')] * tutor.MAX_TOOL_ROUNDS)
        with self.assertRaises(tutor.TutorError):
            t.ask('loop')
        self.assertEqual(t.history, [])

    def test_history_trim_starts_at_a_user_message(self):
        t = FakeTutor([text('ok')] * 40)
        for i in range(30):
            t.ask(f'q{i}')
        self.assertLessEqual(len(t.history), tutor.MAX_HISTORY)
        self.assertEqual(t.history[0]['role'], 'user')
        self.assertIn('text', t.history[0]['parts'][0])


if __name__ == '__main__':
    unittest.main()
