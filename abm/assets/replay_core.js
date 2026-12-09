/* Reconstruct observable, end-of-step states from the recorded event stream. */
const ReplayCore = (() => {
  function buildFrames(steps, events, markets, sites) {
    const buckets = Array.from({length: steps}, () => []);
    for (const e of events) {
      if (!Number.isInteger(e.step) || e.step < 0 || e.step >= steps) throw Error("事件时步越界");
      buckets[e.step].push(e);
    }
    const inventory = new Map(markets.map(id => [id,0]));
    const workshops = new Map(sites.map(id => [id,{ordered:0,pending:0,filled:0,expired:0}]));
    const inTransit = new Map();
    const lots = new Map();
    const pending = new Map();
    const frames = [];
    buckets.forEach((current,i) => {
      for (const e of current) {
        const w = workshops.get(e.site);
        if (e.kind === "dispatch") {
          if (inTransit.has(e.lot) || lots.has(e.lot)) throw Error("发货批次重复");
          inTransit.set(e.lot,e);
        } else if (e.kind === "arrival") {
          const sent = inTransit.get(e.lot);
          if (!sent || sent.market !== e.market || sent.units !== e.units || sent.channel !== e.channel) throw Error("到货没有匹配发货记录");
          inTransit.delete(e.lot);
          lots.set(e.lot,{remaining:e.units,channel:e.channel,market:e.market});
          inventory.set(e.market,inventory.get(e.market)+e.units);
        } else if (e.kind === "order") {
          pending.set(e.order,e.site); w.ordered++; w.pending++;
        } else if (e.kind === "purchase" || e.kind === "expired") {
          if (pending.get(e.order) !== e.site) throw Error("结果没有匹配订单");
          pending.delete(e.order); w.pending--;
          if (e.kind === "purchase") {
            const lot = lots.get(e.lot);
            if (!lot || lot.remaining < e.units || lot.market !== e.market || lot.channel !== e.channel) throw Error("成交没有可用库存");
            lot.remaining -= e.units;
            inventory.set(e.market,inventory.get(e.market)-e.units);
            w.filled++;
          } else w.expired++;
        } else throw Error("未知事件类型");
      }
      frames.push({step:i, inventory:Object.fromEntries(inventory),
                   workshops:Object.fromEntries([...workshops].map(([key,w])=>[key,{...w}])),
                   voyages:[...inTransit.values()], events:current});
    });
    return frames;
  }

  function position(ship, step, edges, points, start) {
    const route=[points[start]];
    let current=start;
    for(const id of ship.path){
      const [a,b]=edges[id];
      if (a!==current && b!==current) throw Error("不连续的路径");
      current=a===current?b:a;
      route.push(points[current]);
    }
    if(route.length===1) return route[0];
    const dist=route.slice(1).map(([x,y],i)=>Math.hypot(x-route[i][0], y-route[i][1]));
    const total=dist.reduce((a,b)=>a+b,0);
    let rem=total*Math.min(1,Math.max(0,(step-ship.step)/(ship.estimated_arrival-ship.step)));
    for(let i=0;i<dist.length;i++){
      if(rem<=dist[i] || i===dist.length-1){
        const [x,y]=route[i], [u,v]=route[i+1], f=dist[i] ? rem/dist[i] : 0;
        return [x+(u-x)*f,y+(v-y)*f];
      }
      rem-=dist[i];
    }
    return route[route.length-1];
  }
  return {buildFrames,position};
})();
if(typeof module !== "undefined") module.exports=ReplayCore;
