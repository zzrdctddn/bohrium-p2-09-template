#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-pass delivery check for v8 result.json. Prints every verification item."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HARD = ["contract_fields_complete","case_id_matches","artifacts_exist",
        "source_anchors_present","evidence_quotes_verified","status_consistent"]

def load_fields():
    try:
        with open(os.path.join(HERE,"contract_fields.json"), encoding="utf-8") as f:
            return json.load(f).get("required", [])
    except Exception: return []

def blank(s):
    if not isinstance(s,str): return False
    t=s.strip()
    return (not t) or t.startswith("<") or t in {"TODO","N/A","not_measured","not_observed","..."}

def main():
    if len(sys.argv)<2:
        print("usage: verify_result.py <result.json>"); return 2
    p=sys.argv[1]
    try:
        r=json.load(open(p,encoding="utf-8"))
    except Exception as e:
        print("[需修复] JSON 不可解析:",e); return 1
    problems, notes = [], []
    for k in ["case_id","status","parse","case_status","evidence_map","document_structure",
              "verification","artifacts","export_checks","usage_gain_evidence","change_log"]:
        if k not in r: problems.append("缺少字段: "+k)
    for k in load_fields():
        if k not in r: problems.append("缺少合同字段: "+k)
        elif r[k] in (None,"") and not isinstance(r[k],dict): problems.append("合同字段为空: "+k)
    if blank(r.get("case_id")): problems.append("case_id 为空或占位")
    if r.get("status") not in ("success","partial","blocked"): problems.append("status 取值非法")
    if r.get("case_status") not in ("complete","incomplete","blocked"): problems.append("case_status 取值非法")
    v=r.get("verification") if isinstance(r.get("verification"),dict) else {}
    for k in HARD:
        if v.get(k) is not True: problems.append("硬校验未通过: "+k)
    for k,x in v.items():
        if k not in ("notes","summary"):
            print("  [%s] %s" % ("PASS" if x is True else "FAIL", k))
    em=r.get("evidence_map") if isinstance(r.get("evidence_map"),dict) else {}
    for k,e in em.items():
        if isinstance(e,dict) and e.get("quote_verified") is False:
            problems.append("逐字引用未命中: "+str(k))
    if not em: notes.append("evidence_map 为空")
    if r.get("case_status")=="complete" and r.get("status")!="success":
        problems.append("状态不一致: complete 但 status 非 success")
    if r.get("case_status") in ("incomplete","blocked") and r.get("status")=="success":
        problems.append("状态不一致: 未完成却写 success")
    print("="*60)
    print("verification summary:",v.get("summary","n/a"))
    for n in notes: print("[NOTE]",n)
    for x in problems: print("[需修复]",x)
    if problems:
        print("结果: 需修复 %d 项"%len(problems)); return 1
    print("结果: PASS（提示 %d 项）"%len(notes)); return 0

if __name__=="__main__":
    sys.exit(main())
