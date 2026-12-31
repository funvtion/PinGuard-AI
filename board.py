"""Read JLCEDA Pro V3 board snapshots and Protel2 signal blocks."""
import json
from pathlib import Path
from collections import defaultdict


def records(path):
    active = False
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            head, raw = line.rstrip().removesuffix("|").split("||", 1)
            h = json.loads(head)
            kind = h["type"]
            if kind == "DOCHEAD":
                active = json.loads(raw)["docType"] == "PCB"
            elif active and kind in {"COMPONENT", "ATTR", "PAD_NET"}:
                yield kind, h["id"], json.loads(raw) if raw else None


def pcb(path):
    latest = {}
    for kind, uid, value in records(path):
        if kind == "PAD_NET" and value:
            key = json.loads(uid)
            if len(key) == 3 and value.get("padId"):
                uid = json.dumps(key + [value["padId"]], separators=(",", ":"))
        latest[kind, uid] = value
    refs, parts = {}, set()
    for (kind, uid), value in latest.items():
        if value is None:
            continue
        if kind == "COMPONENT":
            parts.add(uid)
        if kind == "ATTR" and value["key"] == "Designator":
            refs[value["parentId"]] = value["value"]
    seen = {}
    for uid in parts:
        ref = refs.get(uid)
        if ref and ref in seen:
            raise ValueError(f"重复位号 {ref}")
        seen[ref] = uid
    for (kind, uid), value in latest.items():
        if kind == "PAD_NET" and value and value.get("padNet"):
            _, parent, number, *_ = json.loads(uid)
            if parent in parts and number:
                yield value["padNet"], f"{refs.get(parent) or '@'+parent}.{number}"


def protel(path):
    yield from parse_protel(path.read_text(encoding="utf-8-sig"))


def parse_protel(text):
    net = None
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line == "(":
            net = ""
        elif line == ")":
            net = None
        elif line and net is not None:
            if net:
                ref, pin = line.split()[0].rsplit("-", 1)
                if not ref or not pin:
                    raise ValueError("网表端点无效")
                yield net, f"{ref}.{pin}"
            else:
                net = line
    if net is not None:
        raise ValueError("网表分组未闭合")


def read_board(source):
    p = Path(source)
    if p.is_dir() or p.suffix == ".eprj3":
        if not p.is_dir() and not p.is_file():
            raise FileNotFoundError(p)
        files = list((p if p.is_dir() else p.parent).glob("pcb/**/*.epcb2"))
        if len(files) != 1:
            raise ValueError("请直接指定要检查的单个 .epcb2")
        p = files[0]
    return group_pins(pcb(p) if p.suffix == ".epcb2" else protel(p))


def group_pins(entries):
    nets, assigned = defaultdict(set), {}
    for name, pin in entries:
        if assigned.setdefault(pin, name) != name:
            raise ValueError(f"{pin} 同时连接多个网络")
        nets[name].add(pin)
    if not nets:
        raise ValueError("未找到网络，请检查 EDA 导出格式")
    return {k: sorted(v) for k, v in sorted(nets.items())}


if __name__ == "__main__":
    import sys
    b = read_board(sys.argv[1])
    print(len(b), sum(map(len, b.values())))
    print([(n, pins[:5]) for n, pins in b.items() if "SDA" in n][:8])


