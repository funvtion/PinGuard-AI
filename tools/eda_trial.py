"""A reversible Source API integration experiment on a fresh X86 sample copy only."""
import json
import sys
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from editor import call, invoke, capture, compare, locate, CONTEXT
from board import read_board
from rules import check
from repair import resistor

PAGE="ADL S PCH 600 ESPIGPIO"
NET="SMB_DATA_RESUME"
PREPARE="""
let project;
for(let i=0;i<120;i++){
  project=await eda.dmt_Project.getCurrentProjectInfo();
  if(project?.uuid && await eda.dmt_Project.waitForReady(project.uuid,3000))break;
  await new Promise(resolve=>setTimeout(resolve,500));
}
if(!project?.uuid)throw Error("工程未就绪");
const p=(await eda.dmt_Schematic.getAllSchematicPagesInfo()).find(x=>x.name===__CLI__.args.page);
if(!p)throw Error("缺少样例页");
const tab=await eda.dmt_EditorControl.openDocument(p.uuid);
if(!tab||!await eda.dmt_EditorControl.activateDocument(tab)||
   !await eda.dmt_EditorControl.waitForDocumentReady(tab))throw Error("无法激活图页");
return p.name;
"""
READ = CONTEXT + """
const a=__CLI__.args;
if(doc.parentProjectUuid!==a.project || doc.tabId!==a.tab || page.name!==a.page)throw Error('样例图页已改变');
const identity={projectId:a.project,schematicName:"SCHEMATIC1_1",pageName:a.page};
const target={...identity,designator:'YR54'};
const api=eda.sch_SourcePrimitiveComponent;
const unwrap=r=>{if(!r?.ok)throw Error(JSON.stringify(r?.error));return r.value};
const current=unwrap(await api.get(target));
"""
WRITE = READ + """
const properties={...current.properties};
if(properties.Value!==a.previous || properties['Manufacturer Part']!=='0402WGF2201TCE')throw Error('样例器件不符');
for(const key of ['Symbol','SymbolName','Device','DeviceName','Devices','Footprint','FootprintName','Footprints','Unique ID'])delete properties[key];
properties.Value=a.next;
await guard();
unwrap(await api.update({...identity,primitiveId:current.primitiveId,properties}));
const saved=unwrap(await eda.sch_SourceDocument.waitForPersistReady({projectId:a.project,timeoutMs:60000}));
if(saved?.notApplicable)throw Error('未落盘');
const barrier=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
if(!barrier.ok)throw Error('画布未同步');
const updated=unwrap(await api.get(target));
if(updated.properties.Value!==a.next)throw Error('阻值复验失败');
for(const [key,value] of Object.entries(current.properties)){
 if(key!=='Value' && updated.properties[key]!==value)throw Error('非目标属性变化 '+key);
}
return updated.properties.Value;
"""


def training_profile(value):
    spec=json.loads((ROOT/'examples/slow.json').read_text(encoding='utf8'))['signals']['SDA']
    pins=spec["pins"]
    spec.update(pf=180,pins={"PCH2.AE54":pins["U1.1"],"Q50.3":pins["U2.2"],
                            "YR54.2":dict(pins["R1.1"],other="YR54.1",ohm=resistor(value))})
    return dict(signals={NET:spec},rails={"+3V3_DUAL":3.3})


def scenario(board,value):
    return check(board,training_profile(value))[NET]


def test_copy(sid,entry):
    def verify():
        sessions=call("session","list")
        if not any(s["sessionId"]==sid and s["origin"]=="cli" and s["headless"] and
                   Path(s["path"]).resolve()==entry.resolve() for s in sessions):
            raise ValueError("拒绝写入非测试会话")
    verify()
    if invoke(sid,PREPARE,page=PAGE)!=PAGE:
        raise ValueError("样例页加载失败")
    board,ctx=capture(sid)
    ctx.pop("parts")
    focused=locate(sid,ctx,"YR54")
    old=invoke(sid,READ+"return current.properties.Value;",**ctx)
    row=scenario(board,old)
    if resistor(old)!=2200 or not row.get("candidate"):
        raise ValueError("样例版本或测试条件不匹配")
    new=str(row["candidate"]["ohm"])
    verify()
    changed=invoke(sid,WRITE,previous=old,next=new,**ctx)
    after,second=capture(sid)
    parts=second.pop("parts")
    if resistor(parts["YR54"][0]["value"])!=resistor(changed):
        raise ValueError("网表阻值未更新")
    if after!=board or ctx!=second:
        raise ValueError("修改后网络或文档身份变化")
    checked=scenario(after,changed)
    if checked["findings"]:
        raise ValueError("试算不通过")
    diff=compare(board,read_board(entry))
    return dict(page=PAGE,focus=focused["ref"],network=NET,pins=board[NET],
                schematic_nets=len(board),exact=diff["exact"],renamed=diff["renamed"],
                unmatched={k:{x["net"]:len(x["pins"]) for x in diff[k]} for k in ("schematic_only","pcb_only")},
                note="教学压力条件，非真实芯片参数或生产改版。仅修改临时副本 Value，未更换料号。",
                original=old,trial=changed,before_ns=row["rise_ns"],after_ns=checked["rise_ns"])


def main():
    sample=ROOT.parent/"viewer_ref/samples/X86-PC-eprj3"
    if not sample.is_dir() or any(x.is_symlink() for x in sample.rglob("*")):
        raise ValueError("需要官方示例目录")
    bare=call("open","--headless")["sessionId"]
    try:
        roots=invoke(bare,"return await eda.sys_FileSystem.getProjectsPaths()")
    finally:
        call("session","close","--session",bare,"--destroy")
    with tempfile.TemporaryDirectory(prefix="PinGuard-",dir=roots[0]) as folder:
        dest=Path(folder)/sample.name
        shutil.copytree(sample,dest,ignore=shutil.ignore_patterns("*.zip","*.md"))
        entry=dest/"X86-PC-eprj3.eprj3"
        sid=call("open","--path",entry.as_posix(),"--headless","--mode","offline")["sessionId"]
        try:
            result=test_copy(sid,entry)
        finally:
            call("session","close","--session",sid,"--destroy")
        print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()

