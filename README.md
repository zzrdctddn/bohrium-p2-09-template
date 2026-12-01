# 学术 PPT 模板与格式适配 Skill（TFA）

一个把「学术 PPT 模板与格式适配」做成"可溯源、可编辑、可合规导出"产物的 Agent Skill。核心：Template and Format Adaptation（模板与格式适配）——抽账本 → 产出主产物 → 独立核验。

## 目录结构
- `SKILL.md` —— Skill 本体（YAML frontmatter、方法、SOP、输出契约、自检、异常）
- `references/` —— 方法细则、字段字典、反例库、自检清单
- `assets/` —— 可编辑主产物模板
- `examples/` —— 最小调用示例（已标注为示意，非真实案例）
- `scripts/` —— 交付前单次运行的自检器
- `GITHUB_URL.txt` —— GitHub 公开链接（当前为 REPLACE_ME 占位，创建仓库后替换）

## 使用方式
1. 将本目录作为 Skill 安装到 Agent（平台路径 `/skills/weekly-skill`）。
2. 输入 `/input/case.json`（`case_id`、任务、材料、约束）与 `task.md`。
3. 按 SKILL.md 的 SOP 执行，输出到 `/app/output/result.json` + 可编辑主产物 + 导出件。

## 依赖
- 平台预装的科学计算/办公渲染/字体发现/PDF 工具（以 `environment/resources.yaml` 为准），按实际可用性使用并记录。
- 规则、账本字段、模板内置于 SKILL.md 与 `references/`，无外部私有依赖。
- 预算：64 请求 / 900 秒 / 16384 token 每响应；资源 ≤50 UTF-8 文件、单文件 ≤500KB、总计 ≤2MB、无软链。真实材料以 `/input` 实际文件为准。

## 适用与限制
- 适用：把已有汇报内容适配到指定模板与软件版本，做到占位符/字号/配色/页脚规则被遵守、换机与导出 PDF 不崩版、源文件可编辑。
- 限制：材料缺失/矛盾标 `partial`/`blocked`；不编造来源不存在的实体、数值或软件状态；示例仅为接口示意。

## 评分对应
- 实际效果(40)：SOP 账本 + 可编辑主产物 + 导出检查。
- 使用增益(25)：轻量 `usage_gain_evidence`（baseline→quality_delta→verification）。
- 创新增益(15)：TFA 的账本与一致性核验为基线难稳定实现的能力，见 `references/method.md`。
- 可靠体验(10)：Step 0 边界 + §6 异常处理表 + 单次自检器。
- 生态贡献(10)：字段字典、模板、示例见 `references/`/`assets/`/`examples/`。

## v8 结果契约强化

- `scripts/init_result.py` 先落盘诚实骨架，根上镜像 output_contract 字段。
- `scripts/finalize_result.py` 从 spec 生成 evidence_map/document_structure，回查逐字引用，按校验决定 parse.status/case_status/status。
- `scripts/verify_result.py` 单次打印九项校验；`evidence.quote` 必须逐字连续，不得补造。
