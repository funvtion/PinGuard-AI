from html import escape


def render(report):
    e = lambda s: escape(str(s))
    cards = []
    issues = 0
    for name, row in report["results"].items():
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
        cards.append(f'<article class="{"risk" if flags else "ok"}"><span>{str(len(flags))+" 项待处理" if flags else "声明条件内通过"}</span><h2>{e(name)}</h2><p>{e("　".join(row["pins"]))}</p>{margins}{extra}<ul>{body}</ul></article>')
    return """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PinGuard · 接口审查</title>
<style>
body{margin:5vh auto;width:min(92%,960px);font:16px/1.6 system-ui;background:#f2f6f8;color:#163049}
header{background:#112b41;color:white;padding:5%;border-radius:18px}strong,header b{color:#009984}header b{color:#74edcf}
h1,h2,p{margin:6px 0}article{border-radius:14px;background:white;padding:24px;margin:16px 0;overflow-wrap:anywhere}
span,li b{color:#b03720;font-weight:700}span{float:right}.ok span{color:#007666}li{margin:10px 0}small{display:block;color:#496278}
input,button{padding:12px;border:1px solid #b6cbd4;border-radius:9px;margin-top:18px;background:white}button{cursor:pointer}
</style><header><b>PIN GUARD　/　AI</b><h1>数字接口审查</h1>""" + f'已审查 {report["reviewed"]} / {report["total_networks"]} 个网络　·　{issues} 条提示</header>' + """
<input placeholder="搜索网络、位号或告警" oninput="filterRows()"><button onclick="only=!only;this.textContent=only?'显示全部':'只看待处理';filterRows()">只看待处理</button>
""" + "".join(cards) + """<footer>范围仅限档案声明的网络和工况。未覆盖网络、瞬态和实际硬件仍需独立验证。</footer>
<script>let only=false;function filterRows(){for(const a of document.querySelectorAll('article'))a.hidden=(only&&a.classList.contains('ok'))||!a.textContent.toLowerCase().includes(document.querySelector('input').value.toLowerCase())}</script></html>"""

