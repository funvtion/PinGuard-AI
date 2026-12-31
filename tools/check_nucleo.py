"""Recompute the connector-level test matrix without any cloud requests."""
import argparse
from pathlib import Path
import sys
import json

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio import CASES,read,project,render


def run(out=None):
    results={}
    if out:
        out.mkdir(exist_ok=True,parents=True)
    for case, count in [("nucleo",4),("nucleo-fixed",0),("nucleo-ack",0)]:
        board,profile,report=read(*CASES[case])
        summary=project(board,profile,report)
        if summary["alerts"]!=count:
            raise ValueError(f"{case} 告警数与参考不一致")
        results[case]=dict(summary=summary,results=report["results"])
        print(case,summary["covered"],"/",summary["total"],"networks,",count,"alerts")
        if out:
            (out/(case+".html")).write_text(render(dict(report,overview=summary)),encoding="utf8")
    for name,plan in results["nucleo"]["summary"]["plans"].items():
        for trial in plan["trials"]:
            if trial["accepted"]:
                fixed=results["nucleo-fixed"]["results"][name]
                if fixed["rise_ns"]!=trial["verified"]["rise_ns"] or fixed["pulls"][0]["rail"]!=trial["rail"] or fixed["pulls"][0]["ohm"]!=trial["ohm"]:
                    raise ValueError(f"{name} 候选与修正对照不符")
    if out:
        (out/"nucleo.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path)
    run(parser.parse_args().out)
