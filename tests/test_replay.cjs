const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {buildFrames,position} = require("../abm/assets/replay_core.js");

const small = [
  {kind:"dispatch", step:0, lot:"x", channel:"west", market:"m", units:4, estimated_arrival:2, path:["e"]},
  {kind:"order", step:1, site:"c", order:"a"},
  {kind:"arrival", step:2, lot:"x", channel:"west", market:"m", units:4},
  {kind:"purchase", step:2, site:"c", order:"a", lot:"x", channel:"west", market:"m", units:1},
  {kind:"order", step:3, site:"c", order:"b"},
  {kind:"expired", step:4, site:"c", order:"b"},
];
const frames = buildFrames(5, small, ["m"], ["c"]);
assert.equal(frames[0].voyages.length,1);
assert.equal(frames[1].workshops.c.pending,1);
assert.equal(frames[2].voyages.length,0);
assert.equal(frames[2].inventory.m,3);
assert.deepEqual(frames[4].workshops.c,{ordered:2,pending:0,filled:1,expired:1});
assert.deepEqual(position(small[0],1,{e:["s","m"]},{s:[0,0],m:[10,6]},"s"),[5,3]);
assert.throws(()=>buildFrames(5,small.filter(e=>e.kind!=="arrival"),["m"],["c"]),/库存/);

if(process.argv[2]){
  const dir=process.argv[2];
  const report=fs.readFileSync(path.join(dir,"report.html"),"utf8");
  const data=JSON.parse(report.match(/id="replay-data">([^<]+)<\/script>/)[1]);
  const original=fs.readFileSync(path.join(dir,"event_trace.jsonl"),"utf8").trimEnd().split("\n").filter(Boolean).map(JSON.parse);
  const ledger=JSON.parse(fs.readFileSync(path.join(dir,"experiment.json"),"utf8"));
  const sites=fs.readFileSync(path.join(dir,"site_runs.tsv"),"utf8").trimEnd().split("\n").slice(1).map(l=>l.split("\t"));
  for(const r of data.runs) {
    assert.deepEqual(r.events,original.filter(e=>e.scenario===r.scenario&&e.friction===r.friction&&String(e.seed)===data.seed));
    const last=buildFrames(data.steps,r.events,r.markets,data.sites).at(-1);
    const recorded=ledger.runs.find(x=>x.scenario===r.scenario&&x.friction===r.friction&&String(x.seed)===data.seed).ledger;
    assert.equal(Object.values(last.inventory).reduce((a,b)=>a+b,0),Object.values(recorded).reduce((a,b)=>a+b.stock,0));
    assert.equal(last.voyages.reduce((a,b)=>a+b.units,0),Object.values(recorded).reduce((a,b)=>a+b.in_transit,0));
    for(const [id,s] of Object.entries(last.workshops)){
      const row=sites.find(x=>x[0]===r.scenario&&x[1]===data.seed&&Number(x[2])===r.friction&&x[3]===id);
      assert.deepEqual([s.ordered,s.filled,s.expired,s.pending],row.slice(4,8).map(Number));
    }
  }
  console.log(data.runs.length+" 组回放均与原日志、最后时步库存及逐工坊台账吻合。");
}
