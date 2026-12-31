"""Create small V3 record fixtures, not complete GUI projects."""
from pathlib import Path
import json

base = Path(__file__).parent
source = "教学假设 v1，常温，不代表具体器件"
out = dict(role="out", source=source, voh=2.9, vol=0.4, peak=3.3, ioh=4, iol=4)
rx = dict(role="in", source=source, vih=2.3, vil=0.8, abs=3.6, load=0.01)
od = dict(role="od", source=source, vol=0.4, iol=3, abs=3.6)


def save(name, signals):
    nets = {k:list(v["pins"]) for k,v in signals.items()}
    if "SDA" in nets:
        nets["VDD"] = ["R1.2","J1.1"]
    rails = {"VDD":3.3}
    if name == "mixed":
        rails["USB"] = 5
        nets.update(VDD=["J1.1"], USB=["J1.2"])
    data = dict(rails=rails, signals=signals)
    (base/f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    text = "".join("(\n"+n+"\n"+"".join(p.replace(".", "-")+"\n" for p in pins)+")\n" for n,pins in nets.items())
    (base/f"{name}.net").write_text(text, encoding="utf8")
    return nets


def signal(a, b):
    return {"pins":{"U1.1":a, "U2.2":b}}


save("clean", {"UART":signal(out, rx)})
save("mixed", {"UART":signal(dict(out, voh=4.5, peak=5), dict(rx, off=True)),
               "CLK":{"pins":{"U1.3":out, "U2.3":out, "U3.1":dict(rx, load=6)}},
               "EN":{"pins":{"U1.4":rx}},
               "IRQ":{"pins":{"U1.5":od,"U2.5":rx}} | {"pf":80,"rise_ns":300}})
save("unknown", {"UART":signal(out, {})})
nets = save("slow", {"SDA":{"pf":100,"rise_ns":300,"pins":{
    "U1.1":od, "U2.2":rx, "R1.1":dict(role="pull", other="R1.2", ohm=10000, source=source)}}})
root = base/"v3"


def write(file, items):
    file.parent.mkdir(exist_ok=True, parents=True)
    lines = [json.dumps(dict(type=k, ticket=i, id=u))+"||"+json.dumps(v)+"|\n"
             for i,(k,u,v) in enumerate(items)]
    file.write_text("".join(lines), encoding="utf8")


board = [("DOCHEAD","",dict(docType="PCB"))]
for ref in ("U1","U2","R1","J1"):
    board.extend([("COMPONENT",ref,{}),("ATTR",ref+"a",dict(key="Designator",parentId=ref,value=ref))])
for net, pins in nets.items():
    for pin in pins:
        ref, num = pin.split(".")
        board.append(("PAD_NET",json.dumps(["PAD_NET",ref,num,"pad"+num]),dict(padNet=net)))
write(root/"pcb"/"demo.epcb2", board)
write(root/"sch"/"demo.esch2", [("DOCHEAD","",dict(docType="SCH_PAGE")),("COMPONENT","r",{}),
       ("ATTR","a",dict(parentId="r",key="Designator",value="R1")),
       ("ATTR","b",dict(parentId="r",key="Value",value="10k"))])


