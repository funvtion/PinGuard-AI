"""Explore schematic changes in memory. No geometry or manufacturing output."""
from copy import deepcopy
from rules import check


def propose(board, profile, net):
    baseline = check(board, profile)[net]
    codes = {f["code"] for f in baseline["findings"]}
    result = dict(net=net, baseline=baseline, trials=[], translator_review=[])
    spec = profile["signals"][net]
    pins = spec["pins"]
    if codes & {"UNKNOWN", "DISCONNECTED", "MISSING", "CONFLICT"}:
        result["hold"] = "先核实端点、连接及互斥使能"
        return result
    roles = {p["role"] for p in pins.values()}
    if codes & {"OVER","HIGH","LOW","BACKFEED"}:
        if "out" in roles:
            result["translator_review"].append("SN74LVC1T45：仅作单向推挽候选，核对两侧供电、DIR、时序、掉电及驱动能力")
        elif "od" in roles:
            result["translator_review"].append("PCA9306：仅作 I²C/SMBus 候选，核对双侧上拉、VREF、EN 和电容")
    if "od" not in roles or "out" in roles or not codes:
        return result
    pulls = [p for p,a in pins.items() if a["role"]=="pull"]
    if len(pulls)>1:
        result["hold"] = "并联偏置需人工核实"
        return result
    for rail in profile.get("rails",{}):
        if rail not in board or rail == net:
            continue
        test = deepcopy(board)
        model = deepcopy(profile)
        ports = model["signals"][net]["pins"]
        if pulls:
            key = pulls[0]
            other = ports[key]["other"]
            for points in test.values():
                if other in points:
                    points.remove(other)
        else:
            ref = "R_NEW"
            while any(pin.startswith(ref+".") for points in test.values() for pin in points):
                ref += "_"
            key, other = ref+".1", ref+".2"
            ports[key] = dict(role="pull", other=other, source="virtual")
            test[net].append(key)
        test[rail].append(other)
        ports[key]["ohm"] = 4700
        sample = check(test, model, explore=True)[net]
        if "candidate" not in sample:
            result["trials"].append(dict(rail=rail, accepted=False, probe_ohm=4700, reasons=sample["findings"]))
            continue
        value = sample["candidate"]["ohm"]
        ports[key]["ohm"] = value
        verified = check(test, model)[net]
        result["trials"].append(dict(rail=rail, accepted=not verified["findings"], pin=key,
                                     other=other, ohm=value, verified=verified))
    return result

