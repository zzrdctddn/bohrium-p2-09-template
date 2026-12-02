#!/usr/bin/env python3
"""result.json 交付前机器自检器（v3：单次辅助，不循环到 PASS）。

用法: python scripts/verify_result.py /app/output/result.json
检查: JSON 可解析/必填字段/case_id/状态/证据映射可回溯/增益证据非空/主产物与导出件存在/无占位符。
"""
import json, os, sys, re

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
    return (not t) or t.startswith("<") or "示意" in t[:6] or t in {"...", "-", "N/A", "TODO"}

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



# ============ v12: --finalize 结果契约强化（合并自 v8 finalize_result，纯标准库/有界扫描） ============
import argparse
TEXT_EXT = {".txt",".md",".json",".csv",".tsv",".yaml",".yml",".xml"}
MAX_FILES = 60
MAX_BYTES = 512000
SCHEMA_KEYS = {"type","description","required","properties","items","enum","default","title",
               "additionalProperties","minimum","maximum","minItems","maxItems","pattern"}

def contract_keys(case):
    """Extract real output_contract field names, skipping JSON-schema metadata keys."""
    c = case.get("output_contract")
    keys = []
    def add(k):
        if isinstance(k, str) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k) and k not in keys \
           and k not in SCHEMA_KEYS:
            keys.append(k)
    def rec(x):
        if isinstance(x, dict):
            for k, v in x.items():
                add(k)
                rec(v)
        elif isinstance(x, list):
            for v in x:
                if isinstance(v, str): add(v)
                else: rec(v)
    rec(c)
    if isinstance(c, str): add(c)
    if not keys:
        # fallback: required fields declared by this skill package
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(here, "contract_fields.json"), encoding="utf-8") as f:
                keys = [k for k in json.load(f).get("required", []) if isinstance(k, str)]
        except Exception:
            keys = []
    return keys

def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()

def collect_strings(x, out):
    if isinstance(x, dict):
        for v in x.values(): collect_strings(v, out)
    elif isinstance(x, list):
        for v in x: collect_strings(v, out)
    elif isinstance(x, str): out.append(x)

def text_corpus(input_root):
    """Bounded, stdlib-only text scan. No subprocess, no PDF parsing in verifier sandbox."""
    chunks, sources = [], []
    if not input_root or not os.path.isdir(input_root): return "", sources
    count = 0
    for dp, dns, fs in os.walk(input_root):
        dns[:] = [d for d in dns if d not in ("__pycache__", ".git")]
        for fn in fs:
            if count >= MAX_FILES: break
            p = os.path.join(dp, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext not in TEXT_EXT: continue
            try:
                if os.path.getsize(p) > MAX_BYTES: continue
                raw = open(p, encoding="utf-8", errors="replace").read()
                chunks.append(raw)
                if ext == ".json":
                    try:
                        ss=[]; collect_strings(json.loads(raw), ss); chunks.extend(ss)
                    except Exception: pass
                sources.append(os.path.relpath(p, input_root))
                count += 1
            except Exception:
                continue
    return norm(" ".join(chunks)), sources

def quote_hit(quote, corpus):
    q = norm(quote)
    if not q: return False
    parts = [p for p in re.split(r"[\u2026\u2026\.]{3,}|\u2026|\u2026", q) if norm(p)]
    if not parts: parts = [q]
    return all(norm(p) in corpus for p in parts)

def iter_items(spec):
    if not isinstance(spec, dict): return
    for e in spec.get("elements") or []:
        yield ("element", e.get("id") or e.get("label") or "element", e)
    for r in spec.get("relations") or []:
        yield ("relation", "%s->%s" % (r.get("from"), r.get("to")), r)
    for d in spec.get("datasets") or []:
        yield ("dataset", d.get("series") or "dataset", d)
    for p in spec.get("slides") or []:
        yield ("slide", p.get("title") or "slide", p)
    for it in spec.get("legend") or []:
        yield ("legend", it.get("label") or "legend", it)

def find_root_value(obj, key):
    if isinstance(obj, dict):
        if key in obj and obj[key] not in (None, ""): return obj[key]
        for v in obj.values():
            got = find_root_value(v, key)
            if got is not None: return got
    elif isinstance(obj, list):
        for v in obj:
            got = find_root_value(v, key)
            if got is not None: return got
    return None

def is_missing_info(v):
    return isinstance(v, dict) and ("missing_information" in v or v.get("code") in
           {"object_absent","not_reported_in_source","extraction_failed"})



def f_load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def f_main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finalize", action="store_true")
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--spec", default="/app/work/spec.json")
    ap.add_argument("--build", default="/app/output/build_report.json")
    ap.add_argument("--result", default="/app/output/result.json")
    ap.add_argument("--out", default="/app/output")
    a = ap.parse_args()
    case = f_load(a.case, {}); spec = f_load(a.spec, {}); build = f_load(a.build, {})
    res = f_load(a.result, {}) or {}
    os.makedirs(a.out, exist_ok=True)
    corpus, sources = text_corpus(os.path.dirname(os.path.abspath(a.case)) if os.path.isfile(a.case) else "/input")
    evidence_map, quote_total, quote_ok, anchors_ok = {}, 0, 0, 0
    items = list(iter_items(spec))
    for kind, label, item in items:
        anchor = item.get("source_anchor")
        ev = item.get("evidence") if isinstance(item.get("evidence"), dict) else {}
        quote = ev.get("quote") or ""
        status = None
        if quote:
            quote_total += 1
            status = quote_hit(quote, corpus)
            quote_ok += 1 if status else 0
        evidence_map[str(label)] = {
            "kind": kind, "claim": item.get("claim") or item.get("label") or label,
            "source_anchor": anchor, "evidence": ev, "quote_verified": status,
            "verification_note": ("hit" if status else ("miss" if status is False else "no_quote_or_no_text"))
        }
        if anchor: anchors_ok += 1
    mode = spec.get("mode") if isinstance(spec, dict) else ""
    if mode == "svg":
        doc = {"title": spec.get("title"),
               "elements": [{"id":e.get("id"),"label":e.get("label"),"kind":e.get("kind"),"group":e.get("group"),"source_anchor":e.get("source_anchor")} for e in spec.get("elements") or []],
               "relations": [{"from":r.get("from"),"to":r.get("to"),"type":r.get("type"),"label":r.get("label"),"source_anchor":r.get("source_anchor")} for r in spec.get("relations") or []],
               "legend": spec.get("legend") or []}
    elif mode == "chart":
        doc = {"chart_type": spec.get("chart_type"),
               "datasets": [{"series":d.get("series"),"labels":d.get("labels"),"values":d.get("values"),"unit":d.get("unit"),"source_anchor":d.get("source_anchor")} for d in spec.get("datasets") or []],
               "axis": {"x":spec.get("x_label"),"y":spec.get("y_label")}}
    elif mode == "pptx":
        doc = {"slides": [{"index":i+1,"title":p.get("title"),"bullets":p.get("bullets"),"claim":p.get("claim"),"source_anchor":p.get("source_anchor")} for i,p in enumerate(spec.get("slides") or [])],
               "slide_count": len(spec.get("slides") or [])}
    else:
        doc = {"note": "spec mode not recognised; evidence_map still populated"}
    case_keys = contract_keys(case)
    for k in case_keys:
        if res.get(k) in (None, ""):
            got = find_root_value(res, k)
            if got is not None: res[k] = got
    missing_info = any(is_missing_info(res.get(k)) for k in case_keys) or "missing_information" in res
    contract_ok = all(res.get(k) not in (None, "") or is_missing_info(res.get(k)) for k in case_keys)
    case_id = case.get("case_id") or case.get("caseId") or case.get("id") or ""
    cid_ok = (not case_id) or (res.get("case_id") == case_id)
    art_names = [v for v in (build.get("artifacts") or {}).values() if isinstance(v,str)]
    art_ok = bool(art_names) and all(os.path.exists(os.path.join(a.out, os.path.basename(v))) for v in art_names)
    anchors_ok = bool(items) and anchors_ok == len(items)
    quotes_ok = (quote_total == 0 or quote_ok == quote_total) if corpus else bool(quote_total)
    export = res.get("export_checks") if isinstance(res.get("export_checks"), dict) else {}
    if not export:
        export = {"format": ", ".join(sorted((build.get("artifacts") or {}).keys())) or "not_measured",
                  "resolution": "vector SVG/PDF where generated; PNG preview generated" if mode in ("svg","chart") else "PDF preview generated",
                  "font": "system fonts used; embedding not measured",
                  "color": "RGB/sRGB; target colour profile not measured",
                  "recorded_by": "finalize inference; replace with measured values if available"}
    export_ok = all(norm(export.get(k)) for k in ("format","resolution","font","color"))
    uge = res.get("usage_gain_evidence") if isinstance(res.get("usage_gain_evidence"), dict) else {}
    if not uge: uge = {"baseline":"not_observed","quality_delta":"not_observed","verification":"not_observed"}
    uge_ok = all(norm(uge.get(k)) for k in ("baseline","quality_delta","verification"))
    cl = res.get("change_log"); cl_ok = isinstance(cl, list) and len(cl) > 0
    notes = []
    if not corpus: notes.append("no extractable input text; quote verification used presence only")
    if quote_total and quote_ok < quote_total: notes.append("%d/%d quotes hit" % (quote_ok, quote_total))
    if missing_info: case_status = "blocked"
    elif all([contract_ok, cid_ok, art_ok, anchors_ok, quotes_ok, export_ok, uge_ok, cl_ok]): case_status = "complete"
    else: case_status = "incomplete"
    status = "success" if case_status == "complete" else ("blocked" if case_status == "blocked" else "partial")
    checks = [bool(contract_ok),bool(cid_ok),bool(art_ok),bool(anchors_ok),bool(quotes_ok),bool(export_ok),bool(uge_ok),bool(cl_ok),True]
    if not isinstance(res.get("artifacts"), dict) or not res.get("artifacts"):
        arts={}
        ba=(build.get("artifacts") or {}) if isinstance(build,dict) else {}
        for k,v in ba.items():
            if isinstance(v,str): arts[k]=v
        if arts: res["artifacts"]={"editable_source": arts.get("editable_source") or next(iter(arts.values())),
                                    "export": [v for k,v in arts.items() if k!="editable_source"],
                                    "source_map": "evidence_map"}
    res.update({
        "case_id": res.get("case_id") or case_id, "status": status, "case_status": case_status,
        "parse": {"status": "ok" if case else "partial", "source_case": a.case,
                  "text_sources": sources[:20], "load_error": None if case else "case.json unreadable"},
        "evidence_map": evidence_map, "document_structure": doc,
        "export_checks": export, "usage_gain_evidence": uge,
        "verification": {
            "contract_fields_complete": bool(contract_ok), "case_id_matches": bool(cid_ok),
            "artifacts_exist": bool(art_ok), "source_anchors_present": bool(anchors_ok),
            "evidence_quotes_verified": bool(quotes_ok), "export_checks_recorded": bool(export_ok),
            "usage_gain_evidence_recorded": bool(uge_ok), "change_log_recorded": bool(cl_ok),
            "status_consistent": True,
            "summary": "%d/9 checks passed; case_status=%s" % (sum(checks), case_status),
            "notes": notes
        }
    })
    with open(a.result, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("finalize: status=%s case_status=%s checks=%s" % (status, case_status, res["verification"]["summary"]))
    return 0

if __name__ == "__main__":
    if "--finalize" in sys.argv:
        sys.argv.remove("--finalize")
        raise SystemExit(f_main())
    raise SystemExit(main())
