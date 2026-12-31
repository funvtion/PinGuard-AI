"""Generate a review-only Protel2 netlist and matching profile in a fresh directory."""
import json
import re
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from board import read_board
from plan import propose
from rules import check


def add_pull(source,profile,net,rail,target,expected=None):
    source,target=Path(source),Path(target)
    if source.suffix.lower()!=".net" or target.exists():
        raise ValueError("仅支持 .net 输入和全新输出目录")
    original=read_board(source)
    if expected is not None and original!=expected:
        raise ValueError("连接已改变，请重新检查")
    plan=propose(original,profile,net)
    if {f["code"] for f in plan["baseline"]["findings"]}!={"NO_PULL"}:
        raise ValueError("只允许修复单一缺上拉问题")
    options=[t for t in plan["trials"] if t["accepted"] and t["rail"]==rail]
    if len(options)!=1:
        raise ValueError("电源或阻值未通过试算")
    ohm=options[0]["ohm"]
    raw=source.read_bytes().decode("utf-8-sig")
    lines=raw.splitlines(keepends=True)
    eol="\r\n" if "\r\n" in raw else "\n"
    used={pin.rsplit(".",1)[0].upper() for pins in original.values() for pin in pins}
    used.update(m.upper() for m in re.findall(r"(?im)^\s*(R\d+)\s*$",raw))
    ref=next(f"R{i}" for i in range(1,len(used)+2) if f"R{i}" not in used)
    anchor=None
    found=set()
    expected_board=deepcopy(original)
    for i,line in enumerate(lines):
        if line.strip()!="(" or i+1>=len(lines):
            continue
        if anchor is None:
            anchor=i
        name=lines[i+1].strip()
        if name not in (net,rail):
            continue
        if name in found:
            raise ValueError("目标网络分组重复")
        found.add(name)
        pin=1 if name==net else 2
        lines[i+1]+=f"{ref}-{pin} RESISTOR-{pin} Passive{eol}"
        expected_board[name]=sorted(original[name]+[f"{ref}.{pin}"])
    if found!={net,rail}:
        raise ValueError("无法定位目标网络分组")
    block=["[","DESIGNATOR",ref,"FOOTPRINT","UNASSIGNED","PARTTYPE","RESISTOR",
           "DESCRIPTION","PinGuard review only","Value",str(ohm),"]"]
    lines.insert(anchor,eol.join(block)+eol)
    revised=deepcopy(profile)
    revised["signals"][net]["pins"][ref+".1"]=dict(role="pull",ohm=ohm,other=ref+".2",source="PinGuard 试算，待核实封装及料号")
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage=Path(tmp)
        (stage/"review.net").write_bytes("".join(lines).encode())
        (stage/"profile.json").write_text(json.dumps(revised,ensure_ascii=False,indent=2),encoding="utf8")
        parsed=read_board(stage/"review.net")
        if parsed!=expected_board:
            raise ValueError("网表差异超出预期")
        before=check(original,profile)
        after=check(parsed,json.loads((stage/"profile.json").read_text(encoding="utf8")))
        if after[net]["findings"] or any(after[n]!=before[n] for n in before if n!=net):
            raise ValueError("新网表未通过复验")
        change=dict(ref=ref,signal=net,rail=rail,ohm=ohm,after=after[net],
                    warning="仅供评审的网表草案，未修改原理图、PCB 或指定封装和料号。")
        (stage/"change.json").write_text(json.dumps(change,ensure_ascii=False,indent=2),encoding="utf8")
        stage.rename(target)
    return change

