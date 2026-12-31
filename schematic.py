"""Resolve explicit and device-inherited schematic values without loading geometry."""
import json
from pathlib import Path
from collections import defaultdict


def inspect_parts(source, refs):
    root = Path(source)
    if root.suffix == ".eprj3" and root.is_file():
        root = root.parent
    if not root.is_dir():
        raise ValueError("请提供 V3 工程目录或 .eprj3 文件")
    found = {}
    for path in root.glob("sch/**/*.esch2"):
        groups = defaultdict(dict)
        library = {}
        doc, sheet = {}, 0
        with path.open(encoding="utf-8-sig") as stream:
            for line in stream:
                if not line.strip():
                    continue
                head, raw = line.rstrip().removesuffix("|").split("||",1)
                kind = json.loads(head)["type"]
                if kind == "DOCHEAD":
                    doc = json.loads(raw)
                    sheet += 1
                elif doc.get("docType") == "DEVICE" and kind == "META":
                    library[doc["uuid"]] = json.loads(raw)
                elif doc.get("docType") == "SCH_PAGE" and kind == "ATTR" and raw:
                    a = json.loads(raw)
                    groups[sheet,a["parentId"]][a["key"]] = a["value"]
        for item in groups.values():
            ref = item.get("Designator")
            if ref not in refs:
                continue
            part = library.get(item.get("Device"), {})
            found.setdefault(ref, []).append(dict(sheet=path.name, device=part.get("title"),
                value=item.get("Value") or part.get("attributes", {}).get("Value"),
                inherited=not bool(item.get("Value"))))
    for ref, items in found.items():
        found[ref] = [a for i,a in enumerate(items) if a not in items[:i]]
    return found

