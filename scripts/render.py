"""Deterministic methods-section skeleton renderer.

Turns the agent's extracted ``facts.json`` (plus optional ``conflicts.json`` from
``structured.py reconcile``) into an evidence-anchored skeleton the agent fills with
prose: run coverage table, sourced parameter table, conflict list, reproducibility
checklist (with missing repro-essential items as shortest follow-up questions), and
the raw evidence table. This moves the table/quantitative admin work off the agent's
budget so the writing itself gets the tokens.

stdlib only. Exit codes: 0 ok; 2 malformed input (honest JSON error on stdout).
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REPRO_ESSENTIAL = {
    "seed": (r"seed|随机种子|随机种", "随机种子"),
    "environment": (r"env|environment|版本|version|cuda|python|torch|依赖", "软件环境与版本"),
    "hardware": (r"gpu|hardware|硬件|device|显存|vram|cpu", "硬件"),
    "command": (r"command|命令|cmd|script|启动|运行命令", "执行命令"),
    "dataset": (r"dataset|数据集|数据|split|划分|corpus|bench", "数据集版本与划分"),
}
PARAM_NAME_RE = re.compile(r"[a-z_][a-z0-9_]*|\u4e00-\u9fff+", re.I)


def _load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": type(exc).__name__, "detail": str(exc)}, ensure_ascii=False))
        sys.exit(2)


def render(facts: dict, conflicts: dict | None) -> str:
    facts_list = facts.get("facts") if isinstance(facts, dict) else None
    if not isinstance(facts_list, list):
        facts_list = []
    facts_list = [f for f in facts_list if isinstance(f, dict)]

    rec = (conflicts or {}) if isinstance(conflicts, dict) else {}
    run_coverage = rec.get("run_coverage") or []
    review_conflicts = rec.get("review_conflicts") or []

    lines: list[str] = []
    lines.append("# 方法与实验章节骨架（确定性渲染，供撰写与核对；来源锚点逐条保留）")
    lines.append("")
    lines.append("> 本骨架由 render.py 从 facts.json / conflicts.json 确定性生成：参数表、冲突表、复现清单与缺口追问全部带 `文件+定位` 锚点。"
                 "撰写时逐条转写为正文，不得引入表中不存在的数值；缺口按追问清单向作者确认。")
    lines.append("")

    # ---- 1. Run coverage table
    if run_coverage:
        lines.append("## 1 运行覆盖总表（写得全）")
        lines.append("")
        lines.append("| 运行 | 参数 | 状态 | 依据类型 |")
        lines.append("|---|---|---|---|")
        for rc in run_coverage:
            run = rc.get("run", "?")
            for fld in rc.get("fields") or []:
                src = ",".join(f"{k}×{v}" for k, v in (fld.get("source_kinds") or {}).items()) or "-"
                lines.append(f"| {run} | {fld.get('parameter','')} | {fld.get('status','')} | {src} |")
        lines.append("")

    # ---- 2. Parameter table
    lines.append("## 2 参数与来源表（写得准）")
    lines.append("")
    lines.append("| 参数 | 取值 | 单位 | 运行 | 来源文件 | 定位 | 依据 |")
    lines.append("|---|---|---|---|---|---|---|")
    conflict_keys = {(c.get("run"), c.get("parameter")) for c in review_conflicts}
    for f in facts_list:
        mark = " ⚠冲突" if (f.get("run"), f.get("parameter")) in conflict_keys else ""
        lines.append(
            f"| {f.get('parameter','')}{mark} | {json.dumps(f.get('value'), ensure_ascii=False)} "
            f"| {f.get('unit','') or '-'} | {f.get('run','')} | {f.get('file','')} | {f.get('locator','')} | {f.get('basis','source_unspecified')} |"
        )
    lines.append("")

    # ---- 3. Conflicts
    if review_conflicts:
        lines.append("## 3 冲突清单（说得住：并列呈现，不得擅自取舍）")
        lines.append("")
        for c in review_conflicts:
            lines.append(f"### 运行 {c.get('run')} / 参数 {c.get('parameter')}")
            lines.append("")
            for obs in c.get("observations") or []:
                lines.append(f"- 值 `{json.dumps(obs.get('value'), ensure_ascii=False)}`（{obs.get('file','')}:{obs.get('locator','')}，依据 {obs.get('basis','source_unspecified')}）")
            lines.append("- 处置：优先采信与本次运行绑定的展开参数或实际日志；被覆盖的配置值保留并注明覆盖关系；无法证明同运行时并列标记。")
            lines.append("")

    # ---- 4. Reproducibility checklist
    lines.append("## 4 复现清单（做得着）")
    lines.append("")
    runs = sorted({str(f.get("run", "")) for f in facts_list})
    for run in runs:
        rfacts = [f for f in facts_list if str(f.get("run", "")) == run]
        names = " | ".join(str(f.get("parameter", "")).lower() for f in rfacts)
        lines.append(f"### 运行 {run}")
        lines.append("")
        for key, (pat, label) in REPRO_ESSENTIAL.items():
            hit = re.search(pat, names, re.I)
            if hit:
                sample = next(f for f in rfacts if re.search(pat, str(f.get("parameter", "")), re.I))
                lines.append(f"- ✅ {label}：`{json.dumps(sample.get('value'), ensure_ascii=False)}`（{sample.get('file','')}:{sample.get('locator','')}）")
            else:
                lines.append(f"- ❌ {label}：材料未记录 → 最短追问：\"{run} 的{label}是什么（文件/命令/取值）？\"")
        lines.append("")

    # ---- 5. Gaps
    lines.append("## 5 缺口与追问清单（说得住）")
    lines.append("")
    n_missing = 0
    if run_coverage:
        for rc in run_coverage:
            for fld in rc.get("fields") or []:
                if fld.get("status") == "missing":
                    n_missing += 1
                    lines.append(f"- 缺失：运行 {rc.get('run')} 的 `{fld.get('parameter','')}` 无任何材料记录 → 向作者确认或标 `not_reported`。")
    if n_missing == 0:
        lines.append("-（run_coverage 无 missing 项；缺口以 §4 ❌ 项与冲突处置为准）")
    lines.append("")

    # ---- 6. Evidence table
    lines.append("## 6 原始证据表（逐条可回溯）")
    lines.append("")
    lines.append("| # | run | 参数 | 取值 | 文件:定位 |")
    lines.append("|---|---|---|---|---|")
    for i, f in enumerate(facts_list, 1):
        lines.append(f"| {i} | {f.get('run','')} | {f.get('parameter','')} | {json.dumps(f.get('value'), ensure_ascii=False)} | {f.get('file','')}:{f.get('locator','')} |")
    lines.append("")

    malformed = rec.get("malformed_input") or facts.get("malformed_input") if isinstance(facts, dict) else None
    if malformed:
        lines.append("## 7 输入告警（诚实披露）")
        lines.append("")
        for m in malformed:
            lines.append(f"- {json.dumps(m, ensure_ascii=False)}")
        lines.append("")

    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    sp = sub.add_parser("skeleton", help="Render the methods-section skeleton from facts.json (+ optional conflicts.json)")
    sp.add_argument("--facts", required=True)
    sp.add_argument("--conflicts", default=None)
    sp.add_argument("--out", required=True)
    args = ap.parse_args()

    facts = _load(Path(args.facts))
    conflicts = _load(Path(args.conflicts)) if args.conflicts else None
    text = render(facts, conflicts)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "out": str(out),
        "facts": len([f for f in (facts.get("facts") or []) if isinstance(f, dict)]) if isinstance(facts, dict) else 0,
        "conflicts": len((conflicts or {}).get("review_conflicts") or []) if isinstance(conflicts, dict) else 0,
        "bytes": len(text.encode("utf-8")),
    }, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # last-resort: honest JSON error, never a bare traceback
        print(json.dumps({"ok": False, "error": type(exc).__name__, "detail": str(exc)}, ensure_ascii=False))
        sys.exit(2)
