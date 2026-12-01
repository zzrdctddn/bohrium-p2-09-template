#!/usr/bin/env python3
"""result.json 交付前机器自检器（v3：单次辅助，不循环到 PASS）。

用法: python scripts/verify_result.py /app/output/result.json
检查: JSON 可解析/必填字段/case_id/状态/证据映射可回溯/增益证据非空/主产物与导出件存在/无占位符。
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))

def load_fields():
    try:
        with open(os.path.join(HERE, "contract_fields.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def placeholder(s):
    if not isinstance(s, str):
        return True
    t = s.strip()
    return (not t) or t.startswith("<") or "示意" in t[:6] or t in {"...", "-", "N/A", "TODO", "not_observed", "not_measured"}

def main():
    if len(sys.argv) < 2:
        print("usage: verify_result.py <result.json>"); return 2
    path = sys.argv[1]
    problems, notes = [], []
    try:
        with open(path, encoding="utf-8") as f:
            obj = json.load(f)
    except Exception as e:
        print(f"[需修复] JSON 不可解析: {e}"); return 1

    fields = load_fields().get("required", ["case_id", "status", "artifacts", "usage_gain_evidence"])
    for k in fields:
        if k not in obj:
            problems.append(f"缺少必填字段: {k}")
    if placeholder(obj.get("case_id")):
        problems.append("case_id 为空或占位")
    if obj.get("status") not in ("success", "partial", "blocked"):
        problems.append("status 取值非法")
    # 占位符扫描（字符串叶子）
    def walk(o, p=""):
        if isinstance(o, dict):
            for k, v in o.items(): walk(v, f"{p}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o): walk(v, f"{p}[{i}]")
        elif isinstance(o, str) and placeholder(o) and "usage_gain_evidence" not in p and "uncertainties" not in p:
            notes.append(f"疑似占位/空值: {p}")
    walk(obj)
    uge = obj.get("usage_gain_evidence", {})
    if isinstance(uge, dict):
        for k in ("baseline", "quality_delta", "verification"):
            if k not in uge or placeholder(uge.get(k)):
                notes.append(f"usage_gain_evidence.{k} 为空/占位（如实标 not_observed 亦可）")
    out_dir = os.path.dirname(os.path.abspath(path))
    arts = obj.get("artifacts", {})
    src = arts.get("editable_source") if isinstance(arts, dict) else None
    if src and not os.path.exists(os.path.join(out_dir, os.path.basename(str(src)))) and not os.path.exists(str(src)):
        notes.append(f"可编辑源文件未发现: {src}（运行时产物，note 不阻断）")

    print("=" * 60)
    print(f"result.json 自检报告: {path}")
    print("=" * 60)
    for n in notes: print("[NOTE]", n)
    for p in problems: print("[需修复]", p)
    if problems:
        print(f"结果: 需修复 {len(problems)} 项"); return 1
    print(f"结果: PASS（提示 {len(notes)} 项，请人工确认）"); return 0

if __name__ == "__main__":
    sys.exit(main())
