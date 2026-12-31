"""Static digital interfaces. V, mA, ohm, pF, ns."""
from math import ceil, floor, isfinite


def num(obj, key, positive=False):
    v = obj[key]
    if type(v) not in (int, float) or not isfinite(v) or v < 0 or (positive and not v):
        raise ValueError(f"参数错误 {key}={v}")
    return v


def check(board, profile, *, explore=False):
    loc = {p: n for n, pins in board.items() for p in pins}
    results = {}
    if not profile["signals"]:
        raise ValueError("未指定待审查信号")
    for name, spec in profile["signals"].items():
        row = results[name] = dict(pins=board.get(name, []), findings=[], margins=[])
        issues = row["findings"]

        def flag(code, detail, action):
            issues.append(dict(code=code, evidence=detail, action=action))

        if name not in board:
            flag("MISSING", name, "检查网络名称和工程版本")
            continue
        drivers, inputs, pulls = [], [], []
        declared = spec["pins"]
        for p in sorted(set(declared) - set(board[name])):
            flag("DISCONNECTED", p, "核对封装引脚与实际连接")
        for p in board[name]:
            a = declared.get(p, {})
            role = a.get("role")
            try:
                if not a.get("source"):
                    raise KeyError("source")
                if role == "pull":
                    rail = loc[a["other"]]
                    if p.rsplit(".", 1)[0] != a["other"].rsplit(".", 1)[0] or rail == name:
                        raise ValueError("上拉电阻端点错误")
                    pulls.append((p, num(profile["rails"], rail, True), num(a, "ohm", True)))
                elif role in ("od", "out"):
                    for k in (["vol", "iol"] if role == "od" else ["vol", "iol", "voh", "peak", "ioh"]):
                        num(a, k, k in ("iol", "ioh"))
                    if role == "out" and not a["vol"] < a["voh"] <= a["peak"]:
                        raise ValueError(f"{p} 输出参数矛盾")
                    if role == "od":
                        num(a, "abs")
                        if "operating_max" in a and num(a,"operating_max",True)>a["abs"]:
                            raise ValueError(f"{p} 工作上限矛盾")
                    drivers.append((p, a))
                elif role == "in":
                    for k in ["vil", "vih", "abs", "load"]:
                        num(a, k)
                    if "operating_max" in a and not a["vih"]<=num(a,"operating_max")<=a["abs"]:
                        raise ValueError(f"{p} 工作上限矛盾")
                    if not a["vil"] < a["vih"] <= a["abs"]:
                        raise ValueError(f"{p} 门限参数矛盾")
                    inputs.append((p, a))
                else:
                    raise KeyError("role")
            except KeyError as e:
                flag("UNKNOWN", f"{p} 缺少 {e}", "补齐数据手册、工况或端点档案")
        pp = [(p, a) for p, a in drivers if a["role"] == "out"]
        od = [(p, a) for p, a in drivers if a["role"] == "od"]
        if len(drivers) > 1 and pp:
            flag("CONFLICT", ", ".join(p for p, _ in drivers), "核实互斥使能或改用开漏总线")
        incomplete = any(i["code"] in {"UNKNOWN","DISCONNECTED"} for i in issues)
        if pulls and not drivers and not incomplete:
            flag("UNKNOWN", name, "仅有偏置，需确认是否存在外部驱动")
        if not drivers and not pulls and not incomplete:
            flag("FLOAT", name, "确认外部驱动或添加偏置")
        if od and not pulls and not incomplete:
            flag("NO_PULL", name, "添加到兼容电源域的上拉电阻")
        if not inputs and not incomplete:
            flag("UNKNOWN", name, "缺少输入端档案")
        if len({v for _, v, _ in pulls}) > 1 or (pp and pulls):
            flag("MIXED", str(pulls), "检查跨电源域回灌及偏置电流")
        load = sum(a["load"] for _, a in inputs)
        high = [(p, a["peak"]) for p, a in pp] + [(p, v) for p, v, _ in pulls]
        for q, b in inputs + od:
            for p, v in high:
                if v > b["abs"]:
                    action = "改接兼容的上拉电源，双向总线需核对双向转换器" if od and not pp else "核对驱动电压，必要时使用电平转换器"
                    flag("OVER", f"{p} → {q}  {v:g} V > {b['abs']:g} V", action)
                elif "operating_max" in b and v>b["operating_max"]:
                    flag("OPERATING", f"{p} → {q}  {v:g} V > 推荐上限 {b['operating_max']:g} V", "未超过绝对最大值仍可能不满足工作条件")
                if b.get("off") and b.get("ioff_safe") is not True and v > 0:
                    flag("BACKFEED", f"{p} → {q} 掉电仍有 {v:g} V", "核实掉电容忍规格或增加隔离")
        for p, a in drivers:
            sink = load + sum(max(0, v-a["vol"])*1000/r for _, v, r in pulls)
            if sink > a["iol"] or (a["role"] == "out" and load > a["ioh"]):
                flag("DRIVE", f"{p} 灌电流需求 {sink:.4g} mA，负载 {load:g} mA", "复核保证电平时的驱动能力，增加缓冲或减小负载")
            for q, b in inputs:
                low = b["vil"] - a["vol"]
                if low < 0:
                    flag("LOW", f"{p} → {q} NML={low:.4g} V", "检查低电平能力或增加转换器")
                h = a.get("voh") if a["role"] == "out" else None
                if a["role"] == "od" and pulls:
                    h = min(v for _, v, _ in pulls) - load / 1000 / sum(1/r for _, _, r in pulls)
                margin = None if h is None else round(h-b["vih"], 8)
                if margin is not None and margin < 0:
                    flag("HIGH", f"{p} → {q} NMH={margin:g} V", "核实接收端门限，选择有足够裕量的电平转换器")
                row["margins"].append(dict(driver=p, receiver=q, nmh=margin, nml=round(low, 8)))
        if od:
            try:
                cap = num(spec, "pf", True)
                limit = num(spec, "rise_ns", True)
                if pulls:
                    req = 1/sum(1/r for _, _, r in pulls)
                    rise = 0.8473*req*cap/1000
                    row["rise_ns"] = round(rise, 3)
                    if rise > limit:
                        flag("SLOW", f"{row['rise_ns']} ns > {limit:g} ns", "减小等效上拉阻值或总线电容")
                if len(pulls) == 1:
                    p, v, _ = pulls[0]
                    lo = max(max(0, v-a["vol"])*1000/(a["iol"]-load)
                             if a["iol"] > load else float("inf") for _, a in od)
                    hi = limit*1000/(0.8473*cap)
                    if inputs and load:
                        hi = min(hi, (v-max(b["vih"] for _, b in inputs))*1000/load)
                    if lo > hi or hi <= 0:
                        flag("NO_RANGE", name, "无可用上拉范围，调整电容、速率或驱动器")
                    else:
                        # Use unrounded limits: rounding to 3 decimals can cross an integer.
                        lower, upper = max(1, ceil(lo)), floor(hi)
                        row["integer_range_ohm"] = [lower, upper] if lower <= upper else []
                        row["range_ohm"] = [round(lo, 3), round(hi, 3)]
                        if not pp and inputs and (issues or explore) and all(i["code"] in {"SLOW","DRIVE","HIGH"} for i in issues):
                            choices = [x*10**k for k in range(6) for x in (10,12,15,18,22,27,33,39,47,56,68,82) if lo < x*10**k < hi]
                            if choices:
                                row["candidate"] = dict(pin=p, ohm=choices[len(choices)//2])
            except KeyError as e:
                flag("UNKNOWN", f"缺少 {e}", "补充总线电容和上升时间要求")
    return results

