# 学术 PPT 模板与格式适配（TFA）· 可执行技术配方

> 回应评审 "more complete and rigorous"。SKILL §2 是原则，本文件是可照做的实现。**核心：把内容做实，把产物交给已实测的构建器。**

## 0. 工具探测（约 30 秒，禁止臆断）
```python
import importlib, shutil
for m in ("pptx", "PIL", "reportlab", "fitz"):
    try:
        mod = importlib.import_module(m); print("OK", m, getattr(mod, "__version__", "?"))
    except Exception as e:
        print("MISS", m, type(e).__name__)
for b in ("soffice", "libreoffice"):
    print("BIN", b, shutil.which(b))
```
构建器对缺依赖会优雅降级并在 `build_report.json.warnings` 记录；如 PDF 预览用 reportlab 文本渲染而非 LibreOffice，须在 `export_checks`/`uncertainties` 如实写明，不假报字体嵌入或分辨率。

## 1. 规格填写 → 一键构建（主路径）
1. 读 `/input/case.json` 的真实材料，按 §2 建账本（每条带 `source_anchor`）。
2. 参照 `examples/spec_example.json` 的**填写粒度**，写 `/app/work/spec.json`：`slides` 逐页写 title/bullets/claim/source_anchor/evidence；每页一个主张。
3. 运行：
```bash
python scripts/build_artifact.py --spec /app/work/spec.json --out /app/output --name presentation
```
4. 读 `build_report.json`：确认 `ok=true`、`missing_source_anchor=0`、主产物与预览件存在；否则补规格重跑。

### PPT 类 spec 结构（`mode: pptx`）
- `title` / `subtitle`: 封面标题与副标题（含听众/时长/页数约束）。
- `slides`: `[{title,bullets,claim,source_anchor,evidence}]` —— 每页一个主张（`claim`），`bullets` 为可讲要点，`source_anchor` 指回材料图/表/章节，`evidence` 为图表编号/数据定位。
构建器产出：可编辑 PPTX（每页标题+正文+备注写"主张/来源/证据"，并自动追加一页"证据映射"）+ PDF 预览。

## 2. 填满的账本样例（演示填写粒度；真实案例按材料替换）
```json
{
  "mode": "pptx",
  "case_id": "DEMO-NOT-A-REAL-CASE",
  "title": "示例：CRISPR 筛选研究报告（演示值，非真实案例）",
  "subtitle": "组会汇报 · 12 分钟 · 8 页",
  "slides": [
    {
      "title": "研究问题",
      "bullets": [
        "筛选耐药相关基因",
        "基于全基因组 CRISPR 文库"
      ],
      "claim": "识别耐药关键基因",
      "source_anchor": "paper.pdf 第1页摘要",
      "evidence": "Fig S1"
    },
    {
      "title": "方法",
      "bullets": [
        "文库转染",
        "药物筛选",
        "测序计数"
      ],
      "claim": "CRISPR 筛选流程可复现",
      "source_anchor": "paper.pdf 第2页 Methods",
      "evidence": "Fig 1"
    },
    {
      "title": "关键结果",
      "bullets": [
        "命中基因 A、B",
        "验证实验一致"
      ],
      "claim": "基因 A 为主要耐药因子",
      "source_anchor": "paper.pdf 第3页 Fig2",
      "evidence": "Fig 2"
    }
  ]
}
```

## 3. 反模式（这些会掉分）
- 规格里复制示例演示值、或用占位文字 → 内容不真实，正确性/完整性判低。
- 元素/页没有 `source_anchor` → 可核验性判低，`missing_source_anchor>0` 必须修。
- 抑制画成激活、上下游颠倒、图表编号错位、数值改单位 → 硬错误，直接判不正确。
- 只交位图、文字不可选、图层不可拆 → 可编辑性判低。
- 假报 PDF 字体嵌入/分辨率，或把缺依赖写成"已核验" → 可靠性判低。
- 长篇自述代替真实产物 → "文字自述不能替代实际运行证据"。

## 4. 交付前自检
```bash
python scripts/verify_result.py /app/output/result.json
```
单次运行、按报告修正明显问题即可，不必循环到 PASS；结论记入 `change_log`。
