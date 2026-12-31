"""Replay the saved IRQ netlist repair without the editor or a model key."""
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from board import read_board
from editor import component_values
from plan import propose
from rules import check


def verify(folder=ROOT/"evidence/irq-readback"):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))

    board = read_board(ROOT/"examples/mixed.net")
    profile = load(ROOT/"examples/mixed.json")
    before = check(board, profile)
    require([f["code"] for f in before["IRQ"]["findings"]] == ["NO_PULL"], "基线不匹配")
    plan = propose(board, profile, "IRQ")
    accepted = [(t["rail"], t["ohm"]) for t in plan["trials"] if t["accepted"]]
    require(accepted == [("VDD", 2200)], "候选与保存结果不符")
    expected = deepcopy(board)
    for net, pin in (("IRQ","R1.1"), ("VDD","R1.2")):
        expected[net] = sorted(expected[net]+[pin])
    netlist = folder/"review.net"
    revised = read_board(netlist)
    require(revised == expected, "连接差异超出 R1 两端")
    resistors = component_values(netlist.read_text(encoding="utf-8-sig")).get("R1", [])
    require(len(resistors)==1 and resistors[0]["value"]=="2200", "R1 网表值不符")
    data = load(folder/"profile.json")
    restored = deepcopy(data)
    r = restored["signals"]["IRQ"]["pins"].pop("R1.1")
    require(restored == profile and r["other"]=="R1.2" and r["role"]=="pull" and r["ohm"]==2200,
            "档案差异超出预期")
    after = check(revised, data)
    require(all(after[k]==before[k] for k in before if k!="IRQ"), "其他信号结果发生变化")
    saved = load(folder/"verification.json")
    require(saved["before"]==before["IRQ"] and saved["after"]==after["IRQ"], "复算与存档不一致")
    require(not after["IRQ"]["findings"] and after["IRQ"]["rise_ns"]<=300, "IRQ 仍有风险")
    remaining = {k:[f["code"] for f in v["findings"]] for k,v in after.items() if v["findings"]}
    require(remaining == saved["remaining"], "剩余告警不一致")
    return dict(before="NO_PULL", connection="IRQ → R1 2200 Ω → VDD 3.3 V",
                rise_ns=after["IRQ"]["rise_ns"], remaining=remaining)


if __name__=="__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
