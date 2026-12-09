"""依据本次实际配置生成可审计的模型条件表，不另维护手填参数副本。"""
from html import escape

def describe(geo, cfg, params, table):
    def safe(value):
        return escape(str(value))
    def percent(n):
        return f"{n:.0%}"
    def interval(values):
        return "–".join(map(str, values))
    rules = cfg["rules"]
    agents = [
        ["商队 · 主动运货","把批次从渠道入口输送到分配市场",
         "保留批次、渠道、件数、计划到达步；按候选路段成本计算行程，可能额外延迟。",
         "不学习、不议价、不自动发现新市场或新路线；途中不单独模拟分段抵达。"],
        ["画工团队 · 主动采购","在预算与截止时间内满足本批用料",
         "活动窗内按概率生成订单；按含接入成本的最低可支付价格采购，缺货可等待；到期未买到则过期。",
         "预算是每单位上限；不赊购、不替换颜料，不把抽象需求视为真实绘画面积。"],
        ["市场 · 被动库存节点","接收并提供可买的批次",
         "到货入库，成交减库存；库存是按批次记录的，不混合渠道标签。",
         "不自行补货、调整报价或设仓储上限；价格由规则给定。"],
        ["供货入口 · 外生输入","提供独立于工坊的供货机会",
         "每步抽取是否发车及批量，保留预设渠道标签。",
         "不模拟采掘；西向标签不是产地检测，未知矿源也不等于本地矿。"],
        ["石窟群 · 需求位置","定位工坊与模拟结果",
         "承载工坊和订单统计；实物检测证据另列。",
         "不是会决策的智能体；真实单窟未拆成模拟工坊。"],
    ]
    conditions = [
        ["时间与单位", f"{params['steps']} 个抽象时步；一单采购 1 个抽象单位", "不是历史月份、克数或绘画面积"],
        ["初始与结束", "库存、在途、积压均为零；剩余库存、途中货物与未到期订单保留", "不把停止时仍待处理的订单记成已过期"],
        ["车程与定价",
         f'车程至少 1 步，按广义成本 ÷ {rules["cargo_cost_per_step"]} 向上取整；'
         f'售价为渠道基础价 + 干线成本 ÷ {rules["cargo_cost_per_price_unit"]}；'
         f'工坊另计接入成本 ÷ {rules["access_cost_per_price_unit"]}',
         "均为实验换算；工坊购入在当前步完成"],
        ["季节与延迟",
         f'每 {cfg["season_steps"]} 步一相位；山地乘数：{safe(interval(cfg["season_multipliers"]))}；'
         f'四相位发车延迟概率：{" / ".join(map(percent,rules["delay_chance_by_season"]))}；'
         f'额外延迟 {interval(rules["delay_extra_steps"])} 步',
         "抽象循环，不是历史气候或真实月历"],
        ["需求与顺序",
         f'工坊触发一次生成 {interval(rules["order_units"])} 个单位订单；公共顺序为到货 → 发车 → 下单 → 采购或等待；同一步工坊顺序随机',
         "不能先买尚未入库的批次；价格相同则按批次 ID 等稳定字段解决并列"],
        ["对照与重复",
         f'{params["runs"]} 次／情景与摩擦档；摩擦档：{safe(", ".join(f"{x:g}" for x in params["frictions"]))}；起始种子 {params["seed"]}',
         "共享外生供货、需求和调度随机流；改变分配市场，证据不参与拟合"],
    ]
    sources = [
        [safe(source["id"]),safe(geo.nodes[source["entry"]].name),safe(source["origin"]),
         f'{source["chance"]:.2%}',interval(source["quantity"]),f'{source["price"]:g}']
        for source in cfg["sources"]
    ]
    teams = [
        [safe(t["id"]),safe(geo.nodes[t["site"]].name),f'{t["active"][0]} ≤ 步 < {t["active"][1]}',
         percent(t["chance"]),interval(t["budget"]),f'{t["patience"]} 步']
        for t in cfg["teams"]
    ]
    markets = [
        [safe(cfg["scenarios"][key]["label"]), "；".join(
            f"{safe(geo.nodes[node].name)} {percent(weight)}" for node,weight in cfg["scenarios"][key]["markets"])]
        for key in params["scenario_ids"]
    ]
    return (
        '<h2 id="model-card">模型条件与智能体</h2>'
        '<p>研究目的：比较市场分销机制如何改变青金石的到货、库存、采购与缺货；不把模拟渠道当成真实矿源。</p>'
        '<h3>谁在做什么</h3>'+table(["对象","目标或作用","能做什么","不能做什么"],agents)
        +'<h3>运行条件</h3>'+table(["条件","本次规则","解释边界"],conditions)
        +'<h3>市场分配情景</h3>'+table(["情景","发货批次的分配概率"],markets)
        +'<h3>供货渠道</h3>'+table(["ID","入口","原矿状态","每步发车概率","批量","基础价"],sources)
        +'<h3>工坊参数</h3>'+table(["ID","节点","活动窗口","活动步下单概率","每单位预算","等待上限"],teams)
    )
