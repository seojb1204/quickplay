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
def bot_step(r,now):
 # One legal action per interval, only while an authenticated player is watching.
 # No background thread, external model, privileged dice, or client bot commands.
 if r.get("mode")!="ai" or not r["started"] or r["winner"] is not None or now<r.get("bot_due",0):return
 if any(p["choices"] for p in r["players"] if not p.get("bot")):return
 ix=1;p=r["players"][ix]
 if p["choices"]:
  priority=[1,2,0,4,3,6,5,10,11,8,9,7]
  command=dict(action="augment",n=min(p["choices"],key=priority.index))
 elif r["turn"]!=ix:return
 elif not r["roll"]:command=dict(action="roll")
 else:
  candidates=[]
  for i,origin in enumerate(p["pos"]):
   if origin is None:continue
   stack=p["pos"].count(origin) if origin!=r["start"] else 1
   for dest in moves(r,p,i):
    finish=1000*stack if dest==r["goal"] else 0
    capture=sum(q["pos"].count(dest) for j,q in enumerate(r["players"]) if j!=ix and not q["shield"] and q["ride"]!=ix) if dest not in (r["start"],r["goal"]) and 7 not in p["aug"] else 0
    progress=(distance(origin,r["goal"])-distance(dest,r["goal"]))*stack
    score=finish+capture*35+progress*8-distance(dest,r["goal"])
    candidates.append((score,-i,dest))
  if not candidates:return  # roll already advances when neither piece can move.
  _,neg_i,dest=max(candidates);command=dict(action="move",piece=-neg_i,dest=dest)
 action(dict(command,code=r["code"],token=p["token"],version=r["version"]),_bot=True)

def action(d,*,_bot=False):
 now=time.time()
 for k in list(ROOMS):
  if now-ROOMS[k]["updated"]>7200:del ROOMS[k]
 a=d.get("action")
 if a=="create":
  if len(ROOMS)>=100:raise ValueError("방이 가득 찼습니다")
  mode=d.get("mode","friends")
  if mode not in ("friends","ai"):raise ValueError("잘못된 대전 모드")
  start=d.get("start","서울역");goal=d.get("goal","잠실")
  if start not in G or goal not in G or not 4<=distance(start,goal)<=20:raise ValueError("4~20역 거리의 출발·도착역을 선택하세요")
  k=secrets.token_hex(3).upper();p=player(d.get("name",""))
  ROOMS[k]=dict(code=k,players=[p],mode=mode,start=start,goal=goal,round=1,turn=0,roll=0,started=False,winner=None,log=[],version=0,updated=now)
  if mode=="ai":
   bot=player("AI 기관사");bot["bot"]=True;ROOMS[k]["players"].append(bot)
   action(dict(action="start",code=k,token=p["token"],version=0))
  return {"code":k,"token":p["token"]}
 k=str(d.get("code","")).upper();r=ROOMS.get(k)
 if not r:raise ValueError("방이 없거나 만료됐습니다")
 if a=="join":
  if r.get("mode")=="ai":raise ValueError("AI 연습방에는 참여할 수 없습니다")
  if r["started"] or len(r["players"])>=4:raise ValueError("이미 시작했거나 방이 가득 찼습니다")
  p=player(d.get("name",""));r["players"].append(p);r["version"]+=1
  return {"code":k,"token":p["token"]}
 ix=next((i for i,p in enumerate(r["players"]) if p["token"]==d.get("token")),-1)
 if ix<0:raise ValueError("입장 권한이 없습니다")
 p=r["players"][ix]
 if p.get("bot") and not _bot:raise ValueError("AI는 서버에서만 조작합니다")
 if a=="state":
  bot_step(r,now)
  view={k:v for k,v in r.items() if k not in ("players","bot_due")}
  view["players"]=[{k:v for k,v in x.items() if k!="token" and (k!="choices" or j==ix)} for j,x in enumerate(r["players"])]
  view["me"]=ix
  view["waitingForAugments"]=any(x["choices"] for x in r["players"])
  view["expiresAt"]=int((r["updated"]+7200)*1000)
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
 if r.get("mode")=="ai":r["bot_due"]=now+0.8
 return {"ok":True}
HTML=r'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>서울행 · 증강 윷놀이</title><style>
*{box-sizing:border-box}body{margin:0;background:#101827;color:#eef3fa;font:15px system-ui,sans-serif}main{max-width:900px;margin:auto;padding:16px}h1{font-size:26px;margin:8px 0}small,.muted{color:#a7b5cb}section{background:#1c293c;border:1px solid #34435c;border-radius:16px;padding:14px;margin:12px 0}button,input,select{font:inherit;border-radius:10px;padding:12px;border:1px solid #53637d;background:#263750;color:white;min-height:44px}button{cursor:pointer;background:#3a64a5;font-weight:700}button:disabled{opacity:.45}input,select{width:100%;margin:5px 0}button.primary{background:#62e0ad;color:#10291e;border:0;width:100%}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.row>*{flex:1}.map{overflow:auto;background:#ffffff;border-radius:12px;max-height:60vh;touch-action:pan-x pan-y}.map.can-pan,.map.can-pan .station{cursor:grab}.map.dragging,.map.dragging .station{cursor:grabbing}.map.can-pan{user-select:none}svg{display:block;width:100%;height:auto}svg text{font-size:17px;font-weight:500;fill:#243247;paint-order:stroke;stroke:#ffffff;stroke-width:5px;stroke-linejoin:round;pointer-events:none}svg .station{cursor:pointer}svg .hit{fill:transparent;stroke:none}svg .reachable{stroke:#f9dc6b;stroke-width:3;fill:#846b1c}#notice{color:#f6cb70;min-height:22px}#players{display:flex;gap:8px;flex-wrap:wrap}.player{padding:8px;border:1px solid #43516b;border-radius:10px;flex:1;min-width:120px}.active{border-color:#62e0ad}.choice{width:100%;text-align:left;margin:5px 0}.choice span{display:block;font-weight:400;font-size:13px}.log{font-size:13px;max-height:100px;overflow:auto}#moves{max-height:160px;overflow:auto;display:flex;gap:6px;flex-wrap:wrap}#moves button{font-size:12px;padding:7px}#game[hidden],#lobby[hidden]{display:none}label{font-size:12px;color:#bac9dc}
</style><main><small>SEOUL LINE / PLAYTEST 0.1</small><h1>서울행 · 증강 윷놀이</h1><div class="muted">친구 또는 AI와 목적지까지 달려가세요.</div><div id="notice"></div><section id="lobby"><p class="muted" style="font-size:13px">카카오톡 등 앱 안에서 열었다면 메뉴에서 Chrome·Safari로 연 뒤 입장하세요. 같은 브라우저에서는 탭을 닫아도 방에 복귀할 수 있습니다.</p><label>닉네임</label><input id="name" maxlength="16" placeholder="승객"><div class="row"><div><label>출발역</label><select id="start"></select></div><div><label>도착역</label><select id="goal"></select></div></div><button class="primary" id="ai" style="margin:8px 0">AI와 1대1 시작</button><button class="primary" id="create">친구 대전 방 만들기</button><hr><input id="code" placeholder="친구 방 코드" maxlength="6"><button class="primary" id="join">친구 방 입장</button></section><div id="game" hidden><section><div class="row"><strong id="room"></strong><button id="share">초대 링크 복사</button><button id="leave">나가기</button></div><div id="route"></div><div id="players"></div><div id="status"></div><button id="begin" class="primary" hidden>경기 시작</button><div id="augment"></div></section><section><div class="row"><strong id="turn"></strong><button id="roll">윷 던지기</button></div><div id="result"></div><div class="row"><button id="p0">말 1</button><button id="p1">말 2</button></div><div id="moves"></div><small>노란 역을 누르거나 위 목록에서 이동할 역을 선택하세요. 확대해서 역 이름을 확인하고 지도를 움직이세요. PC에서는 확대한 지도를 마우스로 잡아끌 수 있습니다. 큰 흰 원은 게임 내 환승역입니다.</small><div class="row" style="margin:8px 0"><button id="zoomOut" aria-label="지도 축소">−</button><button id="zoomFit">전체 보기</button><button id="zoomIn" aria-label="지도 확대">＋</button></div><div id="lineLegend" class="row" style="margin:8px 0;font-size:12px"></div><div class="map" id="mapViewport"><svg id="map" viewBox="0 0 1500 1230" role="img" aria-label="서울 지하철 게임 구간 노선도"></svg></div></section><section><strong>경기 기록</strong><div class="log" id="log"></div></section></div><section class="muted">직선과 45도 연결로 정돈한 서울 지하철 게임 노선도입니다. 회색 점선은 순환 형태를 보여 주는 미포함 구간이며 이동할 수 없습니다. 포함된 역·연결만 이동할 수 있으며 전체 수도권 노선도는 아닙니다. 두 말을 도착시키면 승리. 윷·모·잡기는 추가 턴, 같은 역의 내 말은 자동 업기. 목적지는 지나쳐도 도착 인정. 30라운드 제한. 서버 재시작 시 방이 사라집니다.</section></main><script>
const L=__LINES__, C=__COLORS__, A=__AUGS__, stations=[...new Set(L.flat())], $=id=>document.getElementById(id);
let auth=null,s=null,piece=0,busy=false,selectedPath=null,mapZoom=1;
const PC=['#ff7272','#65b6ff','#ffd46b','#c9a1ff'];
// Default octilinear transit diagram. Previous geographic renderer is preserved
// in archive/geographic-map.html (not served). Game edges remain defined by L.
const coords={
 '홍대입구':[200,350],'신촌':[260,290],'이대':[320,230],'아현':[400,230],
 '충정로':[480,230],'시청':[560,230],'을지로입구':[640,230],'을지로3가':[720,230],
 '을지로4가':[800,230],'동대문역사문화공원':[900,230],'신당':[980,230],
 '상왕십리':[1060,230],'왕십리':[1140,310],'한양대':[1200,370],'뚝섬':[1260,430],
 '성수':[1320,490],'건대입구':[1320,570],'구의':[1320,650],'강변':[1320,730],
 '잠실나루':[1240,810],'잠실':[1160,890],'잠실새내':[1080,970],
 '종합운동장':[1000,1050],'삼성':[900,1050],'선릉':[800,1050],'역삼':[700,1050],
 '강남':[600,1050],'교대':[500,1050],'서초':[420,1050],'방배':[340,1050],'사당':[260,1050],
 '서울역':[520,410],'종각':[640,130],'종로3가':[720,130],'종로5가':[810,130],'동대문':[900,130],
 '경복궁':[540,60],'안국':[630,60],'충무로':[720,330],'동대입구':[800,410],
 '약수':[860,470],'금호':[920,530],'옥수':[920,610],'압구정':[920,750],
 '신사':[740,810],'잠원':[620,870],'고속터미널':[500,930],
 '회현':[600,410],'명동':[660,390],'서대문':[440,150],'광화문':[540,110],
 '청구':[980,390],'신금호':[1060,450],'행당':[1140,450],
 '반포':[600,910],'논현':[700,870],'학동':[800,830],'강남구청':[980,810],
 '청담':[1100,750],'자양':[1240,650],
 '석촌':[1360,1070],'사평':[600,980],'신논현':[700,980],'언주':[800,980],
 '선정릉':[900,980],'삼성중앙':[960,920],'봉은사':[1040,900],
 '삼전':[1120,1070],'석촌고분':[1240,1070]
};
const labelOffsets={
 '경복궁':[0,-19],'안국':[0,-19],'광화문':[-14,4,'end'],
 '서대문':[-14,4,'end'],'시청':[0,27],'종로3가':[0,-20],
 '을지로입구':[0,-20],'을지로3가':[0,27],'을지로4가':[0,-20],
 '동대문역사문화공원':[-12,42,'end'],'신당':[0,-20],
 '왕십리':[-16,4,'end'],'한양대':[-16,5,'end'],'뚝섬':[-16,5,'end'],
 '성수':[-16,5,'end'],'건대입구':[16,5,'start'],'구의':[16,5,'start'],
 '강변':[16,5,'start'],'잠실나루':[16,8,'start'],'잠실':[16,8,'start'],
 '잠실새내':[16,8,'start'],'종합운동장':[-15,32,'end'],
 '충무로':[-16,-14,'end'],'동대입구':[16,-5,'start'],'약수':[-16,5,'end'],
 '금호':[-16,5,'end'],'옥수':[-16,5,'end'],'압구정':[16,6,'start'],
 '잠원':[-16,-10,'end'],'고속터미널':[-16,5,'end'],
 '청구':[0,-20],'신금호':[0,27],'행당':[0,27],
 '논현':[0,27],'학동':[0,27],'강남구청':[0,27],'청담':[0,27],
 '자양':[-12,-19,'end'],'사평':[0,27],'신논현':[0,27],'언주':[0,27],
 '선정릉':[0,27],'삼성중앙':[-12,-10,'end'],'봉은사':[14,5,'start'],
 '삼전':[0,27],'석촌고분':[0,27],'석촌':[14,5,'start']
};
// Insert one 45-degree bend where stations do not share an axis or diagonal.
function transitPoints(points){
 const out=[points[0]];
 for(let i=1;i<points.length;i++){
  const [x,y]=out[out.length-1],[nx,ny]=points[i],dx=nx-x,dy=ny-y;
  if(dx&&dy&&Math.abs(dx)!==Math.abs(dy)){
   const d=Math.min(Math.abs(dx),Math.abs(dy));out.push([x+Math.sign(dx)*d,y+Math.sign(dy)*d]);
  }
  out.push(points[i]);
 }
 return out.map(p=>p.join(',')).join(' ');
}
function el(tag,attrs={},txt){let x=document.createElement(tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(txt!==undefined)x.textContent=txt;return x}
function sv(tag,attrs={},txt){let x=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(txt!==undefined)x.textContent=txt;return x}
stations.sort((a,b)=>a.localeCompare(b,'ko')).forEach(n=>['start','goal'].forEach(k=>$(k).append(el('option',{value:n},n))));
$('start').value='서울역';$('goal').value='잠실';
const requestedRoom=(new URLSearchParams(location.search).get('room')||'').toUpperCase();
$('code').value=requestedRoom;
const STORAGE_KEY='seoul-yut-recovery-v1',TTL=7200000;
let recovery={rooms:{},last:null},refreshing=false,connectionFailed=false;
function validCredential(x){return x&&typeof x.code==='string'&&/^[A-F0-9]{6}$/.test(x.code)&&typeof x.token==='string'&&x.token.length>=20;}
try{
 const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'null');
 if(saved&&saved.rooms&&typeof saved.rooms==='object')recovery=saved;
 for(const [code,item] of Object.entries(recovery.rooms))if(!validCredential(item)||item.code!==code)delete recovery.rooms[code];
 const legacy=JSON.parse(sessionStorage.getItem('yut')||'null');
 if(validCredential(legacy)&&(!requestedRoom||legacy.code===requestedRoom)){
  recovery.rooms[legacy.code]={...legacy,expiresAt:Date.now()+TTL};recovery.last=legacy.code;
 }
 const savedAuth=recovery.rooms[requestedRoom||recovery.last];
 if(savedAuth)auth={code:savedAuth.code,token:savedAuth.token};
 sessionStorage.removeItem('yut');
}catch{recovery={rooms:{},last:null};}
function persistRecovery(){
 try{localStorage.setItem(STORAGE_KEY,JSON.stringify(recovery));return true;}
 catch{$('notice').textContent='이 브라우저는 복귀 정보를 저장하지 못합니다. 경기 중에는 이 탭을 닫지 마세요.';return false;}
}
function remember(expiresAt=Date.now()+TTL){
 if(!auth)return;
 try{const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'null');if(saved?.rooms)recovery=saved;}catch{}
 const old=recovery.rooms[auth.code];
 if(!old||old.token!==auth.token||old.expiresAt!==expiresAt||recovery.last!==auth.code){
  recovery.rooms[auth.code]={...auth,expiresAt};recovery.last=auth.code;persistRecovery();
 }
}
function forgetCurrent(){
 try{const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'null');if(saved?.rooms)recovery=saved;}catch{}
 if(auth){delete recovery.rooms[auth.code];if(recovery.last===auth.code)recovery.last=null;}
 try{sessionStorage.removeItem('yut');}catch{}
 persistRecovery();auth=null;s=null;$('game').hidden=true;$('lobby').hidden=false;
}
persistRecovery();
if(auth)remember(recovery.rooms[auth.code].expiresAt);
async function api(action,extra={}){
 const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...auth,...extra}),signal:AbortSignal.timeout(10000)});
 if(res.status===429)throw Error('요청이 많습니다. 잠시 후 다시 시도하세요.');
 if(!res.headers.get('Content-Type')?.includes('application/json'))throw Error('서버에 연결할 수 없습니다. 잠시 후 다시 시도하세요.');
 const data=await res.json();
 if(!res.ok){const error=Error(data.error||'오류');error.status=res.status;throw error;}
 return data;
}
async function perform(action,extra={}){
 if(busy)return;busy=true;
 try{
  $('notice').textContent='';const v=await api(action,{version:s?.version,...extra});
  if(action==='create'||action==='join'){auth=v;remember();s=null;history.replaceState(null,'','/?room='+auth.code);}
  await refresh(true);
 }catch(e){$('notice').textContent=e.message;}
 finally{busy=false;}
}
async function refresh(force=false){
 if(!auth||refreshing||busy&&!force)return;
 refreshing=true;const credential=auth;
 try{
  const v=await api('state');if(auth!==credential)return;
  remember(v.expiresAt);
  if(connectionFailed){$('notice').textContent='다시 연결됐습니다.';connectionFailed=false;}
  if(!s||v.version!==s.version||force){s=v;render();}
 }catch(e){
  if(auth!==credential)return;
  if(e.status===400){forgetCurrent();$('notice').textContent='방이 만료됐거나 복귀할 수 없습니다. 새 방을 만들거나 초대 링크로 입장하세요.';}
  else{connectionFailed=true;$('notice').textContent='연결을 확인하고 있습니다. 인터넷이 돌아오면 자동으로 복귀합니다.';}
 }finally{refreshing=false;}
}
window.addEventListener('online',()=>refresh(true));
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh(true);});
window.addEventListener('pageshow',()=>refresh(true));
function btn(text,fn,cls=''){let b=el('button',{class:cls},text);b.onclick=fn;return b}
function render(){if(!s)return;$('lobby').hidden=true;$('game').hidden=false;$('room').textContent=(s.mode==='ai'?'AI 연습 · ':'방 ')+s.code;$('share').hidden=s.mode==='ai';$('route').textContent=s.start+' → '+s.goal+' · '+s.round+'라운드';let me=s.players[s.me];$('players').replaceChildren(...s.players.map((p,i)=>{let d=el('div',{class:'player '+(s.turn===i?'active':'')});d.append(el('strong',{style:'color:'+PC[i]},p.name+(i===s.me?' (나)':'')),el('div',{},p.pos.map(x=>x===null?'완주':x).join(' / ')),el('small',{},p.aug.map(x=>A[x][0]).join(' · ')));return d}));
$('begin').hidden=s.started||s.me!==0;$('begin').disabled=s.players.length<2;$('status').textContent=s.winner!==null?(s.winner<0?'라운드 제한 · 무승부':s.players[s.winner].name+' 승리!'):s.started?(s.waitingForAugments?'증강 선택을 기다리는 중입니다.':s.players[s.turn].bot?'AI가 이동을 고르고 있습니다.':''): '친구가 들어오면 시작하세요.';
$('augment').replaceChildren();if(me.choices?.length){$('augment').append(el('h3',{},'증강 3택 1'));me.choices.forEach(n=>{let b=btn(A[n][0],()=>perform('augment',{n}),'choice');b.append(el('span',{},A[n][1]));$('augment').append(b)})}
$('turn').textContent=s.started?s.players[s.turn].name+'의 턴':'대기 중';$('roll').disabled=!s.started||s.turn!==s.me||s.roll!==0||s.winner!==null||s.waitingForAugments;$('result').textContent=s.roll?'결과: '+['','도','개','걸','윷','모'][s.roll]+' ('+s.roll+')':'윷을 던지세요';
for(let i=0;i<2;i++){let b=$('p'+i);b.textContent='말 '+(i+1)+' · '+(me.pos[i]===null?'완주':me.pos[i]||'대기');b.disabled=me.pos[i]===null||!s.moves.length;b.style.outline=piece===i?'2px solid #62e0ad':'none'}
if(me.pos[piece]===null)piece=1-piece;
let available=s.moves[piece]||{};$('moves').replaceChildren(...Object.keys(available).sort().map(n=>btn(n,()=>perform('move',{piece,dest:n}))));draw(available);setMapZoom(mapZoom);$('log').replaceChildren(...s.log.slice().reverse().map(x=>el('div',{},x)))}
function setMapZoom(next,reset=false){
 const box=$('mapViewport'),map=$('map'),oldWidth=map.getBoundingClientRect().width;
 if(!box.clientWidth)return;
 const cx=(box.scrollLeft+box.clientWidth/2)/(oldWidth||1),cy=(box.scrollTop+box.clientHeight/2)/(oldWidth||1);
 mapZoom=Math.max(1,Math.min(4,next));
 const width=Math.min(box.clientWidth,innerHeight*.60*1500/1230)*mapZoom;
 map.style.width=width+'px';
 box.classList.toggle('can-pan',mapZoom>1);
 box.scrollLeft=reset?0:cx*width-box.clientWidth/2;
 box.scrollTop=reset?0:cy*width-box.clientHeight/2;
 $('zoomOut').disabled=mapZoom<=1;$('zoomIn').disabled=mapZoom>=4;
}
$('zoomIn').onclick=()=>setMapZoom(mapZoom+.5);
$('zoomOut').onclick=()=>setMapZoom(mapZoom-.5);
$('zoomFit').onclick=()=>setMapZoom(1,true);
window.addEventListener('resize',()=>setMapZoom(mapZoom));
// Capture only after a real drag: an ordinary press/release still selects a station.
const mapViewport=$('mapViewport');let mapDrag=null,suppressMapClick=false;
mapViewport.addEventListener('pointerdown',e=>{
 if(e.pointerType!=='mouse'||e.button!==0)return;
 suppressMapClick=false;
 if(mapZoom<=1)return;
 const b=mapViewport.getBoundingClientRect();
 if(e.clientX>=b.left+mapViewport.clientWidth||e.clientY>=b.top+mapViewport.clientHeight)return;
 mapDrag={id:e.pointerId,x:e.clientX,y:e.clientY,left:mapViewport.scrollLeft,top:mapViewport.scrollTop,moved:false};
 e.preventDefault();
});
window.addEventListener('pointermove',e=>{
 if(!mapDrag||mapDrag.id!==e.pointerId)return;
 const dx=e.clientX-mapDrag.x,dy=e.clientY-mapDrag.y;
 if(!mapDrag.moved&&Math.hypot(dx,dy)<5)return;
 if(!mapDrag.moved){mapDrag.moved=true;suppressMapClick=true;mapViewport.setPointerCapture(e.pointerId);mapViewport.classList.add('dragging');}
 mapViewport.scrollLeft=mapDrag.left-dx;mapViewport.scrollTop=mapDrag.top-dy;
 e.preventDefault();
});
function finishMapDrag(e){
 if(!mapDrag||e.pointerId!==mapDrag.id)return;
 const id=mapDrag.id;mapDrag=null;mapViewport.classList.remove('dragging');
 if(mapViewport.hasPointerCapture(id))mapViewport.releasePointerCapture(id);
}
window.addEventListener('pointerup',finishMapDrag);
window.addEventListener('pointercancel',finishMapDrag);
mapViewport.addEventListener('lostpointercapture',finishMapDrag);
window.addEventListener('blur',()=>{mapDrag=null;mapViewport.classList.remove('dragging');});
mapViewport.addEventListener('click',e=>{
 if(suppressMapClick){suppressMapClick=false;e.preventDefault();e.stopImmediatePropagation();}
},true);
// Draw separate track layers: a crossing without a station circle is not a transfer.
function draw(av){
 const m=$('map');m.replaceChildren();
 m.append(sv('rect',{width:1500,height:1230,fill:'#ffffff'}));
 // Quiet angular river and a noninteractive context line, separate from game tracks.
 m.append(sv('path',{d:'M0 660 L260 660 L380 780 L760 780 L960 580 L1100 580 L1380 860 L1500 860',fill:'none',stroke:'#e4f2f8','stroke-width':30}));
 m.append(sv('text',{x:450,y:765,style:'font-size:18px;fill:#91adbc;stroke:none'},'한강'));
 m.append(sv('polyline',{points:'200,350 140,410 140,930 260,1050',fill:'none',stroke:'#bac2ca','stroke-width':4,'stroke-dasharray':'9 9','stroke-linejoin':'round'}));
 m.append(sv('text',{x:162,y:650,transform:'rotate(-90 162 650)',style:'font-size:18px;fill:#8a949f;stroke:white'},'2호선 미포함 구간 · 이동 불가'));
 m.append(sv('text',{x:90,y:1188,style:'font-size:17px;fill:#697b8c;stroke:none'},'실선: 게임 이동 구간    회색 점선: 미포함 구간(형태 안내)    큰 원: 게임 내 환승역'));
 L.forEach((line,j)=>{
  const points=[];
  line.forEach(n=>{
   // Parallel routes retain separate tracks; crossings alone are not transfers.
   if(j===4&&n==='종로3가')points.push([560,90],[680,90]);
   if(j===4&&n==='동대문역사문화공원')points.push([820,250],[880,250]);
   if(j===4&&n==='청구')points.push([920,250],[920,330]);
   if(j===3&&n==='동대문역사문화공원')points.push([740,310],[820,310]);
   if(j===2&&n==='신사')points.push([860,750],[800,810]);
   if(j===2&&n==='잠원')points.push([680,810]);
   points.push(coords[n]);
  });
  const path=transitPoints(points);
  m.append(sv('polyline',{points:path,fill:'none',stroke:'#ffffff','stroke-width':9,'stroke-linejoin':'round','stroke-linecap':'round'}));
  m.append(sv('polyline',{'data-line':j+1,points:path,fill:'none',stroke:C[j],'stroke-width':4,'stroke-linejoin':'round','stroke-linecap':'round'}));
 });
 stations.forEach(n=>{
  const [x,y]=coords[n],transfer=L.filter(l=>l.includes(n)).length>1;
  const g=sv('g',{'data-station':n,class:'station'});
  if(av[n])g.append(sv('circle',{cx:x,cy:y,r:18,fill:'#ffe985',stroke:'#b18300','stroke-width':2}));
  g.append(sv('circle',{cx:x,cy:y,r:transfer?9:4,fill:'#fff',stroke:transfer?'#34465a':'#617186','stroke-width':transfer?2.5:1.5}));
  const [dx,dy,anchor]=labelOffsets[n]||[0,-18,'middle'];
  const label=sv('text',{x:x+dx,y:y+dy,'text-anchor':anchor||'middle'});
  if(n==='동대문역사문화공원'){
   label.append(sv('tspan',{x:x+dx,dy:0},'동대문역사'),sv('tspan',{x:x+dx,dy:20},'문화공원'));
  }else label.textContent=n;
  g.append(label);
  if(n===s.start||n===s.goal){
   g.append(sv('rect',{x:x-25,y:y+12,width:50,height:22,rx:5,fill:n===s.start?'#17836a':'#cf4260'}));
   g.append(sv('text',{x,y:y+28,'text-anchor':'middle',style:'font-size:14px;fill:white;stroke:none'},n===s.start?'출발':'도착'));
  }
  let count=0;
  s.players.forEach((p,i)=>p.pos.forEach(z=>{if(z===n){g.append(sv('circle',{cx:x-12+count*14,cy:y-12,r:9,fill:PC[i],stroke:'#243247','stroke-width':2}));count++;}}));
  g.append(sv('circle',{cx:x,cy:y,r:24,class:'hit'}));
  if(av[n])g.onclick=()=>perform('move',{piece,dest:n});
  m.append(g);
 });
}
L.forEach((_,i)=>$('lineLegend').append(el('span',{style:'flex:0 0 auto;border-radius:12px;padding:3px 8px;background:'+C[i]+';color:white'},(i+1)+'호선')));
$('ai').onclick=()=>perform('create',{mode:'ai',name:$('name').value,start:$('start').value,goal:$('goal').value});$('create').onclick=()=>perform('create',{name:$('name').value,start:$('start').value,goal:$('goal').value});$('join').onclick=()=>{const code=$('code').value.trim().toUpperCase(),saved=recovery.rooms[code];if(validCredential(saved)){auth={code:saved.code,token:saved.token};s=null;refresh(true);}else perform('join',{name:$('name').value,code});};$('begin').onclick=()=>perform('start');$('roll').onclick=()=>perform('roll');$('p0').onclick=()=>{piece=0;render()};$('p1').onclick=()=>{piece=1;render()};$('share').onclick=async()=>{let url=location.origin+'/?room='+s.code;try{await navigator.clipboard.writeText(url);$('notice').textContent='초대 링크 복사 완료'}catch{$('notice').textContent=url}};$('leave').onclick=()=>{forgetCurrent();history.replaceState(null,'','/');$('notice').textContent='이 브라우저의 방 복귀 정보를 지웠습니다.';};setInterval(refresh,1000);refresh();
</script></html>'''.replace('__LINES__',json.dumps(LINES,ensure_ascii=False)).replace('__COLORS__',json.dumps(COLORS)).replace('__AUGS__',json.dumps(A,ensure_ascii=False))
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if urlparse(self.path).path not in ('/','/health'):self.send_error(404);return
  b=(HTML if urlparse(self.path).path=='/' else 'ok').encode()
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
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
