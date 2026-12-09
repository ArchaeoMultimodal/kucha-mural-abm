// Optional developer smoke test: node tests/check_report_browser.mjs results/<run>
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {setTimeout as sleep} from "node:timers/promises";

const report=path.resolve(process.argv[2],"report.html");
const html=fs.readFileSync(report);
const server=http.createServer((q,res)=>{
  if(q.url!=="/report.html"){res.writeHead(404);res.end();return;}
  res.writeHead(200,{"Content-Type":"text/html; charset=utf-8"});res.end(html);
});
server.listen(0,"127.0.0.1");await once(server,"listening");
const url="http://127.0.0.1:"+server.address().port+"/report.html";
const profile=fs.mkdtempSync(path.join(path.dirname(report),".browser-test-"));
const chrome=spawn(process.env.CHROME_BIN||"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
 ["--headless","--remote-debugging-port=0","--disable-background-networking","--no-first-run","--no-default-browser-check",
  "--user-data-dir="+profile,url],{stdio:"ignore"});
let ws;
try{
 let port;
 for(let i=0;i<60&&!port;i++){
  try{port=fs.readFileSync(path.join(profile,"DevToolsActivePort"),"utf8").split("\n")[0];}catch{await sleep(100);}
 }
 assert.ok(port,"headless Chrome starts");
 let tab;
 for(let i=0;i<50&&!tab;i++){
  tab=(await fetch("http://127.0.0.1:"+port+"/json/list").then(x=>x.json())).find(x=>x.url===url);
  if(!tab)await sleep(100);
 }
 assert.ok(tab,"report tab loads");
 ws=new WebSocket(tab.webSocketDebuggerUrl);await once(ws,"open");
 let seq=0;const pending=new Map();
 ws.addEventListener("message",e=>{const m=JSON.parse(e.data);if(m.id){const [resolve,reject]=pending.get(m.id);pending.delete(m.id);m.error?reject(m.error):resolve(m.result);}});
 function send(method,params={}){return new Promise((res,rej)=>{pending.set(++seq,[res,rej]);ws.send(JSON.stringify({id:seq,method,params}));});}
 async function evalUI(expression){const r=await send("Runtime.evaluate",{expression,returnByValue:true});assert.ok(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value;}
 for(let i=0;i<35;i++){
  if(await evalUI("document.querySelectorAll('#replay-run option').length>0"))break;
  await sleep(100);
 }
 assert.equal(await evalUI("document.querySelectorAll('#replay-run option').length"),6);
 assert.equal(await evalUI("document.querySelector('#replay-time').textContent"),"第 0 / 71 步");
 await evalUI("document.querySelector('#replay-next').click()");
 assert.equal(await evalUI("document.querySelector('#replay-time').textContent"),"第 1 / 71 步");
 await evalUI("document.querySelector('#replay-back').click()");
 assert.equal(await evalUI("document.querySelector('#replay-time').textContent"),"第 0 / 71 步");
 await evalUI("document.querySelector('#replay-play').click()");
 await sleep(600);
 await evalUI("document.querySelector('#replay-play').click()");
 const paused=await evalUI("Number(document.querySelector('#replay-step').value)");
 assert.ok(paused>=1);
 await sleep(520);
 assert.equal(await evalUI("Number(document.querySelector('#replay-step').value)"),paused);
 await evalUI("let s=document.querySelector('#replay-step');s.value=71;s.dispatchEvent(new Event('input'))");
 assert.equal(await evalUI("document.querySelector('#replay-next').disabled"),true);
 assert.match(await evalUI("document.querySelector('#replay-workshops').textContent"),/克孜尔石窟/);
 await evalUI("let a=document.querySelector('#replay-run');a.selectedIndex=4;a.dispatchEvent(new Event('change'))");
 assert.equal(await evalUI("document.querySelector('#replay-inventory').children.length"),2);
 assert.equal(await evalUI("document.querySelector('#replay-time').textContent"),"第 0 / 71 步");
 assert.equal(await evalUI("document.querySelector('#replay-error').hidden"),true);
 await send("Emulation.setDeviceMetricsOverride",{width:390,height:850,deviceScaleFactor:1,mobile:true});
 assert.equal(await evalUI("document.documentElement.scrollWidth<=innerWidth"),true);
 await evalUI("location.hash='#replay'");
 const mobile=await send("Page.captureScreenshot",{format:"png"});
 fs.writeFileSync(path.join(path.dirname(report),".replay-mobile-check.png"),Buffer.from(mobile.data,"base64"));
 await send("Emulation.setDeviceMetricsOverride",{width:1280,height:1000,deviceScaleFactor:1,mobile:false});
 await evalUI("let s2=document.querySelector('#replay-step');s2.value=25;s2.dispatchEvent(new Event('input'));document.querySelector('#replay').scrollIntoView()");
 const desktop=await send("Page.captureScreenshot",{format:"png"});
 fs.writeFileSync(path.join(path.dirname(report),".replay-desktop-check.png"),Buffer.from(desktop.data,"base64"));
 console.log("浏览器通过：6组选项、前进/后退、播放/暂停、拖动、情景切换、窄屏。");
}finally{
 if(ws)ws.close();
 if(chrome.exitCode===null && chrome.signalCode===null){chrome.kill();await once(chrome,"exit");}
 server.closeAllConnections();server.close();
 fs.rmSync(profile,{recursive:true,force:true});
}
