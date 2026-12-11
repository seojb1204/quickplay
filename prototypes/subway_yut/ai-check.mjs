/* global s, busy, refresh, L, $ */
import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const base=process.argv[2]||'http://127.0.0.1:8766';
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH});
try{
 const context=await browser.newContext({viewport:{width:1280,height:900}});
 let p=await context.newPage();const errors=[];
 const watch=page=>page.on('pageerror',e=>errors.push(e.message));watch(p);
 await p.goto(base);await p.locator('#name').fill('AI 검증');await p.locator('#ai').click();
 await p.locator('.choice').first().waitFor();assert.equal(await p.locator('#share').isVisible(),false);
 assert.equal(await p.evaluate(()=>s.players.length),2);assert.equal(await p.evaluate(()=>s.players[1].bot),true);
 await p.locator('.choice').first().click();await p.waitForFunction(()=>!busy&&!s.waitingForAugments);
 await p.locator('#roll').click();await p.waitForFunction(()=>!busy&&s.moves.length>0);
 await p.locator('#zoomIn').click();await p.locator('#zoomIn').click();await p.locator('#zoomIn').click();
 const dest=await p.locator('#moves button').first().innerText();
 const target=p.locator(`[data-station="${dest}"] .hit`);await target.scrollIntoViewIfNeeded();
 const hit=await target.boundingBox(),box=await p.locator('#mapViewport').boundingBox();
 const x=hit.x+hit.width/2,y=hit.y+hit.height/2;
 const before=await p.evaluate(()=>({version:s.version,pos:s.players[0].pos,scroll:[$('mapViewport').scrollLeft,$('mapViewport').scrollTop]}));
 // Start on a legal station, drag, and release outside the viewport.
 await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(box.x-30,box.y-30,{steps:12});await p.mouse.up();
 const after=await p.evaluate(()=>({version:s.version,pos:s.players[0].pos,scroll:[$('mapViewport').scrollLeft,$('mapViewport').scrollTop]}));
 assert.notDeepEqual(after.scroll,before.scroll,'Dragging scrolls the map');
 assert.deepEqual(after.pos,before.pos,'Drag must not move a piece');assert.equal(after.version,before.version);
 await target.click();await p.waitForFunction(()=>!busy);assert.equal(await p.evaluate(()=>s.players[0].pos[0]),dest);
 await p.locator('#zoomFit').click();
 const room=await p.evaluate(()=>s.code);await p.close();p=await context.newPage();watch(p);
 await p.goto(base+'/?room='+room);await p.locator('#game').waitFor({state:'visible'});assert.equal(await p.evaluate(()=>s.me),0);
 let winner=null,steps=0;
 for(;steps<500;steps++){
  await p.waitForTimeout(850);await p.waitForFunction(()=>!busy);await p.evaluate(()=>refresh(true));
  const state=await p.evaluate(()=>s);if(state.winner!==null){winner=state.winner;break;}
  if(state.players[0].choices.length){await p.locator('.choice').first().click();continue;}
  if(state.waitingForAugments||state.turn!==0)continue;
  if(!state.roll){await p.locator('#roll').click();continue;}
  const move=await p.evaluate(()=>{
   const edges={};for(const line of L)for(let i=1;i<line.length;i++){(edges[line[i-1]]??=[]).push(line[i]);(edges[line[i]]??=[]).push(line[i-1]);}
   const d={[s.goal]:0},q=[s.goal];for(const n of q)for(const x of edges[n]||[])if(d[x]===undefined){d[x]=d[n]+1;q.push(x);}
   return s.moves.flatMap((m,i)=>Object.keys(m).map(dest=>({piece:i,dest,d:d[dest]}))).sort((a,b)=>a.d-b.d)[0];
  });
  assert.ok(move);await p.locator(`#p${move.piece}`).click();await p.locator('#moves button').getByText(move.dest,{exact:true}).click();
 }
 assert.notEqual(winner,null);assert.deepEqual(errors,[]);
 await fs.mkdir('test-results/subway-yut',{recursive:true});await p.screenshot({path:'test-results/subway-yut/ai-final.png',fullPage:true});
 console.log(JSON.stringify({aiGame:true,winner,steps,mouseDrag:true,dragDoesNotMovePiece:true,stationClick:true,closedTabRecovery:true,pageErrors:errors}));
}finally{await browser.close();}
