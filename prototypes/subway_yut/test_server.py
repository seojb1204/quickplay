import copy
import unittest
from unittest.mock import patch
import server as g


class Rules(unittest.TestCase):
    def setUp(self):
        g.ROOMS.clear()
        self.a = g.action({'action': 'create', 'name': 'A'})
        self.b = g.action({'action': 'join', 'code': self.a['code'], 'name': 'B'})
        self.r = g.ROOMS[self.a['code']]
        self.act('start')
        for p in self.r['players']:
            p['choices'] = []
        self.p, self.q = self.r['players']

    def act(self, action, who=None, **kw):
        return g.action(dict(action=action, **(who or self.a), version=self.r['version'], **kw))

    def move(self, origin, dest, roll=1):
        self.p['pos'] = [origin, None]
        self.r['roll'] = roll
        self.act('move', piece=0, dest=dest)

    def test_ride_not_captured_by_carrier(self):
        self.q['pos'] = ['시청', '서울역']
        self.q['ride'] = 0
        self.move('시청', '종각')
        self.assertEqual(self.q['pos'][0], '종각')
        self.assertEqual(self.r['turn'], 1)

    def test_express_only_first_yut_per_turn(self):
        self.p['aug'] = [0]
        self.p['pos'] = ['서울역', None]
        self.r['roll'] = 4
        dest = next(n for n,path in g.moves(self.r,self.p,0).items() if len(path)==7 and n!=self.r['goal'])
        self.act('move', piece=0, dest=dest)
        self.r['roll'] = 4
        paths = g.moves(self.r, self.p, 0)
        self.assertTrue(paths)
        self.assertTrue(all(len(p) <= 5 for p in paths.values()))

    def test_wrong_turn_and_invalid_move_unchanged(self):
        before = copy.deepcopy(self.r)
        with self.assertRaises(ValueError): self.act('roll', self.b)
        with self.assertRaises(ValueError): self.act('move', piece=0, dest='없는역')
        self.assertEqual(before, self.r)

    def test_duplicate_version(self):
        d = dict(action='roll', **self.a, version=self.r['version'])
        g.action(d)
        before = copy.deepcopy(self.r)
        with self.assertRaises(ValueError): g.action(d)
        self.assertEqual(before, self.r)

    def test_private_tokens_and_choices(self):
        s = self.act('state')
        self.assertNotIn('token', s['players'][0])
        self.assertNotIn('choices', s['players'][1])
        with self.assertRaises(ValueError): g.action(dict(action='state', code=self.a['code'], token='bad'))

    def test_capture_revenge_hunter_extra_turn(self):
        self.p['aug'] = [6]; self.q['aug'] = [5]
        self.q['pos'] = ['종각', '종각']
        self.move('시청', '종각')
        self.assertEqual(self.q['pos'], ['서울역', '서울역'])
        self.assertEqual(self.q['boost'], 2)
        self.assertEqual(self.p['boost'], 1)
        self.assertEqual(self.r['turn'], 0)

    def test_ghost_once(self):
        self.q['pos'] = ['종각', '서울역']; self.q['shield'] = 1
        self.move('시청', '종각')
        self.assertEqual(self.q['pos'][0], '종각')
        self.assertEqual(self.q['shield'], 0)

    def test_free_ride_attaches(self):
        self.p['aug'] = [7]; self.q['pos'] = ['종각', '서울역']
        self.move('시청', '종각')
        self.assertEqual(self.p['ride'], 1)
        self.assertEqual(self.q['pos'][0], '종각')

    def test_stack_and_win(self):
        self.p['pos'] = ['잠실나루', '잠실나루']; self.r['roll'] = 1
        self.act('move', piece=0, dest='잠실')
        self.assertEqual(self.p['pos'], [None, None])
        self.assertEqual(self.r['winner'], 0)

    def test_commuter_transfer_companion_distances(self):
        for aug, origin, roll, expected in [(1,'종각',1,2),(2,'시청',1,2),(10,'종각',1,2)]:
            with self.subTest(aug=aug):
                self.p['aug']=[aug]; self.p['pos']=[origin,origin]; self.r['roll']=roll
                paths=g.moves(self.r,self.p,0)
                self.assertTrue(any(len(p)==expected+1 for p in paths.values()))
                self.assertTrue(all(len(p)<=expected+1 for p in paths.values()))

    def test_retry_third_throw(self):
        self.p['aug']=[3]; self.p['throws']=2
        with patch.object(g.secrets,'randbelow',side_effect=[1,0,0,0,1,1,1,0]): self.act('roll')
        self.assertEqual(self.r['roll'],3)

    def test_one_shot_boosts(self):
        for aug, boost in [(8,3),(9,2),(4,0)]:
            with self.subTest(aug=aug):
                self.p['choices']=[aug]
                self.act('augment', n=aug)
                self.assertEqual(self.p['boost'],boost)
                self.p['boost']=0
        self.assertEqual(self.p['shield'],1)

    def test_tourist(self):
        self.p['aug']=[11]; self.p['visited']=['회현','명동','충무로','동대입구']
        self.move('시청','종각')
        self.assertEqual(self.p['boost'],2)

    def test_three_choices_and_rounds(self):
        for rd in [3,6,9]:
            self.r['round']=rd-1; self.r['turn']=1
            g.advance(self.r,False)
            self.assertEqual(len(set(self.p['choices'])),3)
        self.r['round']=30; self.r['turn']=1; g.advance(self.r,False)
        self.assertEqual(self.r['winner'],-1)

    def test_start_goal_validation(self):
        for start,goal in [('서울역','시청'),('없는역','잠실'),('잠실','잠실')]:
            with self.assertRaises(ValueError): g.action(dict(action='create',start=start,goal=goal))

    def test_invalid_augment_type_does_not_mutate(self):
        self.p['choices']=[1,7,11]
        for n in [7.0,True,[],{},'7']:
            before=copy.deepcopy(self.r)
            with self.assertRaises(ValueError):self.act('augment',n=n)
            self.assertEqual(self.r,before)


if __name__ == '__main__': unittest.main()
