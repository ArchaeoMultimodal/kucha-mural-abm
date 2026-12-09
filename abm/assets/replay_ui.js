(() => {
  const root=document.getElementById("replay"), get=id=>root.querySelector("#replay-"+id);
  const data=JSON.parse(get("data").textContent);
  const select=get("run"), speed=get("speed"), time=get("time"), slider=get("step");
  const play=get("play"), back=get("back"), next=get("next"), map=get("map");
  const inventory=get("inventory"), workshops=get("workshops"), events=get("events");
  const svgNS="http://www.w3.org/2000/svg";
  const name=id=>data.nodes[id]?.name ?? id;
  const sourceLabel=id=>id==="west"?"西向":"未知矿源渠道";
  const ids=Object.keys(data.nodes);
  const constants={left:117,right:795,top:62,bottom:239};
  const lo=Math.min(...ids.map(id=>data.nodes[id].xy[0]));
  const hi=Math.max(...ids.map(id=>data.nodes[id].xy[0]));
  const sn=Math.min(...ids.map(id=>data.nodes[id].xy[1]));
  const nn=Math.max(...ids.map(id=>data.nodes[id].xy[1]));
  const points=Object.fromEntries(ids.map(id=>{
    const [lon,lat]=data.nodes[id].xy;
    return [id,[constants.left+(lon-lo)/Math.max(.01,hi-lo)*(constants.right-constants.left),
                constants.bottom-(lat-sn)/Math.max(.01,nn-sn)*(constants.bottom-constants.top)]];
  }));
  const landLabels={sar:[125,262],kashgar:[405,160],aksu:[618,42],kuqa:[797,41],
                    kizil:[742,104],kumtura:[796,137]};
  function svg(tag,attrs,parent=map,label){
    const n=document.createElementNS(svgNS,tag);
    for(const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
    if(label) n.textContent=label;
    parent.append(n);
    return n;
  }
  function row(body,values){
    const tr=document.createElement("tr");
    for(const x of values){
      const td=document.createElement("td");td.textContent=x;tr.append(td);
    }
    body.append(tr);
  }
  function edgeLine(id,cls,parent){
    const [a,b]=data.edges[id], [[x1,y1],[x2,y2]]=[points[a],points[b]];
    svg("line",{x1,y1,x2,y2,class:cls},parent);
  }
  function labelEvent(e){
    switch(e.kind){
      case "dispatch": return `发货｜${sourceLabel(e.channel)} · ${e.lot} · ${e.units} 单位 → ${name(e.market)}（预计第 ${e.estimated_arrival} 步到）`;
      case "arrival": return `到货｜${e.lot} · ${e.units} 单位入库 → ${name(e.market)}`;
      case "order": return `下单｜${name(e.site)} · ${e.order} · 预算 ${e.budget}`;
      case "purchase": return `成交｜${name(e.site)}从${name(e.market)}购买 1 单位 · ${e.lot} → ${e.order} · 含接入价 ${e.price}`;
      case "expired": return `过期｜${name(e.site)} · ${e.order} 未买到`;
      default: return "";
    }
  }
  function paintMap(frame){
    map.replaceChildren();
    const bg=svg("g",{"aria-hidden":"true"});
    const shownMarkets=new Set(run.markets);
    for(const id of Object.keys(data.edges)) edgeLine(id,"route",bg);
    const sales=new Set(frame.events.filter(e=>e.kind==="purchase").flatMap(e=>e.path));
    for(const id of sales) edgeLine(id,"sale",bg);
    ids.forEach(id=>{
      const [x,y]=points[id], [tx,ty]=landLabels[id]??[x+10,y-10];
      const col="currentColor";
      const mark= id=== "sar" ? svg("circle",{cx:x,cy:y,r:5,fill:"none",stroke:col,"stroke-width":2},bg)
        : data.sites.includes(id) ? svg("path",{d:`M${x},${y-6}l5.5,10h-11z`,fill:col},bg)
        : svg("rect",{x:x-4,y:y-4,width:8,height:8,fill:shownMarkets.has(id)?col:"var(--paper)",
                      stroke:col,"stroke-width":1.5},bg);
      svg("title",{},mark,name(id));
      svg("line",{x1:x,y1:y,x2:tx,y2:ty-4,stroke:"var(--line)"},bg);
      svg("text",{x:tx,y:ty,fill:col,"font-size":15,"paint-order":"stroke",stroke:"var(--paper)",
                  "stroke-width":3,"stroke-linejoin":"round","text-anchor":"middle"},bg,name(id));
    });
    let batch=0;
    for(const ship of frame.voyages){
      const [x,y]=ReplayCore.position(ship,frame.step,data.edges,points,data.sources[ship.channel]);
      const attrs={fill:ship.channel==="west"?"var(--west)":"var(--unknown)",stroke:"var(--paper)",
                   "stroke-width":1.3,"data-lot":ship.lot};
      const mark=ship.channel==="west"?svg("circle",{cx:x,cy:y,r:4+Math.min(2,ship.units/3),...attrs},bg)
               :svg("path",{d:`M${x},${y-5.5}l5.5,5.5 -5.5,5.5 -5.5,-5.5z`,...attrs},bg);
      svg("title",{},mark,`${ship.lot} · ${ship.units} 单位 · 预计第 ${ship.estimated_arrival} 步到`);
      batch++;
    }
    map.setAttribute("aria-label",`第 ${frame.step} 步，${batch} 批在途。`);
  }
  let frames=[], run, cursor=0, timer=0;
  function stop(){
    if(timer)clearInterval(timer);
    timer=0;play.textContent="播放";
  }
  function paint(){
    const frame=frames[cursor];
    slider.value=String(cursor);
    slider.setAttribute("aria-valuetext",`第 ${cursor} 步，共 ${frames.length} 步（从 0 编号）`);
    time.textContent=`第 ${cursor} / ${frames.length-1} 步`;
    back.disabled=cursor===0;next.disabled=cursor===frames.length-1;
    paintMap(frame);
    inventory.replaceChildren();workshops.replaceChildren();events.replaceChildren();
    get("shipping").textContent=`在途 ${frame.voyages.length} 批 · ${frame.voyages.reduce((sum,x)=>sum+x.units,0)} 单位；本步成交 ${frame.events.filter(x=>x.kind==="purchase").length} 单位`;
    for(const id of run.markets){
      const received=frame.events.filter(x=>x.kind==="arrival"&&x.market===id).reduce((sum,x)=>sum+x.units,0);
      row(inventory,[name(id),received,frame.inventory[id]]);
    }
    for(const id of data.sites){
      const w=frame.workshops[id];
      row(workshops,[name(id),w.ordered,w.pending,w.filled,w.expired]);
    }
    get("events-title").textContent=`本步事件（${frame.events.length}）`;
    const lines=frame.events.length ? frame.events.map(labelEvent) : ["本步没有记录事件。"];
    for(const text of lines){
      const li=document.createElement("li");li.textContent=text;events.append(li);
    }
  }
  function choose(){
    stop();
    run=data.runs[Number(select.value)];
    frames=ReplayCore.buildFrames(data.steps,run.events,run.markets,data.sites);
    slider.max=String(frames.length-1);
    cursor=0;paint();
    play.disabled=frames.length<2;
  }
  function advance(delta){
    cursor=Math.max(0,Math.min(frames.length-1,cursor+delta));paint();
    if(cursor===frames.length-1)stop();
  }
  function start(){
    timer=setInterval(()=>advance(1),Number(speed.value));
    play.textContent="暂停";
  }
  play.addEventListener("click",()=>{
    if(timer){stop();return;}
    if(cursor===frames.length-1){cursor=0;paint();}
    start();
  });
  speed.addEventListener("change",()=>{if(timer){stop();start();}});
  select.addEventListener("change",choose);
  back.addEventListener("click",()=>{stop();advance(-1);});
  next.addEventListener("click",()=>{stop();advance(1);});
  slider.addEventListener("input",()=>{stop();cursor=Number(slider.value);paint();});
  try {
    data.runs.forEach((r,i)=>select.add(new Option(`${r.label} · 摩擦 ${r.friction}`,String(i))));
    const normal=data.runs.findIndex(r=>r.friction===1);
    if(normal>=0)select.value=String(normal);
    choose();
  } catch(e){
    stop();
    const msg=get("error");msg.hidden=false;msg.textContent="无法回放："+e.message;
    throw e;
  }
})();
