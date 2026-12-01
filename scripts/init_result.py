#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create an honest result.json skeleton from /input/case.json before any work."""
import argparse, json, os, re

SCHEMA_KEYS = {"type","description","required","properties","items","enum","default","title",
               "additionalProperties","minimum","maximum","minItems","maxItems","pattern"}

def contract_keys(case):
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
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(here, "contract_fields.json"), encoding="utf-8") as f:
                keys = [k for k in json.load(f).get("required", []) if isinstance(k, str)]
        except Exception:
            keys = []
    return keys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output/result.json")
    a = ap.parse_args()
    try:
        with open(a.case, encoding="utf-8") as f:
            case = json.load(f)
    except Exception as e:
        case = {"__load_error__": str(e)}
    cid = case.get("case_id") or case.get("caseId") or case.get("id") or ""
    keys = contract_keys(case)
    base = {
        "case_id": cid,
        "status": "partial",
        "parse": {"status": "pending", "source_case": a.case, "load_error": case.get("__load_error__")},
        "case_status": "incomplete",
        "method": "v8-result-contract",
        "contract_fields": keys,
        "artifacts": {},
        "evidence_map": {},
        "document_structure": {},
        "export_checks": {},
        "usage_gain_evidence": {},
        "uncertainties": [],
        "human_review_items": [],
        "change_log": [{"step": 1, "action": "init_result", "reason": "honest skeleton created before execution"}],
        "verification": {
            "contract_fields_complete": False,
            "case_id_matches": False,
            "artifacts_exist": False,
            "source_anchors_present": False,
            "evidence_quotes_verified": False,
            "export_checks_recorded": False,
            "usage_gain_evidence_recorded": False,
            "change_log_recorded": True,
            "status_consistent": False,
            "notes": []
        }
    }
    for k in keys:
        base.setdefault(k, None)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=2)
    print("init_result: case_id=%s contract_fields=%d -> %s" % (cid, len(keys), a.out))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
