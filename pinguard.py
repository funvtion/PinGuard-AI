"""PinGuard command line and agent tool surface."""
import argparse
import json
import sys
from pathlib import Path
from board import read_board
from rules import check
from repair import repair


def run():
    parser = argparse.ArgumentParser(description="PinGuard AI")
    parser.add_argument("board")
    parser.add_argument("profile", nargs="?")
    parser.add_argument("--net")
    parser.add_argument("--project",action="store_true",help="按风险排序，列出未覆盖网络并在本机试算")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--parts", action="store_true")
    parser.add_argument("--apply-copy", metavar="NEW_DIR")
    parser.add_argument("--html", metavar="NEW_FILE")
    args = parser.parse_args()
    if args.project:
        if not args.profile or args.net or args.plan or args.parts or args.apply_copy:
            parser.error("--project 需要网表与档案，仅可配合 --html")
        from studio import read
        from project_review import project
        board, profile, report = read(Path(args.board), Path(args.profile))
        result = project(board,profile,report)
        if args.html:
            from report import render
            with open(args.html,"x",encoding="utf8") as f:
                f.write(render(dict(report,overview=result)))
        return result
    if args.plan and (not args.profile or not args.net or args.apply_copy or args.html or args.parts):
        parser.error("--plan 仅用于已指定档案和网络的只读试算")
    board = read_board(args.board)
    if args.parts:
        if not args.net or args.profile or args.apply_copy or args.html:
            parser.error("--parts 仅用于单网络的工程查询")
        from schematic import inspect_parts
        pins = board[args.net]
        return dict(net=args.net, pins=pins, parts=inspect_parts(args.board, {p.rsplit(".",1)[0] for p in pins}))
    if not args.profile:
        if args.apply_copy or args.html:
            parser.error("请提供档案")
        return board if not args.net else {args.net:board[args.net]}
    profile = json.loads(Path(args.profile).read_text(encoding="utf-8-sig"))
    if args.plan:
        from plan import propose
        return propose(board, profile, args.net)
    if args.apply_copy:
        if not args.net or args.html:
            parser.error("修改副本需要 --net，报告请在复验阶段生成")
        return repair(args.board, profile, args.net, args.apply_copy)
    rows = check(board, profile)
    if args.net:
        rows = {args.net:rows[args.net]}
    report = dict(total_networks=len(board), reviewed=len(set(rows)&set(board)), results=rows)
    if args.html:
        from report import render
        with open(args.html,"x",encoding="utf8") as f:
            f.write(render(report))
    return report


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(run(), ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, KeyError, ValueError, IndexError, TypeError, AttributeError) as exc:
        print(f"PinGuard: {exc}", file=sys.stderr)
        sys.exit(2)

