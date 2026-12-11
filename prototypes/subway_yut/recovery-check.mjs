/* global s, busy, refresh, coords, stations, mapZoom */
import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
const base=process.argv[2]||'http://127.0.0.1:8765';
const server=process.argv[2]?null:spawn(process.env.PYTHON||'python',['-B','prototypes/subway_yut/server.py'],{env:{...process.env,PORT:'8765'},windowsHide:true,stdio:'ignore'});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH});
try{
 if(server)for(let i=0;i<50;i++){try{await fetch(base+'/health',{signal:AbortSignal.timeout(1000)});break;}catch{await new Promise(r=>setTimeout(r,100));}}
 const a=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
 const b=await browser.newContext({viewport:{width:360,height:800},isMobile:true,hasTouch:true});
 if(process.env.CANDIDATE_HTML)for(const ctx of [a,b])await ctx.route('**/*',async route=>{if(new URL(route.request().url()).pathname==='/')await route.fulfill({contentType:'text/html',body:await fs.readFile(process.env.CANDIDATE_HTML,'utf8')});else await route.continue();});
 let p=await a.newPage();const q=await b.newPage(),errors=[];
 const watch=x=>x.on('pageerror',e=>errors.push(e.message));watch(p);watch(q);
 await p.goto(base);await p.locator('#name').fill('복귀 검사 A');await p.locator('#create').tap();await p.locator('#game').waitFor({state:'visible'});
 const code=await p.evaluate(()=>s.code);
 await q.goto(base+'/?room='+code);await q.locator('#name').fill('복귀 검사 B');await q.locator('#join').tap();await q.locator('#game').waitFor({state:'visible'});
 await p.locator('#begin').tap();
 for(const x of [p,q]){await x.locator('.choice').first().waitFor();await x.locator('.choice').first().tap();await x.waitForFunction(()=>!busy);}
 await new Promise(r=>setTimeout(r,1200));await p.evaluate(()=>refresh(true));
 await p.locator('#roll').tap();await p.waitForFunction(()=>!busy&&s.moves.length>0);
 const destination=await p.locator('#moves button').first().innerText();
 await p.locator('#zoomIn').tap();await p.locator('#zoomIn').tap();
 await p.locator(`[data-station="${destination}"] .hit`).tap();await p.waitForFunction(()=>!busy);
 assert.equal(await p.evaluate(()=>s.players[s.me].pos[0]),destination);
 await p.locator('#zoomFit').tap();
 const expected=await p.evaluate(()=>({me:s.me,pos:s.players[s.me].pos,code:s.code}));
 assert.equal(await p.evaluate(()=>stations.every(n=>coords[n]?.every(Number.isFinite))),true);
 await p.locator('#zoomIn').tap();assert.equal(await p.evaluate(()=>mapZoom),1.5);
 await fs.mkdir('test-results/subway-yut',{recursive:true});await p.screenshot({path:'test-results/subway-yut/map-mobile.png',fullPage:true});
 // A locally stale expiry must not discard a credential while the room still exists.
 await p.evaluate(()=>{const k='seoul-yut-recovery-v1',r=JSON.parse(localStorage.getItem(k));r.rooms[r.last].expiresAt=1;localStorage.setItem(k,JSON.stringify(r));});
 await p.close();p=await a.newPage();watch(p);await p.goto(base+'/?room='+code);await p.locator('#game').waitFor({state:'visible'});
 assert.deepEqual(await p.evaluate(()=>({me:s.me,pos:s.players[s.me].pos,code:s.code})),expected);
 assert.equal(await p.evaluate(()=>s.players.length),2);
 await a.setOffline(true);await p.evaluate(()=>refresh(true));await a.setOffline(false);await p.waitForFunction(()=>document.querySelector('#notice').textContent==='다시 연결됐습니다.');
 await p.reload();await p.locator('#game').waitFor({state:'visible'});assert.equal(await p.evaluate(()=>s.me),0);
 const invalid=await p.evaluate(async code=>(await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'state',code,token:'invalid-token'})})).status,code);assert.equal(invalid,400);
 await p.locator('#leave').tap();await p.reload();assert.equal(await p.locator('#lobby').isVisible(),true);
 assert.equal(await p.evaluate(()=>JSON.parse(localStorage.getItem('seoul-yut-recovery-v1')).rooms[document.querySelector('#code').value]||null),null);
 assert.deepEqual(errors,[]);console.log('PASS: 2 players, move, station coverage, mobile zoom, closed-tab recovery, stale local expiry, offline recovery, reload, invalid token, leave');
}finally{await browser.close();server?.kill();}
