import concurrent.futures
import json
import threading
import unittest
import urllib.request
import urllib.error
import server as g


class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = g.ThreadingHTTPServer(('127.0.0.1',0),g.Handler)
        cls.url = 'http://127.0.0.1:%d' % cls.http.server_address[1]
        cls.thread = threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join()

    def post(self, data):
        req=urllib.request.Request(self.url+'/api',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)

    def test_two_players_full_game_and_concurrent_duplicate(self):
        status,a=self.post({'action':'create','name':'HTTP A'})
        self.assertEqual(status,200)
        status,b=self.post({'action':'join','code':a['code'],'name':'HTTP B'})
        self.assertEqual(status,200)
        auth=[a,b]
        def state(i=0):return self.post(dict(action='state',**auth[i]))[1]
        s=state()
        self.assertEqual(self.post(dict(action='start',version=s['version'],**a))[0],200)
        for i in range(2):
            s=state(i)
            self.assertEqual(self.post(dict(action='augment',n=s['players'][i]['choices'][0],version=s['version'],**auth[i]))[0],200)
        s=state(); d=dict(action='roll',version=s['version'],**a)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(self.post,[d,d]))
        self.assertEqual(sorted(r[0] for r in results),[200,400])
        for _ in range(500):
            s=state()
            if s['winner'] is not None:break
            for i in range(2):
                v=state(i)
                if v['players'][i]['choices']:
                    self.assertEqual(self.post(dict(action='augment',n=v['players'][i]['choices'][0],version=v['version'],**auth[i]))[0],200)
            s=state(s['turn']);i=s['me']
            if s['roll']:
                candidates=[(g.distance(dest,s['goal']),piece,dest) for piece,m in enumerate(s['moves']) for dest in m]
                _,piece,dest=min(candidates)
                action={'action':'move','piece':piece,'dest':dest}
            else:action={'action':'roll'}
            self.assertEqual(self.post(dict(**action,version=s['version'],**auth[i]))[0],200)
        else:self.fail('Game did not finish')
        self.assertEqual(state(0)['winner'],state(1)['winner'])

    def test_bad_requests(self):
        for d in [[],None,{'action':'state','code':'bad'},{'action':'create','start':[]}]:
            self.assertEqual(self.post(d)[0],400)
        with urllib.request.urlopen(self.url+'/health',timeout=5) as r:self.assertEqual(r.read(),b'ok')


if __name__=='__main__':unittest.main()
