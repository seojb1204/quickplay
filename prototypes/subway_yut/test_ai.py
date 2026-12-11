import copy
import random
import unittest
from unittest.mock import patch
import server as g


class AI(unittest.TestCase):
    def setUp(self):
        g.ROOMS.clear()
        self.auth = g.action({'action': 'create', 'mode': 'ai', 'name': 'Human'})
        self.r = g.ROOMS[self.auth['code']]

    def act(self, name, **extra):
        return g.action(dict(self.auth, action=name, version=self.r['version'], **extra))

    def ready(self):
        self.act('augment', n=self.r['players'][0]['choices'][0])
        self.r['bot_due'] = 0
        self.act('state')

    def test_private_two_player_started_room(self):
        self.assertTrue(self.r['started'])
        self.assertEqual(len(self.r['players']), 2)
        view = self.act('state')
        self.assertTrue(view['waitingForAugments'])
        self.assertNotIn('bot_due', view)
        for p in view['players']:
            self.assertNotIn('token', p)
        self.assertNotIn('choices', view['players'][1])
        with self.assertRaises(ValueError):
            g.action(dict(action='join', code=self.r['code']))
        with self.assertRaises(ValueError):
            g.action(dict(action='state', code=self.r['code'], token=self.r['players'][1]['token'], _bot=True))

    def test_invalid_mode_and_unauthorized_poll_do_not_mutate(self):
        before = copy.deepcopy(g.ROOMS)
        for request in [dict(action='create', mode='invalid'), dict(action='state', code=self.r['code'], token='bad')]:
            with self.assertRaises(ValueError):
                g.action(request)
        self.assertEqual(before, g.ROOMS)

    def test_bot_waits_for_choice_and_poll_interval(self):
        self.r['bot_due'] = 0
        self.act('state')
        self.assertTrue(self.r['players'][1]['choices'])
        self.ready()
        self.assertFalse(self.r['players'][1]['choices'])
        self.r['turn'] = 1
        self.r['bot_due'] = 0
        version = self.r['version']
        self.act('state')
        self.assertEqual(self.r['version'], version + 1)
        for _ in range(10):
            self.act('state')
        self.assertEqual(self.r['version'], version + 1)
        with self.assertRaises(ValueError):
            self.act('roll')

    def test_bot_capture_extra_turn_then_stacked_finish(self):
        self.ready()
        human, bot = self.r['players']
        human['pos'] = ['종각', '서울역']; human['shield'] = 0
        bot['pos'] = ['시청', '서울역']; bot['aug'] = []; bot['boost'] = 0
        self.r.update(turn=1, roll=1, bot_due=0)
        self.act('state')
        self.assertEqual(human['pos'], ['서울역', '서울역'])
        self.assertEqual(bot['pos'][0], '종각')
        self.assertEqual(self.r['turn'], 1)
        self.assertEqual(self.r['roll'], 0)
        bot['pos'] = ['잠실나루', '잠실나루']
        self.r.update(roll=1, bot_due=0)
        self.act('state')
        self.assertEqual(bot['pos'], [None, None])
        self.assertEqual(self.r['winner'], 1)
        before = copy.deepcopy(self.r)
        self.act('state')
        self.assertEqual(before, self.r)

    def test_full_game_reaches_terminal_state(self):
        rng = random.Random(42)
        with patch.object(g.secrets, 'randbelow', side_effect=rng.randrange):
            for _ in range(600):
                if self.r['winner'] is not None:
                    break
                human = self.r['players'][0]
                if human['choices']:
                    self.act('augment', n=human['choices'][0])
                self.r['bot_due'] = 0
                self.act('state')
                if self.r['winner'] is not None or self.r['turn'] != 0 or any(p['choices'] for p in self.r['players']):
                    continue
                if not self.r['roll']:
                    self.act('roll')
                else:
                    candidates = [(g.distance(d, self.r['goal']), i, d) for i in range(2) for d in g.moves(self.r, human, i)]
                    _, i, dest = min(candidates)
                    self.act('move', piece=i, dest=dest)
            self.assertIsNotNone(self.r['winner'])
            if self.r['winner'] >= 0:
                self.assertEqual(self.r['players'][self.r['winner']]['pos'], [None, None])


if __name__ == '__main__':
    unittest.main()
