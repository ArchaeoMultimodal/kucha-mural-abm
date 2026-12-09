"""运行龟兹青金石供应批量实验；交互桌面版请运行 run_workbench.py。"""
import argparse
import webbrowser
from abm.service import Settings, execute, save

def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runs",type=int,default=32,help="每个情景和摩擦水平的重复数")
    cli.add_argument("--steps",type=int,default=72)
    cli.add_argument("--seed",type=int,default=20261208)
    cli.add_argument("--scenario",choices=("all","central","distributed"),default="all")
    cli.add_argument("--friction",type=float,nargs="+",default=(.8,1,1.5))
    cli.add_argument("--supply-scale",type=float,default=1,help="两渠道发车机会缩放系数")
    cli.add_argument("--demand-scale",type=float,default=1,help="工坊需求触发概率缩放系数")
    cli.add_argument("--aksu-share",type=float,help="两处市场方案分往阿克苏的批次比例")
    cli.add_argument("--no-browser",action="store_true")
    arg=cli.parse_args(argv)
    try:
        settings=Settings(arg.seed,arg.steps,arg.runs,tuple(arg.friction),arg.scenario,
                          arg.supply_scale,arg.demand_scale,arg.aksu_share)
    except ValueError as error:
        cli.error(str(error))
    experiment=execute(settings)
    page=save(experiment)
    duration=experiment.result["simulation_seconds"]
    print(f"完成 {len(experiment.result['runs'])} 次模拟；计算耗时 {duration:.3f} 秒。",flush=True)
    print(f"报告：{page}",flush=True)
    if not arg.no_browser and not webbrowser.open(page.as_uri()):
        print("浏览器未自动打开，请打开报告文件。")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
