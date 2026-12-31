"""JLCEDA desktop client bridge. No shell commands or scripts from HTTP inputs."""
import json
import os
import shutil
import subprocess
from pathlib import Path


def executable():
    override = os.getenv("PINGUARD_EDA")
    if override:
        if not Path(override).is_absolute() or not Path(override).is_file():
            raise ValueError("PINGUARD_EDA 必须指向客户端可执行文件的绝对路径")
        return override
    for name in ("lceda-pro", "easyeda-pro"):
        if os.name == "nt" and os.getenv("LOCALAPPDATA"):
            file = Path(os.environ["LOCALAPPDATA"])/"Programs"/name/(name+".exe")
            if file.is_file():
                return str(file)
        path = shutil.which(name)
        if path:
            return path
    raise ValueError("未找到专业版 CLI，请安装桌面客户端或设置 PINGUARD_EDA")


def call(*args):
    try:
        proc = subprocess.run([executable(), *args], capture_output=True, timeout=150,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        result = json.loads(proc.stdout.decode("utf-8-sig"))
    except subprocess.TimeoutExpired as exc:
        raise ValueError("客户端响应超时，请检查会话状态") from exc
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("CLI 没有返回有效 JSON，请核对专业版版本和权限") from exc
    if proc.returncode or result.get("ok") is not True:
        raise ValueError(str(result.get("error","客户端调用失败"))[:600])
    if result.get("value") is None:
        raise ValueError("客户端未返回所需结果")
    return result["value"]


def invoke(session, code, **args):
    return call("invoke","--session",session,"--timeout","120000","--code",code,
                "--args",json.dumps(args,ensure_ascii=False))


def sessions():
    health = call("doctor")
    if not health.get("connected") or not health.get("versionMatch"):
        raise ValueError("编辑器未连接或桥接版本不一致，请重新打开桌面客户端")
    return [dict(id=s["sessionId"],title=Path(s.get("path") or "").name or s.get("title") or "未命名窗口",
                 mode=s.get("mode"),hidden=s.get("headless"))
            for s in call("session","list") if s["status"] not in ("closed","aborted")]


# All JS programs are static. Data goes through the JSON argument channel.
CONTEXT = """
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const page = pages?.find(p=>p.uuid===doc?.uuid);
if (!doc?.parentProjectUuid || !page) throw Error("请先在此窗口打开并激活原理图页");
const stable = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
if(!stable?.ok) throw Error("原理图尚未同步完成，请稍后重新检查");
async function guard(){
    const latest=await eda.dmt_SelectControl.getCurrentDocumentInfo();
    if(latest?.tabId!==doc.tabId || latest?.parentProjectUuid!==doc.parentProjectUuid)
        throw Error("工程或图页已切换，请重新检查");
}
await guard();
"""

EXPORT = CONTEXT + """
const file = await eda.sch_ManufactureData.getNetlistFile("PinGuard","Protel2");
if (!file?.size) throw Error("没有可读网表");
const text=await file.text();
await guard();
return {text,tab:doc.tabId,page:page.name,project:doc.parentProjectUuid};
"""

LOCATE = CONTEXT + """
const {ref,tab,project}=__CLI__.args;
if(doc.tabId!==tab || doc.parentProjectUuid!==project) throw Error("原理图已切换，请重新检查");
const items=(await eda.sch_PrimitiveComponent.getAll()).filter(c=>c.getState_Designator()===ref);
if(items.length!==1)throw Error("当前页无法唯一定位 "+ref+"，请打开对应图页后重新检查");
const id=items[0].getState_PrimitiveId();
await guard();
if(!await eda.sch_SelectControl.doSelectPrimitives([id]))throw Error("未选中目标器件");
const ids=await eda.sch_SelectControl.getAllSelectedPrimitives_PrimitiveId();
if(!ids.includes(id))throw Error("无法确认器件选中状态");
const x=items[0].getState_X(), y=items[0].getState_Y();
if(!await eda.dmt_EditorControl.zoomTo(x,y,200,tab))
    throw Error("选中成功但缩放失败");
return {ref,id,page:page.name};
"""


def component_values(text):
    """Read the alternating key/value pairs of JLCEDA Protel2 component blocks."""
    parts={}
    block=None
    for line in text.lstrip("\ufeff").replace("\r\n","\n").splitlines():
        line=line.strip()
        if line=="[":
            block=[]
        elif line=="]" and block is not None:
            fields=dict(zip(block[::2],block[1::2]))
            ref=fields.get("DESIGNATOR")
            if ref:
                parts.setdefault(ref,[]).append(dict(device=fields.get("PARTTYPE"),value=fields.get("Value")))
            block=None
        elif block is not None:
            block.append(line)
    return parts


def capture(session):
    from board import parse_protel, group_pins
    result = invoke(session, EXPORT)
    if not isinstance(result,dict) or not all(result.get(k) for k in ("text","project","page","tab")):
        raise ValueError("未返回完整图页信息")
    text = result.pop("text")
    result["parts"]=component_values(text)
    return group_pins(parse_protel(text)), result


def locate(session, context, ref):
    result=invoke(session,LOCATE,ref=ref,tab=context["tab"],project=context["project"])
    if result.get("ref")!=ref or not result.get("id"):
        raise ValueError("定位结果无效")
    return result


def compare(schematic, pcb):
    """Match by exact endpoint set; generated net names may differ across exports."""
    index={tuple(sorted(v)):k for k,v in pcb.items()}
    changes=[]
    exact=renamed=0
    for net,pins in schematic.items():
        other=index.pop(tuple(sorted(pins)),None)
        if other is None:
            changes.append(dict(net=net,pins=pins))
        elif other==net:
            exact+=1
        else:
            renamed+=1
    return dict(exact=exact,renamed=renamed,schematic_only=changes,
                pcb_only=[dict(net=n,pins=list(pins)) for pins,n in index.items()])

PREVIEW=CONTEXT+"""
const {tab,project}=__CLI__.args;
if(doc.tabId!==tab || doc.parentProjectUuid!==project)throw Error("图页已切换，请重新检查");
const blob=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab);
if(!blob || !blob.size || blob.size>6000000)throw Error("当前画布无法预览");
const bytes=new Uint8Array(await blob.arrayBuffer());
let raw="";
for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));
await guard();
return {mime:blob.type,base64:btoa(raw)};
"""


def preview(session,context):
    import base64
    image=invoke(session,PREVIEW,tab=context["tab"],project=context["project"])
    if not isinstance(image,dict) or not isinstance(image.get("base64"),str) or not image.get("mime"):
        raise ValueError("未收到画布图片")
    data=base64.b64decode(image["base64"],validate=True)
    if not data.startswith((b"\x89PNG\r\n",b"\xff\xd8\xff",b"RIFF")):
        raise ValueError("未知的画布图像格式")
    if image["mime"] not in ("image/png","image/jpeg","image/webp"):
        raise ValueError("不支持的画布格式")
    return image
