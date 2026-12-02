# 执行配方（v7 零坐标）

本 Skill 的关键：执行 Agent 只做**内容抽取**，布局/渲染/导出由 `scripts/build_artifact.py` 确定性完成。

1. 先写 `result.json` 的 partial 占位。
2. 读 `/input/case.json` 与材料，抽取 逐页标题、要点、主张、来源定位、证据（每条带来源），每条带 source_anchor。
3. 按 `examples/spec_example.json` 格式写 `/app/work/spec.json`（**不填 x/y 坐标**）。
4. 运行 `python /skills/weekly-skill/scripts/build_artifact.py --spec /app/work/spec.json --out /app/output --name deliverable`。
5. 看 `build_report.json`：`missing_source_anchor` 必须为 0；产物见 `artifacts`。
6. 回填 result.json 的 success/partial、artifacts、evidence_map、export_checks、usage_gain_evidence。

## 构建器三模式
- svg：零坐标自动分层布局，activate=箭头 / inhibit=T 形端，分层 SVG+PDF+PNG
- chart：数据驱动出图 + 可编辑 CSV/JSON；matplotlib 缺失自动 reportlab 兜底
- pptx：可编辑 PPTX + 每页备注(主张/来源/证据) + 证据映射页 + PDF

## 反例（不要做）
- 不要手填坐标浪费预算；不要让 agent 手写绘图代码；不要补造材料外的实体/数值。

## v14 起始文件继承（核心）
- 若 /input 有 .pptx/.potx 模板或 case.json 指明起始 deck：把绝对路径写进 spec.json 的 `source_template` 字段。构建器用 `Presentation(模板路径)` 打开，在真实母版/版式/主题上适配（保留主题色/字体/母版继承），build_report 会记 `template_inherited=true`。这是模板适配题的核心得分点，务必先检查 /input。
- 没有起始文件就不填该字段，构建器自动从零生成（已验证的稳定回退）。**不要编造不存在的模板路径。**
