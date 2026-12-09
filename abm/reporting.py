"""输出只能解释为设定下的模拟结果的独立研究报告。"""
from html import escape
import csv
import json

from .model_card import describe
from .replay import replay_section

def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False)+"\n",encoding="utf-8")

def write_tsv(path, rows):
    if not rows:
        return
    with path.open("w",encoding="utf-8",newline="") as file:
        writer = csv.DictWriter(file, delimiter="\t", fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def v(x, kind):
    if x is None:
        return "—"
    if kind == "rate":
        return f"{x:.1%}"
    if kind == "delta":
        return f"{x*100:+.1f} 个百分点"
    return f"{x:.2f}"

def spread(d, kind="rate"):
    if d["mean"] is None:
        return "—"
    return f'{v(d["mean"],kind)} <small>[{v(d["p10"],kind)}, {v(d["p90"],kind)}] · n={d["n"]}</small>'

def cells(values, tag="td"):
    return "".join(f"<{tag}>{x}</{tag}>" for x in values)

def table(headers, rows):
    return ('<div class="table"><table><thead><tr>'+cells(headers,"th")+
            '</tr></thead><tbody>'+"".join("<tr>"+cells(row)+"</tr>" for row in rows)+
            "</tbody></table></div>")

def report(out, geo, cfg, evidence, result, params, events=()):
    status_names={"detected":"检出/研究报告阳性","not_detected":"已检未检出","unknown":"未明"}
    audit=result["evidence_audit"]
    obs=[]
    for r in evidence:
        source='<a href="'+escape(r["source"],quote=True)+'">'+escape(r["locator"])+'</a>'
        obs.append([escape(geo.nodes[r["site"]].name) if r["site"] in geo.nodes else escape(r["site"]),
                    escape(r["cave"] or "窟群级"),escape(r["sample"] or "—"),
                    escape(r["period_reported"] or "—"),status_names[r["status"]],source,
                    escape(r["sampling"])])
    mode=[[escape(x["label"]),f'{x["friction"]:g}',spread(x["satisfied"]),spread(x["waiting"],"number"),
           spread(x["west_channel"])] for x in result["summaries"]]
    diffs=[[f'{x["friction"]:g}',spread(x["satisfied"],"delta"),spread(x["waiting"],"number"),
            spread(x["west_channel"],"delta")] for x in result["paired_distributed_minus_central"]]
    edges=[[escape(geo.nodes[e.a].name)+" → "+escape(geo.nodes[e.b].name),f"{e.km:.1f}",
            f"{e.multiplier:g}",escape(e.note)] for e in geo.edges]
    ca = escape(audit["reason"])
    note = ("两个情景的外部供货和工坊需求在相同种子下相同。区间为模拟多次运行的 P10–P90，"
            "不是考古置信区间。无需求或成交的指标显示“—”，不按零计算。")
    html=f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>龟兹青金石供应 · ABM 实验报告</title>
<style>
:root{{color-scheme:light dark;--paper:light-dark(#fffcf6,#1d241f);--ink:light-dark(#1d2c27,#edf1e9);--accent:light-dark(#12685d,#8de1c4);--line:light-dark(#cdd7cd,#4b5a52)}}
body{{max-width:1050px;margin:2rem auto;padding:0 1rem;background:var(--paper);color:var(--ink);font:1rem/1.55 system-ui,sans-serif}}
h1,h2{{line-height:1.2}} h2{{margin-top:2rem}} small{{display:block}}
a{{color:var(--accent)}} nav a{{margin-right:1rem}} .table{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} th,td{{padding:.55rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
.callout{{border-left:4px solid var(--accent);padding:.25rem 1rem}} .mono{{font-variant-numeric:tabular-nums}}
</style>
<header><p>龟兹壁画颜料来源研究 · 探索性实验 v0.2</p>
<h1>青金石如何经过市场到达工坊？</h1>
<p class="callout"><strong>未校准的情景模拟，不是产地或路线鉴定。</strong><br>{ca}</p></header>
<nav><a href="#replay">动态回放</a><a href="#model-card">模型条件与智能体</a><a href="#scenarios">对照</a><a href="#evidence">检测证据</a><a href="#network">候选网络</a><a href="#files">复现</a></nav>
{replay_section(geo,cfg,params,events)}
{describe(geo,cfg,params,table)}
<h2 id="scenarios">供应机制对照</h2>
<p class="mono">每个情景及摩擦条件 {params['runs']} 次 · {params['steps']} 个抽象时步 · 起始种子 {params['seed']} · 发货机会系数 {params.get('supply_scale',1):g}</p>
{table(["情景","摩擦倍数","需求履约率","成交平均等待（步）","西向渠道占成交量"], mode)}
<p>{note} 西向渠道标签是候选供货入口，不是已鉴定的原矿。</p>
{"<h3>同种子之差：分销 − 集中</h3>"+table(["摩擦倍数","履约率差","等待差（步）","西向渠道占比差"],diffs) if diffs else ""}
<h2 id="evidence">检测证据与模拟分开</h2>
<p>{audit['records']} 条公开记录；{audit['positive_caves']} 个可明确对应窟号的阳性洞窟（去重）。以下记录不作为供货 / 矿源标签。</p>
{table(["石窟群","窟号","样品","文献分期","青金石状态","来源定位","采样说明"],obs)}
<h2 id="network">候选通道及空间尺度</h2>
<p>节点来自已有地理底图。距离为相邻节点间球面直线距离，路段倍数是待校准假设，不是 DEM 或古道路长度；涂色底图中的现代水系、绿洲未直接充当古代通行条件。</p>
{table(["候选路段","球面直线距离（公里）","假定摩擦","地理定位说明"],edges)}
<h2 id="files">复现与核对</h2>
<ul><li><a href="experiment.json">完整实验、设置和收支数据</a></li>
<li><a href="site_runs.tsv">逐次试验、逐窟群订单及渠道</a></li>
<li><a href="event_trace.jsonl">各情景与摩擦条件第一组种子的事件</a></li></ul>
<p>抽象单位不是克数；模拟时步不是历史月份；试验工坊活动期不代表两个窟群的真实同时开工。</p></html>
"""
    (out/"report.html").write_text(html,encoding="utf-8")
