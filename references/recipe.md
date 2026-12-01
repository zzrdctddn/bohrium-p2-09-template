# 执行配方（v8 结果契约强化）

本 Skill 的关键：**执行 Agent 只做内容抽取与逐字引用；状态判定、证据回查、合同镜像由确定性脚本完成。**

## 一、目录与命令

1. `python /skills/weekly-skill/scripts/init_result.py --case /input/case.json --out /app/output/result.json`
2. 读 `/input/case.json` 与材料；抽实体/关系/数据/页主张，每条带 `source_anchor` + `evidence`。
3. 写 `/app/work/spec.json`（零坐标，见下方模式）。
4. `python /skills/weekly-skill/scripts/build_artifact.py --spec /app/work/spec.json --out /app/output --name deliverable`
5. `python /skills/weekly-skill/scripts/finalize_result.py --case /input/case.json --spec /app/work/spec.json --build /app/output/build_report.json --result /app/output/result.json --out /app/output`
6. `python /skills/weekly-skill/scripts/verify_result.py /app/output/result.json`

## 二、每条内容的最小证据形态

```json
{
  "id": "e1",
  "label": "材料中的实体名",
  "kind": "process",
  "group": "input",
  "source_anchor": "materials[0].txt 第2段 Fig1A",
  "evidence": {
    "file": "materials[0].txt",
    "locator": "第2段 Fig1A",
    "quote": "材料中逐字连续原文片段"
  }
}
```

- `source_anchor` 给人看，可含段落/页码/图表号。
- `evidence.quote` 给脚本回查，必须是材料中**逐字连续**片段；不要改写、不要概括、不要跨页拼接。
- 材料没有就写 `missing_information`，不要补造实体、数值、单位或引用。

## 三、三种 spec 模式

- `svg`：`elements` + `relations`（`type`: activate/inhibit/relate/...）+ `legend`；自动分层，抑制用 T 形端点。
- `chart`：`datasets`（`series`/`labels`/`values`/`unit`/`evidence`）+ `chart_type`；绘图数据原样存 CSV/JSON。
- `pptx`：`slides`（`title`/`bullets`/`claim`/`source_anchor`/`evidence`）；每页备注与证据映射页自动生成。

## 四、状态规则（由 finalize 脚本执行）

- `parse.status`：材料能否读取。`ok` / `partial` / `failed`。
- `case_status`：合同是否答完。`complete` / `incomplete` / `blocked`。
- `status`：只有 `case_status=complete` 且九项硬校验通过才写 `success`；否则 `partial` 或 `blocked`。
- 任一必填字段为空 → `incomplete`；出现 `missing_information` → `blocked`；逐字引用未命中 → `incomplete`。

## 五、反例（不要做）

- 不要写 `status=ok/success` 却留下空答案；不要让 `parse.status` 和 `case_status` 混成一个字段。
- 不要填 x/y 坐标；不要让 Agent 手写绘图代码。
- 不要把示例里的 DEMO 值当真实案例答案。
- 不要声称实测了字体嵌入/分辨率/增益，除非产物或材料里真有记录。
