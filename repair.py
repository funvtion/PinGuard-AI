"""Guarded patch for a single explicit schematic resistor value."""
import json
import re
import shutil
import tempfile
from copy import deepcopy
from pathlib import Path
from board import read_board
from rules import check


def resistor(text):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([kK]?)(?:Ω|ohm)?", str(text).strip())
    if not match:
        raise ValueError("不支持的阻值表达式")
    return float(match[1]) * (1000 if match[2] else 1)


def locate(root, ref):
    hits = []
    for file in root.glob("sch/**/*.esch2"):
        groups, sheet = {}, 0
        lines = file.read_bytes().splitlines(keepends=True)
        active = False
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            h, body = line.decode("utf-8-sig").rstrip().removesuffix("|").split("||", 1)
            kind = json.loads(h)["type"]
            if kind == "DOCHEAD":
                active = json.loads(body)["docType"] == "SCH_PAGE"
                sheet += 1
            elif active and kind == "ATTR":
                v = json.loads(body)
                if v["key"] in ("Designator","Value"):
                    groups.setdefault((sheet,v["parentId"]), []).append((i,v))
        for attrs in groups.values():
            if any(v["key"] == "Designator" and v["value"] == ref for _,v in attrs):
                if len(attrs) != 2 or {a["key"] for _,a in attrs} != {"Designator","Value"}:
                    raise ValueError("位号或阻值不唯一")
                i,v = next((i,v) for i,v in attrs if v["key"] == "Value")
                if v.get("locked"):
                    raise ValueError("阻值属性已锁定")
                hits.append((file,lines,i,v))
    if len(hits) != 1:
        raise ValueError("无法唯一定位原理图电阻")
    return hits[0]


def repair(src, profile, net, dest):
    root = Path(src).resolve()
    if root.is_file() and root.suffix == ".eprj3":
        root = root.parent
    target = Path(dest).resolve()
    if not root.is_dir() or target.is_relative_to(root) or target.exists():
        raise ValueError("需要 V3 工程目录及工程外不存在的输出目录")
    if any(p.is_symlink() or getattr(p.stat(), "st_file_attributes", 0) & 1024 for p in root.rglob("*")):
        raise ValueError("拒绝复制含符号链接或重解析点的工程")
    before = check(read_board(root), profile)
    plan = before[net].get("candidate")
    if not plan:
        raise ValueError("没有可自动应用的单电阻修改")
    ref = plan["pin"].rsplit(".", 1)[0]
    if not re.fullmatch("[A-Z]*R[0-9]+", ref):
        raise ValueError("仅支持独立电阻")
    revised = deepcopy(profile)
    attr = revised["signals"][net]["pins"][plan["pin"]]
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp)/"project"
        shutil.copytree(root, staged)
        file, lines, i, data = locate(staged, ref)
        if not data["value"]:
            raise ValueError("继承库阻值需要人工换料")
        if resistor(data["value"]) != attr["ohm"]:
            raise ValueError("档案阻值与工程不一致")
        data["value"] = str(plan["ohm"])
        raw = lines[i]
        lines[i] = raw.split(b"||",1)[0] + b"||" + json.dumps(data,ensure_ascii=False).encode() + b"|" + raw[len(raw.rstrip()):]
        file.write_bytes(b"".join(lines))
        attr["ohm"] = resistor(locate(staged, ref)[3]["value"])
        after = check(read_board(staged), revised)
        if after[net]["findings"] or any(after[n] != before[n] for n in before if n != net):
            raise ValueError("复验未通过")
        (Path(tmp)/"profile.json").write_text(json.dumps(revised, ensure_ascii=False, indent=2), encoding="utf8")
        # Publish the two files as one directory, after verification.
        Path(tmp).rename(target)
    return dict(before=before, after=after, change=plan, warning="仅修改原理图 Value，需人工同步料号、BOM 和 PCB，并在 EDA 中复查")

