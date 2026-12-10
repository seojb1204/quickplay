/* global refresh, s, L, busy */
import { chromium } from '@playwright/test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { spawn } from 'node:child_process';

const base = process.argv[2] || 'http://127.0.0.1:8765';
const server = !process.argv[2] ? spawn(process.env.PYTHON || 'python',['-u','prototypes/subway_yut/server.py'],{env:{...process.env,HOST:'127.0.0.1',PORT:'8765'},windowsHide:true,stdio:'inherit'}) : null;
if(server){
 server.on('error',console.error);
 let ready=false;
 for(let i=0;i<50;i++){try{await fetch(base+'/health',{signal:AbortSignal.timeout(1000)});ready=true;break;}catch{if(server.exitCode!==null)throw Error('Server exited: '+server.exitCode);await new Promise(r=>setTimeout(r,100));}}
 if(!ready){server.kill();throw Error('Local server readiness failed');}
}
const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH});
const errors=[];
const contexts=await Promise.all([browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true}),browser.newContext({viewport:{width:360,height:800},isMobile:true,hasTouch:true})]);
try {
 const pages=await Promise.all(contexts.map(c=>c.newPage()));
 const settled=async()=>{for(const p of pages)if(p.url()!=='about:blank')await p.waitForFunction(()=>!busy);};
 for(const p of pages)p.on('pageerror',e=>errors.push(e.message));
 await pages[0].goto(base);
 await pages[0].locator('#name').fill('검증 A');
 await pages[0].locator('#create').tap();
 await pages[0].locator('#game').waitFor({state:'visible'});
 const code=(await pages[0].locator('#room').innerText()).replace('방 ','');
 await pages[0].locator('#share').tap();
 await pages[1].goto(`${base}/?room=${code}`);
 assert.equal(await pages[1].locator('#code').inputValue(),code);
 await pages[1].locator('#name').fill('검증 B');
 await pages[1].locator('#join').tap();
 await pages[1].locator('#game').waitFor({state:'visible'});
 await pages[0].locator('#begin').tap();
 for(const p of pages){await p.locator('.choice').first().waitFor();assert.equal(await p.locator('.choice').count(),3);await p.locator('.choice').first().tap();}
 await pages[1].reload();
 await pages[1].locator('#game').waitFor({state:'visible'});
 assert.equal(await pages[1].locator('#room').innerText(),`방 ${code}`);
 await fs.mkdir('test-results/subway-yut',{recursive:true});
 let winner=null,steps=0;
 for(;steps<400;steps++){
   await new Promise(r=>setTimeout(r,800));
   await settled();
   if(steps===10){
     await contexts[1].setOffline(true);
     await pages[1].evaluate(()=>refresh(true));
     await contexts[1].setOffline(false);
     await pages[1].reload();
     await pages[1].locator('#game').waitFor({state:'visible'});
     assert.equal(await pages[1].locator('#room').innerText(),`방 ${code}`);
   }
   for(const p of pages)await p.evaluate(()=>refresh(true));
   const state=await pages[0].evaluate(()=>s);
   if(state.winner!==null){winner=state.winner;break;}
   for(const p of pages)if(await p.locator('.choice').count())await p.locator('.choice').first().tap();
   await settled();
   const current=pages[state.turn];
   await current.evaluate(()=>refresh(true));
   const v=await current.evaluate(()=>s);
   if(v.winner!==null)continue;
   if(v.players[v.me].choices.length)continue;
   if(!v.roll){await current.locator('#roll').tap();await settled();continue;}
   // Select a legal destination nearest the goal, using only browser-visible map data.
   const choice=await current.evaluate(()=>{
     const edges={};for(const line of L)for(let i=1;i<line.length;i++){(edges[line[i-1]]??=[]).push(line[i]);(edges[line[i]]??=[]).push(line[i-1]);}
     const distances={[s.goal]:0}, queue=[s.goal];for(const n of queue)for(const x of edges[n]||[])if(distances[x]===undefined){distances[x]=distances[n]+1;queue.push(x);}
     return s.moves.flatMap((m,i)=>Object.keys(m).map(dest=>({piece:i,dest,d:distances[dest]}))).sort((a,b)=>a.d-b.d)[0];
   });
   if(!choice)throw Error('Rolled without a legal move');
   await current.locator(`#p${choice.piece}`).tap();
   if(steps>4 && steps<10)await current.screenshot({path:`test-results/subway-yut/mobile-${steps}.png`,fullPage:true});
   await current.locator('#moves button').filter({hasText:new RegExp(`^${choice.dest}$`)}).tap();
   await settled();
 }
 assert.notEqual(winner,null,'Game must finish');
 for(const p of pages){await p.evaluate(()=>refresh(true));assert.equal(await p.evaluate(()=>s.winner),winner);assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'No page overflow');}
 await pages[0].screenshot({path:'test-results/subway-yut/final.png',fullPage:true});
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({base,steps,winner,mobileWidths:[390,360],reload:true,offlineReconnect:steps>10,invite:true,pageErrors:errors}));
} finally {await browser.close();server?.kill();}
