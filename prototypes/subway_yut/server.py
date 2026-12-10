import json, os, secrets, random, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
# Original schematic; station topology simplified to selected actual adjacent segments.
LINES=[
["서울역","시청","종각","종로3가","종로5가","동대문"],
["홍대입구","신촌","이대","아현","충정로","시청","을지로입구","을지로3가","을지로4가","동대문역사문화공원","신당","상왕십리","왕십리","한양대","뚝섬","성수","건대입구","구의","강변","잠실나루","잠실","잠실새내","종합운동장","삼성","선릉","역삼","강남","교대","서초","방배","사당"],
["경복궁","안국","종로3가","을지로3가","충무로","동대입구","약수","금호","옥수","압구정","신사","잠원","고속터미널","교대"],
["서울역","회현","명동","충무로","동대문역사문화공원","동대문"],
["충정로","서대문","광화문","종로3가","을지로4가","동대문역사문화공원","청구","신금호","행당","왕십리"],
["약수","청구","신당"],
["고속터미널","반포","논현","학동","강남구청","청담","자양","건대입구"],
["잠실","석촌"],
["고속터미널","사평","신논현","언주","선정릉","삼성중앙","봉은사","종합운동장","삼전","석촌고분","석촌"]]
COLORS=["#17499c","#159b57","#e88429","#24a4d5","#8859bd","#af7136","#788b2c","#e9508e","#ad9148"]
G={}
for line in LINES:
 for a,b in zip(line,line[1:]):
  G.setdefault(a,set()).add(b);G.setdefault(b,set()).add(a)
A=[
("급행","매 턴 첫 윷·모 이동 +2"),("출근왕","도·개 이동 +1"),("환승왕","환승역에서 출발하면 +1"),("재도전","3번째 던지기마다 유리한 결과 선택"),("유령","경기 중 잡히기 한 번 방어"),("복수","잡히면 다음 이동 +2"),("사냥꾼","잡으면 다음 이동 +1"),("무임승차","상대 말에 도착하면 잡기 대신 상대 다음 이동에 동승"),("막차","획득 후 첫 이동 +3"),("택시","획득 후 첫 이동 +2"),("동료","업은 말을 이동하면 +1"),("관광객","새로운 역을 5개 방문하면 다음 이동 +2")]
ROOMS={};LOCK=threading.RLock()
def options(r,p):
 return random.sample([i for i in range(len(A)) if i not in p["aug"]],3)
def player(name):
 return dict(name=str(name)[:16] or "승객",token=secrets.token_urlsafe(20),pos=[],aug=[],choices=[],shield=0,boost=0,throws=0,visited=[],ride=None)
def log(r,msg):r["log"]=(r["log"]+[msg])[-12:]
def distance(a,b):
 q=[(a,0)];seen={a}
 for n,d in q:
  if n==b:return d
  for x in G[n]-seen:seen.add(x);q.append((x,d+1))
 return 999
def moves(r,p,i):
 origin=p["pos"][i]
 if origin is None:return {}
 n=r["roll"]+p["boost"]
 if 0 in p["aug"] and r["roll"]>=4 and not r.get("express_used",False):n+=2
 if 1 in p["aug"] and r["roll"]<=2:n+=1
 if 2 in p["aug"] and sum(origin in l for l in LINES)>1:n+=1
 if 10 in p["aug"] and p["pos"].count(origin)>1 and origin!=r["start"]:n+=1
 n=min(n,10)
 # simple paths; goal may be reached early
 found={}
 def dfs(path,left):
  a=path[-1]
  if a==r["goal"] or left==0:
   if a!=origin and (a not in found or len(path)<len(found[a])):found[a]=path
   return
  for b in sorted(G[a]):
   if b not in path:dfs(path+[b],left-1)
 dfs([origin],n)
 return found
def advance(r,extra):
 r["roll"]=0
 if extra:return
 r["express_used"]=False
 r["turn"]=(r["turn"]+1)%len(r["players"])
 if r["turn"]==0:
  r["round"]+=1
  if r["round"] in (3,6,9):
   for p in r["players"]:p["choices"]=options(r,p)
  if r["round"]>30:r["winner"]=-1
def action(d):
 now=time.time()
 for k in list(ROOMS):
  if now-ROOMS[k]["updated"]>7200:del ROOMS[k]
 a=d.get("action")
 if a=="create":
  if len(ROOMS)>=100:raise ValueError("방이 가득 찼습니다")
  start=d.get("start","서울역");goal=d.get("goal","잠실")
  if start not in G or goal not in G or not 4<=distance(start,goal)<=20:raise ValueError("4~20역 거리의 출발·도착역을 선택하세요")
  k=secrets.token_hex(3).upper();p=player(d.get("name",""))
  ROOMS[k]=dict(code=k,players=[p],start=start,goal=goal,round=1,turn=0,roll=0,started=False,winner=None,log=[],version=0,updated=now)
  return {"code":k,"token":p["token"]}
 k=str(d.get("code","")).upper();r=ROOMS.get(k)
 if not r:raise ValueError("방이 없거나 만료됐습니다")
 if a=="join":
  if r["started"] or len(r["players"])>=4:raise ValueError("이미 시작했거나 방이 가득 찼습니다")
  p=player(d.get("name",""));r["players"].append(p);r["version"]+=1
  return {"code":k,"token":p["token"]}
 ix=next((i for i,p in enumerate(r["players"]) if p["token"]==d.get("token")),-1)
 if ix<0:raise ValueError("입장 권한이 없습니다")
 p=r["players"][ix]
 if a=="state":
  view={k:v for k,v in r.items() if k!="players"}
  view["players"]=[{k:v for k,v in x.items() if k!="token" and (k!="choices" or j==ix)} for j,x in enumerate(r["players"])]
  view["me"]=ix
  view["moves"]=[moves(r,p,i) for i in range(2)] if r["started"] and r["winner"] is None and r["turn"]==ix and r["roll"] else []
  return view
 if d.get("version")!=r["version"]:raise ValueError("상태가 변경됐습니다. 다시 시도하세요")
 if r["winner"] is not None:raise ValueError("경기가 끝났습니다")
 if a=="start":
  if ix!=0 or r["started"] or len(r["players"])<2:raise ValueError("방장만 2명 이상일 때 시작할 수 있습니다")
  r["started"]=True
  for x in r["players"]:x["pos"]=[r["start"]]*2;x["choices"]=options(r,x)
  log(r,"경기 시작! 증강을 선택하세요.")
 elif a=="augment":
  n=d.get("n")
  if type(n) is not int or n not in p["choices"]:raise ValueError("선택할 수 없는 증강")
  p["aug"].append(n);p["choices"]=[]
  if n==4:p["shield"]=1
  if n==8:p["boost"]+=3
  if n==9:p["boost"]+=2
  log(r,p["name"]+" · "+A[n][0])
 elif a in ("roll","move"):
  if not r["started"] or any(x["choices"] for x in r["players"]) or r["turn"]!=ix:raise ValueError("현재 행동할 수 없습니다")
  if a=="roll":
   if r["roll"]:raise ValueError("이미 던졌습니다")
   def roll():
    v=sum(secrets.randbelow(2) for _ in range(4));return v or 5
   p["throws"]+=1;n=roll()
   if 3 in p["aug"] and p["throws"]%3==0:n=max(n,roll())
   r["roll"]=n;log(r,p["name"]+" · "+"도 개 걸 윷 모".split()[n-1])
   if not any(moves(r,p,i) for i in range(2)):advance(r,False)
  else:
   i=d.get("piece");dest=d.get("dest")
   if i not in (0,1) or not r["roll"]:raise ValueError("말을 선택하세요")
   available=moves(r,p,i)
   if dest not in available:raise ValueError("이동 불가")
   origin=p["pos"][i];path=available[dest];oldroll=r["roll"]
   if 0 in p["aug"] and oldroll>=4:r["express_used"]=True
   stack=[j for j in range(2) if p["pos"][j]==origin] if origin!=r["start"] else [i]
   p["boost"]=0;p["ride"]=None
   for j in stack:p["pos"][j]=None if dest==r["goal"] else dest
   captured=False
   for j,x in enumerate(r["players"]):
    if j==ix:continue
    if x["ride"]==ix and origin in x["pos"]:
     x["pos"]=[(None if dest==r["goal"] else dest) if z==origin else z for z in x["pos"]];x["ride"]=None
     continue  # A passenger travelling with this piece is not a capture target.
    if dest not in (r["start"],r["goal"]) and dest in x["pos"]:
     if 7 in p["aug"]:p["ride"]=j;continue
     if x["shield"]:x["shield"]=0;log(r,x["name"]+" 방어!");continue
     x["pos"]=[r["start"] if z==dest else z for z in x["pos"]];x["ride"]=None
     if 5 in x["aug"]:x["boost"]+=2
     if 6 in p["aug"]:p["boost"]+=1
     captured=True;log(r,p["name"]+" → "+x["name"]+" 잡기!")
   old=len(p["visited"]);p["visited"]=sorted(set(p["visited"]+path[1:]))
   if 11 in p["aug"] and len(p["visited"])//5>old//5:p["boost"]+=2
   log(r,p["name"]+" · "+dest)
   for j,x in enumerate(r["players"]):
    if all(z is None for z in x["pos"]):r["winner"]=j;break
   if r["winner"] is None:advance(r,oldroll>=4 or captured)
 else:raise ValueError("알 수 없는 요청")
 r["version"]+=1;r["updated"]=now
 return {"ok":True}
HTML=r'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>서울행 · 증강 윷놀이</title><style>
*{box-sizing:border-box}body{margin:0;background:#101827;color:#eef3fa;font:15px system-ui,sans-serif}main{max-width:900px;margin:auto;padding:16px}h1{font-size:26px;margin:8px 0}small,.muted{color:#a7b5cb}section{background:#1c293c;border:1px solid #34435c;border-radius:16px;padding:14px;margin:12px 0}button,input,select{font:inherit;border-radius:10px;padding:12px;border:1px solid #53637d;background:#263750;color:white;min-height:44px}button{cursor:pointer;background:#3a64a5;font-weight:700}button:disabled{opacity:.45}input,select{width:100%;margin:5px 0}button.primary{background:#62e0ad;color:#10291e;border:0;width:100%}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.row>*{flex:1}.map{overflow:auto;background:#0e1726;border-radius:12px;max-height:55vh;touch-action:pan-x pan-y}svg{display:block;width:100%;height:auto}svg text{font-size:12px;fill:#e2e8f0;paint-order:stroke;stroke:#101827;stroke-width:3px;stroke-linejoin:round;pointer-events:none}svg .station{cursor:pointer}svg .hit{fill:transparent;stroke:none}svg .reachable{stroke:#f9dc6b;stroke-width:3;fill:#846b1c}#notice{color:#f6cb70;min-height:22px}#players{display:flex;gap:8px;flex-wrap:wrap}.player{padding:8px;border:1px solid #43516b;border-radius:10px;flex:1;min-width:120px}.active{border-color:#62e0ad}.choice{width:100%;text-align:left;margin:5px 0}.choice span{display:block;font-weight:400;font-size:13px}.log{font-size:13px;max-height:100px;overflow:auto}#moves{max-height:160px;overflow:auto;display:flex;gap:6px;flex-wrap:wrap}#moves button{font-size:12px;padding:7px}#game[hidden],#lobby[hidden]{display:none}label{font-size:12px;color:#bac9dc}
</style><main><small>SEOUL LINE / PLAYTEST 0.1</small><h1>서울행 · 증강 윷놀이</h1><div class="muted">친구와 같은 방에서 목적지까지 달려가세요.</div><div id="notice"></div><section id="lobby"><label>닉네임</label><input id="name" maxlength="16" placeholder="승객"><div class="row"><div><label>출발역</label><select id="start"></select></div><div><label>도착역</label><select id="goal"></select></div></div><button class="primary" id="create">새 방 만들기</button><hr><input id="code" placeholder="친구 방 코드" maxlength="6"><button class="primary" id="join">친구 방 입장</button></section><div id="game" hidden><section><div class="row"><strong id="room"></strong><button id="share">초대 링크 복사</button><button id="leave">나가기</button></div><div id="route"></div><div id="players"></div><div id="status"></div><button id="begin" class="primary" hidden>경기 시작</button><div id="augment"></div></section><section><div class="row"><strong id="turn"></strong><button id="roll">윷 던지기</button></div><div id="result"></div><div class="row"><button id="p0">말 1</button><button id="p1">말 2</button></div><div id="moves"></div><small>노란 역을 누르거나 위 목록에서 이동할 역을 선택하세요. 지도를 좌우로 이동할 수 있습니다.</small><div class="row" style="margin:8px 0"><button id="zoomOut" aria-label="지도 축소">−</button><button id="zoomFit">전체 보기</button><button id="zoomIn" aria-label="지도 확대">＋</button></div><div class="map" id="mapViewport"><svg id="map" viewBox="0 0 1000 580"></svg></div></section><section><strong>경기 기록</strong><div class="log" id="log"></div></section></div><section class="muted">시제품: 실제 연결 일부만 포함한 자체 도식입니다. 두 말을 도착시키면 승리. 윷·모·잡기는 추가 턴, 같은 역의 내 말은 자동 업기. 목적지는 지나쳐도 도착 인정. 30라운드 제한. 서버 재시작 시 방이 사라집니다.</section></main><script>
const L=__LINES__, C=__COLORS__, A=__AUGS__, stations=[...new Set(L.flat())], $=id=>document.getElementById(id);
let auth=null,s=null,piece=0,busy=false,selectedPath=null,mapZoom=1;
const PC=['#ff7272','#65b6ff','#ffd46b','#c9a1ff'];
const coords={};
const rows=[
['홍대입구','신촌','이대','아현','충정로','시청','을지로입구','을지로3가','을지로4가','동대문역사문화공원','신당','상왕십리','왕십리'],
['서울역','회현','명동','충무로','동대입구','약수','청구','신금호','행당'],
['경복궁','안국','종각','종로3가','종로5가','동대문','서대문','광화문'],
['금호','옥수','압구정','신사','잠원','고속터미널','반포','논현','학동','강남구청','청담','자양','건대입구'],
['사당','방배','서초','교대','강남','역삼','선릉','삼성','종합운동장','잠실새내','잠실','잠실나루','강변','구의','성수','뚝섬','한양대'],
['사평','신논현','언주','선정릉','삼성중앙','봉은사','삼전','석촌고분','석촌']];
const ys=[150,245,55,340,445,535];
rows.forEach((r,j)=>r.forEach((n,i)=>coords[n]=[35+i*930/Math.max(r.length-1,1),ys[j]]));
function el(tag,attrs={},txt){let x=document.createElement(tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(txt!==undefined)x.textContent=txt;return x}
function sv(tag,attrs={},txt){let x=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(txt!==undefined)x.textContent=txt;return x}
stations.sort((a,b)=>a.localeCompare(b,'ko')).forEach(n=>['start','goal'].forEach(k=>$(k).append(el('option',{value:n},n))));
$('start').value='서울역';$('goal').value='잠실';$('code').value=new URLSearchParams(location.search).get('room')||'';
try{auth=JSON.parse(sessionStorage.getItem('yut')||'null')}catch{}
async function api(action,extra={}){let res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...auth,...extra})});if(res.status===429)throw Error('요청이 많습니다. 잠시 후 다시 시도하세요.');if(!res.headers.get('Content-Type')?.includes('application/json'))throw Error('서버에 연결할 수 없습니다. 잠시 후 다시 시도하세요.');let data=await res.json();if(!res.ok)throw Error(data.error||'오류');return data}
async function perform(action,extra={}){if(busy)return;busy=true;try{$('notice').textContent='';let v=await api(action,{version:s?.version,...extra});if(action==='create'||action==='join'){auth=v;sessionStorage.setItem('yut',JSON.stringify(v));s=null}await refresh(true)}catch(e){$('notice').textContent=e.message}finally{busy=false}}
async function refresh(force=false){if(!auth||busy&&!force)return;try{let v=await api('state');if(!s||v.version!==s.version||force){s=v;render()}}catch(e){$('notice').textContent=e.message}}
function btn(text,fn,cls=''){let b=el('button',{class:cls},text);b.onclick=fn;return b}
function render(){if(!s)return;$('lobby').hidden=true;$('game').hidden=false;$('room').textContent='방 '+s.code;$('route').textContent=s.start+' → '+s.goal+' · '+s.round+'라운드';let me=s.players[s.me];$('players').replaceChildren(...s.players.map((p,i)=>{let d=el('div',{class:'player '+(s.turn===i?'active':'')});d.append(el('strong',{style:'color:'+PC[i]},p.name+(i===s.me?' (나)':'')),el('div',{},p.pos.map(x=>x===null?'완주':x).join(' / ')),el('small',{},p.aug.map(x=>A[x][0]).join(' · ')));return d}));
$('begin').hidden=s.started||s.me!==0;$('begin').disabled=s.players.length<2;$('status').textContent=s.winner!==null?(s.winner<0?'라운드 제한 · 무승부':s.players[s.winner].name+' 승리!'):s.started?'':'친구가 들어오면 시작하세요.';
$('augment').replaceChildren();if(me.choices?.length){$('augment').append(el('h3',{},'증강 3택 1'));me.choices.forEach(n=>{let b=btn(A[n][0],()=>perform('augment',{n}),'choice');b.append(el('span',{},A[n][1]));$('augment').append(b)})}
$('turn').textContent=s.started?s.players[s.turn].name+'의 턴':'대기 중';$('roll').disabled=!s.started||s.turn!==s.me||s.roll!==0||s.winner!==null||!!me.choices?.length;$('result').textContent=s.roll?'결과: '+['','도','개','걸','윷','모'][s.roll]+' ('+s.roll+')':'윷을 던지세요';
for(let i=0;i<2;i++){let b=$('p'+i);b.textContent='말 '+(i+1)+' · '+(me.pos[i]===null?'완주':me.pos[i]||'대기');b.disabled=me.pos[i]===null||!s.moves.length;b.style.outline=piece===i?'2px solid #62e0ad':'none'}
if(me.pos[piece]===null)piece=1-piece;
let available=s.moves[piece]||{};$('moves').replaceChildren(...Object.keys(available).sort().map(n=>btn(n,()=>perform('move',{piece,dest:n}))));draw(available);setMapZoom(mapZoom);$('log').replaceChildren(...s.log.slice().reverse().map(x=>el('div',{},x)))}
function setMapZoom(next,reset=false){
 const box=$('mapViewport'),map=$('map'),oldWidth=map.getBoundingClientRect().width;
 if(!box.clientWidth)return;
 const cx=(box.scrollLeft+box.clientWidth/2)/(oldWidth||1),cy=(box.scrollTop+box.clientHeight/2)/(oldWidth||1);
 mapZoom=Math.max(1,Math.min(4,next));
 const width=Math.min(box.clientWidth,innerHeight*.55*1000/580)*mapZoom;
 map.style.width=width+'px';
 box.scrollLeft=reset?0:cx*width-box.clientWidth/2;
 box.scrollTop=reset?0:cy*width-box.clientHeight/2;
 $('zoomOut').disabled=mapZoom<=1;$('zoomIn').disabled=mapZoom>=4;
}
$('zoomIn').onclick=()=>setMapZoom(mapZoom+.5);
$('zoomOut').onclick=()=>setMapZoom(mapZoom-.5);
$('zoomFit').onclick=()=>setMapZoom(1,true);
window.addEventListener('resize',()=>setMapZoom(mapZoom));
function draw(av){let m=$('map');m.replaceChildren();L.forEach((line,j)=>{let path=line.map(n=>coords[n]).filter(Boolean).map(x=>x.join(',')).join(' ');m.append(sv('polyline',{points:path,fill:'none',stroke:C[j],'stroke-width':4,opacity:.85,'stroke-linejoin':'round'}))});stations.forEach(n=>{let [x,y]=coords[n];let g=sv('g',{class:'station'});g.append(sv('circle',{cx:x,cy:y,r:17,class:'hit'}),sv('circle',{cx:x,cy:y,r:n===s.start||n===s.goal?8:5,fill:n===s.start?'#62e0ad':n===s.goal?'#ff7272':'#dce5f2',class:av[n]?'reachable':''}),sv('text',{x,y:y-11,'text-anchor':'middle'},n));if(av[n])g.onclick=()=>perform('move',{piece,dest:n});let count=0;s.players.forEach((p,i)=>p.pos.forEach((z,j)=>{if(z===n){g.append(sv('circle',{cx:x-10+count*10,cy:y+14,r:7,fill:PC[i],stroke:'#101827'}));count++}}));m.append(g)})}
$('create').onclick=()=>perform('create',{name:$('name').value,start:$('start').value,goal:$('goal').value});$('join').onclick=()=>perform('join',{name:$('name').value,code:$('code').value.trim()});$('begin').onclick=()=>perform('start');$('roll').onclick=()=>perform('roll');$('p0').onclick=()=>{piece=0;render()};$('p1').onclick=()=>{piece=1;render()};$('share').onclick=async()=>{let url=location.origin+'/?room='+s.code;try{await navigator.clipboard.writeText(url);$('notice').textContent='초대 링크 복사 완료'}catch{$('notice').textContent=url}};$('leave').onclick=()=>{auth=null;s=null;sessionStorage.removeItem('yut');$('game').hidden=true;$('lobby').hidden=false};setInterval(refresh,1000);refresh();
</script></html>'''.replace('__LINES__',json.dumps(LINES,ensure_ascii=False)).replace('__COLORS__',json.dumps(COLORS)).replace('__AUGS__',json.dumps(A,ensure_ascii=False))
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if urlparse(self.path).path not in ('/','/health'):self.send_error(404);return
  b=(HTML if urlparse(self.path).path=='/' else 'ok').encode()
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_POST(self):
  if self.path!='/api':self.send_error(404);return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=4096:raise ValueError('잘못된 요청')
   d=json.loads(self.rfile.read(n))
   if not isinstance(d,dict):raise ValueError('잘못된 요청')
   with LOCK:out=action(d)
   status=200
  except (ValueError,TypeError,KeyError,IndexError) as e:out={'error':str(e)};status=400
  b=json.dumps(out,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
if __name__=='__main__':
 server=ThreadingHTTPServer((os.environ.get('HOST','127.0.0.1'),int(os.environ.get('PORT','8000'))),Handler)
 print('Subway Yut listening on %s:%s' % server.server_address,flush=True)
 server.serve_forever()
