"""离散时间 ABM。仅分销规则为主要对照，使用共同的外生随机输入。"""
from collections import Counter
from math import ceil, isfinite
import random
from .agents import Caravan, Lot, Market, Order, Workshop

def run(geo, cfg, scenario, seed, steps, friction=1., trace=False):
    if not 1 <= steps <= 2000 or not isfinite(friction) or not .1 <= friction <= 5:
        raise ValueError("时步须为 1–2000；运输摩擦须为 0.1–5")
    rules = cfg["rules"]
    destinations = cfg["scenarios"][scenario]["markets"]
    market_ids, weights = zip(*destinations)
    if len(set(market_ids)) != len(market_ids) or any(not 0 < w <= 1 for w in weights):
        raise ValueError("分销市场和权重不合法")
    markets = {id_: Market(id_) for id_ in market_ids}
    teams = {spec["id"]: Workshop(spec["id"], spec["site"]) for spec in cfg["teams"]}
    channels = [s["id"] for s in cfg["sources"]]
    if len(set(channels)) != len(channels) or len(teams) != len(cfg["teams"]):
        raise ValueError("工坊或供货渠道 ID 重复")
    costs = {(start, end, season): geo.cost(start, end, season, friction)
             for start, end in set([(s["entry"], m) for s in cfg["sources"] for m in markets] +
                                   [(m, t.site) for m in markets for t in teams.values()])
             for season in range(len(geo.seasons))}
    rng = {s: random.Random(f"{seed}:{s}") for s in ("supply","allocation","delay","demand","ordering")}
    ledger = {ch: Counter(dict.fromkeys(("dispatched","arrived","used","stock","in_transit"), 0))
              for ch in channels}
    fields = ("ordered","filled","expired","open","wait_steps",
              *(f"channel:{ch}" for ch in channels), *(f"market:{m}" for m in markets))
    stats = {t.site: Counter(dict.fromkeys(fields, 0)) for t in teams.values()}
    volumes = Counter()
    outbound = []
    events = []
    def emit(**event):
        if trace:
            events.append(event)
    for step in range(steps):
        season = geo.season(step)
        future = []
        for caravan in outbound:
            lot = caravan.lot
            if caravan.arrival <= step:
                markets[caravan.market].lots.append(lot)
                ledger[lot.channel]["arrived"] += lot.amount
                for route in caravan.path:
                    volumes[route] += lot.amount
                emit(kind="arrival", step=step, lot=lot.id, channel=lot.channel, market=caravan.market,
                     units=lot.amount, path=caravan.path)
            else:
                future.append(caravan)
        outbound = future
        for source in cfg["sources"]:
            offered = rng["supply"].random() < source["chance"]
            quantity = rng["supply"].randint(*source["quantity"])
            market = rng["allocation"].choices(market_ids, weights=weights)[0]
            delayed = rng["delay"].random() < rules["delay_chance_by_season"][season]
            delay_steps = rng["delay"].randint(*rules["delay_extra_steps"])
            if not offered:
                continue
            ch = source["id"]
            cost, path = costs[source["entry"], market, season]
            lot = Lot(f"{ch}:{step}", ch, quantity, round(source["price"]+cost/rules["cargo_cost_per_price_unit"], 2))
            arrival = step + max(1, ceil(cost/rules["cargo_cost_per_step"])) + (delay_steps if delayed else 0)
            outbound.append(Caravan(market, lot, step, arrival, path))
            ledger[ch]["dispatched"] += quantity
            emit(kind="dispatch", step=step, lot=lot.id, channel=ch, market=market,
                 units=quantity, estimated_arrival=arrival, path=path, unit_price=lot.unit_price)
        for spec in cfg["teams"]:
            team = teams[spec["id"]]
            if spec["active"][0] <= step < spec["active"][1] and rng["demand"].random() < spec["chance"]:
                for unit in range(rng["demand"].randint(*rules["order_units"])):
                    budget = rng["demand"].randint(*spec["budget"])
                    order = Order(f"{team.id}:{step}:{unit}", step, step + spec["patience"], budget)
                    team.queue.append(order)
                    stats[team.site]["ordered"] += 1
                    emit(kind="order", step=step, order=order.id, site=team.site, budget=budget)
        schedule = list(teams.values())
        rng["ordering"].shuffle(schedule)
        for team in schedule:
            pending = []
            site = stats[team.site]
            for order in team.queue:
                offers = []
                for market in markets.values():
                    access_cost, path = costs[market.id, team.site, season]
                    for lot in market.offers():
                        price = lot.unit_price + access_cost/rules["access_cost_per_price_unit"]
                        if price <= order.budget:
                            offers.append((price, lot.id, market.id, lot, path))
                if offers:
                    price, _, market, lot, path = min(offers)
                    lot.amount -= 1
                    site["filled"] += 1
                    site[f"channel:{lot.channel}"] += 1
                    site[f"market:{market}"] += 1
                    site["wait_steps"] += step-order.start
                    ledger[lot.channel]["used"] += 1
                    for route in path:
                        volumes[route] += 1
                    emit(kind="purchase", step=step, site=team.site, order=order.id, lot=lot.id,
                         market=market, channel=lot.channel, units=1, path=path, price=round(price, 3))
                elif step >= order.deadline:
                    site["expired"] += 1
                    emit(kind="expired", step=step, site=team.site, order=order.id)
                else:
                    pending.append(order)
            team.queue = pending
        for market in markets.values():
            market.prune()
    for team in teams.values():
        stats[team.site]["open"] += len(team.queue)
    for caravan in outbound:
        ledger[caravan.lot.channel]["in_transit"] += caravan.lot.amount
    for market in markets.values():
        for lot in market.lots:
            ledger[lot.channel]["stock"] += lot.amount
    for ch, state in ledger.items():
        if state["dispatched"] != state["used"] + state["stock"] + state["in_transit"]:
            raise RuntimeError(f"货物收支不守恒：{ch}")
        if state["arrived"] != state["used"] + state["stock"]:
            raise RuntimeError(f"到货收支不守恒：{ch}")
    for name, site in stats.items():
        if site["ordered"] != site["filled"]+site["expired"]+site["open"]:
            raise RuntimeError(f"订单收支不守恒：{name}")
    return {"sites": {k:dict(v) for k,v in stats.items()},
            "ledger": {k:dict(v) for k,v in ledger.items()}, "edge_units": dict(volumes), "events": events}
