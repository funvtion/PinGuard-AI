"""Local extraction of candidate digital-input limits from text PDF data sheets."""
import argparse
import json
import math
import re
from pathlib import Path

NUMBER = r"\d+(?:\.\d+)?"
BAND = re.compile(rf"VCC\s*=\s*({NUMBER})\s*V?\s*(?:to|~|-)\s*({NUMBER})\s*V\s+({NUMBER})(?:\s*([×*])\s*VCC|\s*V)?$", re.I)


def extract(pages, supply):
    if not math.isfinite(supply) or not 0 < supply <= 100:
        raise ValueError("请填写有效供电电压")
    hits = {key:[] for key in ("vih","vil","operating_max","abs","load")}
    for page,text in enumerate(pages,1):
        section = field = None
        def add(key,value):
            hits[key].append(dict(value=round(value,9),page=page,line=line[:220]))
        for raw in text.splitlines():
            line = " ".join(raw.split()).replace("–","-").replace("−","-")
            if "Absolute Maximum Ratings" in line:
                section="abs"
            elif "Recommended Operating Conditions" in line:
                section="operating_max"
            elif "Electrical Characteristics" in line:
                section="load"
            elif re.match(r"^\d+\.\d+\s+[A-Za-z]",line):
                section=None
            if section=="operating_max":
                label = re.match(r"^V(IH|IL)\b",line,re.I)
                if label:
                    field="v"+label[1].lower()
                    continue
                m=BAND.fullmatch(line)
                if field and m and float(m[1])<=supply<=float(m[2]):
                    add(field,float(m[3])*(supply if m[4] else 1))
                if line and line!="V" and not line.upper().startswith("VCC"):
                    field=None
            if section in ("abs","operating_max"):
                m=re.fullmatch(rf"VI\s+Input voltage(?: range)?\s+-?{NUMBER}\s+({NUMBER})\s*V",line,re.I)
                if m:
                    add(section,float(m[1]))
            if section=="load" and re.match(r"^II\s+.*input\b",line,re.I):
                limits=re.findall(rf"±\s*({NUMBER})",line)
                if limits and line.endswith(("μA","µA","uA","mA")):
                    add("load",max(map(float,limits))/(1 if line.endswith("mA") else 1000))
    values={}
    for k,rows in hits.items():
        options={entry["value"] for entry in rows}
        if len(options)==1:
            values[k]=options.pop()
    return dict(supply=supply,values=values,evidence=hits,
                unresolved=[k for k in hits if k not in values])


def scan(path,supply):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError("请运行 python -m pip install -r requirements-pdf.txt") from None
    file=Path(path)
    if file.suffix.lower()!=".pdf" or not file.is_file() or file.stat().st_size>25000000:
        raise ValueError("需要 25 MB 以内的本地 PDF")
    reader=PdfReader(file)
    if reader.is_encrypted or len(reader.pages)>150:
        raise ValueError("请提供未加密、150 页以内的参数手册")
    result=extract((p.extract_text() for p in reader.pages),supply)
    result["file"]=file.name
    return result


def confirmed(result):
    if result["unresolved"]:
        raise ValueError("缺失或冲突的字段须人工核对，未生成档案")
    values=result["values"]
    if not 0<=values["vil"]<values["vih"]<=values["operating_max"]<=values["abs"]:
        raise ValueError("输入门限、工作范围或额定值矛盾")
    pages=sorted({r["page"] for rows in result["evidence"].values() for r in rows})
    return dict(role="in",**values,supply=result["supply"],
                source=f'{result["file"]} · p.{",".join(map(str,pages))} · VCC {result["supply"]:g} V')


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pdf")
    parser.add_argument("--vcc",type=float,required=True)
    args=parser.parse_args()
    print(json.dumps(scan(args.pdf,args.vcc),ensure_ascii=False,indent=2))

