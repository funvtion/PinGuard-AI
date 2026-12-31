"""Replay the public run offline without resending any data."""
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.qwen_run import QUESTION
from studio import read, CASES
from project_review import project


def verify(record):
    if record.get("case")!="nucleo" or record.get("question")!=QUESTION:
        raise ValueError("仅支持内置 STM32 公开验证")
    audit=record["audit"]
    if audit.get("status")!="selected" or record.get("attempts")!=1:
        raise ValueError("未采用有效模型选择，请勿将本地回退计为通过")
    local=project(*read(*CASES["nucleo"]),question=QUESTION)
    for key in ("alerts","total","covered","uncovered","missing","counts","eligible","compared","plans","items"):
        if record[key]!=local[key]:
            raise ValueError("本地复算不一致："+key)
    expected=local["audit"]["offered"]
    ids=audit["selected"]
    if (audit["offered"]!=expected or not isinstance(ids,list) or any(type(i)!=int for i in ids)
            or sorted(ids)!=sorted(i["id"] for i in expected)):
        raise ValueError("模型选择未覆盖全部预期候选")
    executed=[dict(id=i,net=local["items"][i]["net"],tool="compare") for i in ids]
    if audit["executed"]!=executed:
        raise ValueError("工具执行记录与选择不一致")
    return dict(networks=[i["net"] for i in executed],alerts=local["alerts"],
                tokens=audit["usage"].get("total_tokens"),model=audit.get("model"))


if __name__=="__main__":
    try:
        path=Path(sys.argv[1]) if len(sys.argv)>1 else max((ROOT/"out").glob("dispatch-*/dispatch.json"),key=lambda p:p.stat().st_mtime_ns)
        if path.is_dir():
            path=path/"dispatch.json"
        print(json.dumps(verify(json.loads(path.read_text(encoding="utf8"))),ensure_ascii=False))
        print("本地复算一致。文件本身不能独立证明云端请求来源。")
    except (OSError,KeyError,TypeError,ValueError,AttributeError) as exc:
        print("未通过复核，请检查记录路径和内容。",exc)
        sys.exit(1)
