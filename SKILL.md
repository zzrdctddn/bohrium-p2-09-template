---
name: tfa-template-adapt
description: 面向「学术PPT模板与格式适配」任务的 Agent Skill：从真实材料抽取内容，生成可编辑产物与可核验结果。当用户要求学术PPT模板与格式适配、需要可回溯来源与结构化 result.json 时使用。
version: 5.0.0
license: MIT
---

# 学术PPT模板与格式适配（v8 结果契约强化）

> **执行铁律**：图中/页中/图表中每个实体、数值、单位、引用都必须来自 `/input/case.json` 与材料原文；禁止补造。先落盘诚实骨架，再由校验决定状态，不让乐观状态代替证据。
> **本题焦点**：模板适配：字体/字号/配色/页边距/母版映射显式记录；保真核验

> **本题验收补充**：交付前逐条核对：字体/字号/配色/页边距/母版映射是否显式记录，是否做了保真核验。

## Workflow（严格按顺序，预算 64 请求 / 900 秒）

1. **先落盘骨架**（1 次工具调用）：
   ```
   python /skills/weekly-skill/scripts/init_result.py --case /input/case.json --out /app/output/result.json
   ```
   脚本会把 `output_contract` 的每个字段在 result 根镜像一份，并写入 `parse.status=pending`、`case_status=incomplete`、九项 `verification` 全 false。
2. **读真实输入**：用工具打开 `/input/case.json` 与全部材料文件；PDF 必须真解析，不按标签臆测。逐字记录材料路径、页码/段落/图表号。
3. **抽取内容**（唯一需要动脑的步骤）：从材料抽实体、关系类型与方向、数据、分组、图例、页主张。每一条都写两个字段：
   - `source_anchor`：人类可读定位，例如 `materials[0].txt 第2段 Fig1A`
   - `evidence`：机器可核验对象 `{"file":"材料文件名","locator":"页码/段落/图表号","quote":"逐字原文片段"}`
   材料里没有的对象/数值写 `missing_information: {"code":"object_absent|not_reported_in_source|extraction_failed","reason":"..."}`，不要猜。
4. **写零坐标 spec**：按 `pptx` 模式写 `/app/work/spec.json`，字段见 `references/recipe.md` 与 `examples/spec_example.json`。**不要填 x/y 坐标**。
5. **一键构建**：
   ```
   python /skills/weekly-skill/scripts/build_artifact.py --spec /app/work/spec.json --out /app/output --name deliverable
   ```
6. **回填并判定状态**：
   ```
   python /skills/weekly-skill/scripts/finalize_result.py --case /input/case.json --spec /app/work/spec.json --build /app/output/build_report.json --result /app/output/result.json --out /app/output
   ```
   脚本自动从 spec 生成 `evidence_map` / `document_structure`，回查逐字引用，按实际校验结果写 `parse.status`、`case_status` 与 `status`。
7. **单次自检**：
   ```
   python /skills/weekly-skill/scripts/verify_result.py /app/output/result.json
   ```
   只修明显问题，不循环到 PASS；预算将尽时保留已落盘部分结果。
> **脚本兜底**：若 `init_result.py` / `finalize_result.py` 因沙箱差异报错，不要卡住——直接按 §输出契约 手工写出 `result.json`（含 `parse.status`、`case_status`、`verification` 九项），继续构建与自检；产物与诚实状态优先于脚本是否跑通。


## Validation（九项，脚本逐条输出 pass/fail）

1. `contract_fields_complete`：合同每个必填字段都有值或合法 `missing_information`。
2. `case_id_matches`：result 根 `case_id` 与 `/input/case.json` 一致。
3. `artifacts_exist`：可编辑源与导出件真实存在。
4. `source_anchors_present`：每个实体/关系/数据/页都有 `source_anchor`。
5. `evidence_quotes_verified`：每条 `evidence.quote` 能在材料原文中回查命中。
6. `export_checks_recorded`：格式/分辨率/字体/色彩检查已记录，未实测就写未实测。
7. `usage_gain_evidence_recorded`：基线、质量差异、验证指向已写；无真实差异写 `not_observed`。
8. `change_log_recorded`：至少一条动作-原因记录。
9. `status_consistent`：`case_status` 与 `status` 由校验决定，禁止 `status=success` 而合同字段为空。

## Failure modes（症状 → 动作）

| 症状 | 动作 |
|---|---|
| 合同字段为空或 `null` | 写 `missing_information` 对象；`case_status` 自动变 `blocked`，不要写 success |
| 引用回查失败 | 缩短 `quote` 到逐字连续片段；仍失败则标 `evidence_quotes_verified=false` 并写不确定性 |
| 材料缺失/矛盾 | `parse.status=partial`；矛盾双方并列进 `human_review_items` |
| 构建器报错 | 读 `build_report.json.warnings`，补 `source_anchor` 后重跑一次 |
| 预算将尽 | 保留骨架 + 已生成产物， honesty 标 `partial`，不编造完成状态 |

## 输出契约

`result.json` 根上必须有：`case_id`、`status`、`parse.status`、`case_status`、`evidence_map`、`document_structure`、`verification`、`artifacts`、`export_checks`、`usage_gain_evidence`、`uncertainties`、`human_review_items`、`change_log`，以及 `/input/case.json` 中 `output_contract` 的每个同名字段镜像。

## 资源

`references/recipe.md`：字段字典与正反例；`examples/spec_example.json`：最小调用示例（示意，非真实案例答案）；`scripts/`：init / build / finalize / verify 四个确定性脚本；`assets/`：可编辑骨架。
