"""独立 Tk 视图：候选运输网络及汇总表。"""
from tkinter import ttk

def grid_table(parent, headers, columns, height):
    view=ttk.Treeview(parent,columns=tuple(range(len(headers))),show="headings",height=height)
    for i, (label,width) in enumerate(zip(headers,columns)):
        view.heading(i,text=label,anchor="w")
        view.column(i,width=width,minwidth=30,stretch=True,anchor="w")
    return view

def fill(view, rows):
    for i in view.get_children():
        view.delete(i)
    for row in rows:
        view.insert("","end",values=row)

def describe_event(e, label):
    k=e["kind"]
    if k=="dispatch":
        return ("发货",f'{e["lot"]} · {e["units"]} 单位 → {label(e["market"])}（预计第 {e["estimated_arrival"]} 步到）')
    if k=="arrival":
        return ("到货",f'{e["lot"]} · {e["units"]} 单位入 {label(e["market"])}')
    if k=="order":
        return ("下单",f'{label(e["site"])} · {e["order"]} · 预算 {e["budget"]}')
    if k=="purchase":
        return ("成交",f'{label(e["site"])} ← {label(e["market"])} · {e["lot"]} · 价格 {e["price"]}')
    return ("过期",f'{label(e["site"])} · {e["order"]} 未买到')
