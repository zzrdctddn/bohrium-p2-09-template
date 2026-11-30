# 学术 PPT 模板与格式适配（TFA）· 可执行技术配方

> 本配方回应评审 "more complete and rigorous"。SKILL §2 是原则，本文件是可照做的实现。预算紧时**先读本文件再动手**：把"完整严谨"拆成工具调用、代码骨架、自检命令与填满的账本样例。示例值仅演示**填写粒度**，真实案例必须用模板/材料实际内容替换。

## 0. 工具探测（第一步，约 30 秒，禁止臆断）
```python
import importlib, shutil
for m in ("pptx", "fitz", "PIL"):
    try:
        mod = importlib.import_module(m); print("OK", m, getattr(mod, "__version__", "?"))
    except Exception as e:
        print("MISS", m, type(e).__name__)
for b in ("libreoffice", "soffice", "pdftoppm", "fc-list"):
    print("BIN", b, shutil.which(b))
```
本题核心是**真实继承模板母版/版式**：有模板文件则 `Presentation(template)` 打开真实版式；无 renderer 时交 PPTX + 版式核对表并在 `uncertainties` 写明，不假报渲染一致。

## 1. 最小代码骨架：读真实模板 → 继承版式 → 逐页合规
关键点：写进真实 layout 的占位符（母版继承关系可查），不新建空白文本框绕过模板。
```python
from pptx import Presentation
from pptx.util import Pt
import json, os

plan = json.load(open("/app/work/adapt_plan.json", encoding="utf-8"))
# plan: [{"idx","title","bullets","layout_idx","source_anchor","adapt_note"}]
contract = json.load(open("/app/work/template_contract.json", encoding="utf-8"))
# contract: {"font":"...","title_pt":28,"body_pt":18,"footer":"...","theme_color":"...","slide_w_in":13.33}
tpl_path = contract.get("template_path")
prs = Presentation(tpl_path) if tpl_path and os.path.exists(tpl_path) else Presentation()
layouts = prs.slide_layouts
adapt_log = []
for p in plan:
    idx = min(p.get("layout_idx", 1), len(layouts) - 1)
    s = prs.slides.add_slide(layouts[idx])
    if s.shapes.title:
        s.shapes.title.text = p["title"]
        for r in s.shapes.title.text_frame.paragraphs:
            for run in r.runs: run.font.size = Pt(contract.get("title_pt", 28))
    body = next((ph for ph in s.placeholders if ph.placeholder_format.idx == 1), None)
    if body and p.get("bullets"):
        for t in p["bullets"]:
            para = body.text_frame.add_paragraph()
            para.text = t; para.font.size = Pt(contract.get("body_pt", 18))
    s.notes_slide.notes_text_frame.text = "来源：" + p["source_anchor"]
    adapt_log.append({"page": p["idx"], "layout": layouts[idx].name,
                      "note": p.get("adapt_note", "按占位符写入"), "source_anchor": p["source_anchor"]})
os.makedirs("/app/output", exist_ok=True)
prs.save("/app/output/adapted.pptx")
json.dump(adapt_log, open("/app/output/adapt_log.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
```
**硬错误防线**：只改封面前三页、其余仍用旧版式是本题典型失分 → 逐页写入 `adapt_log`（含 layout 名）；占位符不足走替代方案并记 `adapt_note`，不硬塞、不覆盖页脚/主题色。

## 2. 填满的账本样例（演示粒度；真实案例按模板/材料替换）
```json
{
  "case_id": "<原样回填>",
  "status": "success",
  "method": "TFA",
  "artifacts": {
    "editable_source": "/app/output/adapted.pptx",
    "export": ["/app/output/adapted.pdf"],
    "source_map": "adapt_log.json：每页 layout 名 + 来源；template_contract.json 为模板规则"
  },
  "evidence_map": {
    "page-1": {"claim": "封面标题与作者", "layout": "Title Slide", "source_anchor": "材料封面"},
    "page-5": {"claim": "结果：准确率 91.2%", "layout": "Title and Content",
               "adapt_note": "长标题两行不溢出", "source_anchor": "材料第5页；数值见表3"},
    "page-9": {"claim": "结论", "layout": "Title and Content", "source_anchor": "材料结论节"}
  },
  "export_checks": {"format": "PPTX/PDF", "resolution": "PDF 矢量",
    "font": "template_contract.font（探测后填实际字体名）", "color": "RGB", "linewidth": "N/A",
    "render_checks": {"pages_pptx": 10, "pages_pdf": 10, "font_missing": "none", "footer_ok": true}},
  "usage_gain_evidence": {"baseline": "基础 Agent 只修封面前三页、其余旧版式，字体换机崩版",
    "quality_delta": "读真实模板版式逐页继承，字号/页脚/主题色按 contract 落实，导出前后核对",
    "verification": "adapt_log.json 每页 layout 可查；adapted.pptx 逐页可编辑；render_checks 页数一致"},
  "uncertainties": [], "human_review_items": [],
  "change_log": [{"step": 1, "action": "按模板 3 类版式适配 10 页并逐页记录 layout", "reason": "整册一致"}]
}
```
`evidence_map` 应**逐页覆盖**，`adapt_log.json` 的页数应等于 PPTX 页数，证明整册而非前三页被适配。

## 3. 产物级自检（不是只查 result.json 字段）
```python
from pptx import Presentation
import json, os
prs = Presentation("/app/output/adapted.pptx")
n = len(prs.slides)
log = json.load(open("/app/output/adapt_log.json", encoding="utf-8"))
print("PPTX 页数:", n, "适配记录:", len(log))
assert n >= 5, "页数过少"
assert len(log) == n, "适配日志未逐页覆盖（疑似只修了部分页）"
c = json.load(open("/app/work/template_contract.json", encoding="utf-8"))
bad = []
for i, s in enumerate(prs.slides):
    if abs(prs.slide_width / 914400 - c.get("slide_w_in", prs.slide_width / 914400)) > 0.05:
        bad.append(f"第{i+1}页尺寸不符"); break
    if c.get("footer") and not any(c["footer"] in sh.text for sh in s.shapes if sh.has_text_frame):
        bad.append(f"第{i+1}页缺页脚")
print("合规问题:", bad or "none")
if os.path.exists("/app/output/adapted.pdf"):
    assert os.path.getsize("/app/output/adapted.pdf") > 1000, "PDF 过小"
print("产物级自检 PASS")
```
再运行一次 `python scripts/verify_result.py /app/output/result.json`，两次结论记入 `change_log`。

## 4. 本题"看似完成其实不完整"反模式
- 只修封面前三页 → `adapt_log` 必须逐页覆盖（§3 强校验）。
- 用空白文本框绕过模板版式 → 必须写进真实 layout 占位符，母版继承可查。
- 占位符不足却硬塞/压字号 → 走替代方案记 `adapt_note`。
- 字体缺失/换机崩版未记 → 用 §0 探测填 `render_checks.font_missing`。
- 导出 PDF 与 PPTX 页数不一致 → `render_checks` 填真实值并说明。
