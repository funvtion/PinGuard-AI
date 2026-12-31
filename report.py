from html import escape


def render(report):
    e = lambda s: escape(str(s))
    cards = []
    issues = 0
    overview = report.get("overview")
    order = [x["net"] for x in overview["items"]] if overview else report["results"]
    summary = ""
    if overview:
        summary = f'<article><h2>风险排序 · {e(overview["route"])}</h2><p>已比较 {overview["compared"]} 个候选网络，仅作试算。</p>'
        audit=overview.get("audit",{})
        if overview.get("attempts") and audit:
            selected=audit["selected"]
            names="、".join(e(x["net"]) for x in audit["executed"]) or "无"
            summary+=f'<p>调度状态 {e(audit["status"])} · 模型 {e(audit["model"] or "未报告")} · Token {e(audit["usage"].get("total_tokens","未报告"))}</p>'
            summary+=f'<p>模型选择序号 {e(selected if selected is not None else "未采用")} · 本地执行比较 {names}</p>'
        if overview["uncovered"]:
            summary += '<details><summary>未覆盖网络（含电源和地）</summary>'+e("、".join(overview["uncovered"]))+'</details>'
        summary += '</article>'
    for name in order:
        row = report["results"][name]
        flags = row["findings"]
        issues += len(flags)
        body = "".join(f'<li><b>{e(f["code"])}</b> {e(f["evidence"])}<small>{e(f["action"])}</small></li>' for f in flags)
        margins = "".join(f'<p>{e(m["driver"])} → {e(m["receiver"])}　NMH {e(m["nmh"] if m["nmh"] is not None else "—")} V　NML {e(m["nml"])} V</p>' for m in row["margins"])
        extra = ""
        if "rise_ns" in row:
            extra += f'<p>上升时间 {row["rise_ns"]} ns</p>'
        if "range_ohm" in row:
            extra += f'<p>可用上拉范围 {row["range_ohm"][0]} – {row["range_ohm"][1]} Ω</p>'
        if "candidate" in row:
            extra += f'<strong>建议复验 {e(row["candidate"]["pin"])} · {row["candidate"]["ohm"]} Ω</strong>'
        if overview:
            plan=overview["plans"].get(name,{})
            for t in plan.get("trials",[]):
                if t["accepted"]:
                    extra+=f'<p><strong>内存试算 · {e(t["rail"])} · {e(t["volts"])} V · {e(t["ohm"])} Ω → {e(t["verified"]["rise_ns"])} ns</strong></p>'
                else:
                    reasons=t.get("reasons",t.get("verified",{}).get("findings",[]))
                    extra+=f'<p>排除 {e(t["rail"])} · {e(t.get("probe_ohm",t.get("ohm")))} Ω · '+e("、".join(x["evidence"] for x in reasons))+'</p>'
            for note in plan.get("translator_review",[]):
                extra+='<p>'+e(note)+'</p>'
        for pin,source in row.get("references",{}).items():
            extra += f'<small>{e(pin)} · {e(source)}</small>'
        cards.append(f'<article class="signal {"risk" if flags else "ok"}"><span>{str(len(flags))+" 项待处理" if flags else "声明条件内通过"}</span><h2>{e(name)}</h2><p>{e("　".join(row["pins"]))}</p>{margins}{extra}<ul>{body}</ul></article>')
    return """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PinGuard · 接口审查</title>
<style>
body{margin:5vh auto;width:min(92%,960px);font:16px/1.6 system-ui;background:#f2f6f8;color:#163049}
header{background:#112b41;color:white;padding:5%;border-radius:18px}strong,header b{color:#009984}header b{color:#74edcf}
h1,h2,p{margin:6px 0}article{border-radius:14px;background:white;padding:24px;margin:16px 0;overflow-wrap:anywhere}
span,li b{color:#b03720;font-weight:700}span{float:right}.ok span{color:#007666}li{margin:10px 0}small{display:block;color:#496278}
input,button{padding:12px;border:1px solid #b6cbd4;border-radius:9px;margin-top:18px;background:white}button{cursor:pointer}
</style><header><b>PIN GUARD　/　AI</b><h1>数字接口审查</h1>""" + f'已审查 {report["reviewed"]} / {report["total_networks"]} 个网络　·　{issues} 条提示</header>' + """
<input placeholder="搜索网络、位号或告警" oninput="filterRows()"><button onclick="only=!only;this.textContent=only?'显示全部':'只看待处理';filterRows()">只看待处理</button>
""" + summary + "".join(cards) + """<footer>范围仅限档案声明的网络和工况。未覆盖网络、瞬态和实际硬件仍需独立验证。</footer>
<script>let only=false;function filterRows(){for(const a of document.querySelectorAll('article.signal'))a.hidden=(only&&a.classList.contains('ok'))||!a.textContent.toLowerCase().includes(document.querySelector('input').value.toLowerCase())}</script></html>"""

