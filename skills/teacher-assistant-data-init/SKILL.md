---
name: teacher-assistant-data-init
description: 初始化教师工作助手的数据（学生花名册、家长信息、班务结构、后续的事件、成绩等可导入实体）。当用户提供一个班级或某业务的 Excel/表格文件并要写入系统，或要求把数据导入/初始化到教师工作助手时使用。负责按实体字段字典理解任意表格格式、校验并调用 API 幂等写入；不执行宏，不猜值，不把敏感信息写进日志或对话。
---

# 教师工作助手 · 数据初始化

把老师提供的 Excel / 表格文件，安全、幂等地写入「教师工作助手」。系统定义“能接受哪些字段”，本 skill 负责理解任意表格格式并归一化后再写入。

## 发现支持的实体

先读 `references/index.json`。它列出当前可导入的实体、状态和各自字段字典路径。只处理 `status=ready` 的实体；`draft` 只是已上线业务的字段预览，仍需等待幂等初始化契约（不得用于自动写入）；`planned` 表示系统尚未提供对应业务，不臆造字段。

每个实体的字段、枚举、匹配键、权限和导入规则，都放在 `references/schemas/<entity>.json`。主流程保持不变，新增实体只新增/更新一个 schema 文件。

## 当前两个来源文件

- 家长端收集：`data/import/家长端收集.xlsx`（`明细列表` 工作表，A–Y 共 25 列，第 1 行为表头，之后每行一名学生）。先创建 `parent_collection_batch`，再用 `parent_collection_response` 的 `import` 端点按 `student_number` 幂等写入；字段与源表中文表头映射见 schema `source_header_map`。
- 班务合集：`data/import/班务合集.xlsm`（禁用宏读取）。对应实体按工作表拆分：`座位表x3`→seating_plan+seat，`班干部`→class_role，`值日表x2`/`清洁考勤`→duty_assignment，`物品购置`→item_purchase，`D502`/`D507`→dorm_bed，`课程表X1`→course_entry。`花名册` 工作表是周计分表、`KPI` 是成绩，本轮不导入（score 仍 planned）。
- 座位、宿舍、课程表的**源表单元格/行列/上下铺映射和导入顺序**见 `references/class-affairs-import.md`。座位 `row`/`column` 必须存原表坐标（如 `row="5", column="C"`），不要再用顺序编号；宿舍上下铺以源表标注为准（源表偶数床号=上铺、奇数床号=下铺）；课程按星期列和节次行映射。

## 必须遵守的通用约束

1. **不要执行宏。** 解析 `.xlsm` 时禁用宏，只读取数据。
2. **不要猜值。** 无法确定或冲突的取值标记为“待确认”，不编造默认值。
3. **不要泄露隐私。** 姓名、证件、电话、健康等敏感内容不写入日志、源码或最终回复；用计数和摘要说明。
4. **只写目标班级/目标范围。** 以实体的 `scope` 和字段字典为准。
5. **只由管理员写入。** 普通用户只读；导入使用超级管理员会话。
6. **缺行不删除、空值不覆盖。** 源文件没有的已有记录不能被导入删除；空单元格默认保留原值。
7. **重复提交不重复写入。** 导入可重试且结果一致。

## 标准流程

1. 读 `references/index.json`，确认目标实体 `status=ready`。
2. 读对应 `references/schemas/<entity>.json`，获取字段、匹配键、枚举、权限和 API 端点。
3. 确认管理员凭据和目标班级/范围；缺失则先创建班级。
4. 只读解析源文件：列出工作表、表头、合并单元格、数据行数和类型，先不写入。
5. 建立列映射：把源表表头/取值映射到字段字典；记录无法确定的列和取值。
6. 归一化并校验：必填、唯一、枚举、文本长度、空值语义；存在阻断错误时停下向老师确认。
7. 幂等写入：按该实体的 `match_keys`（源数据含稳定 `id` 时优先按 `preferred_match_keys`）匹配，分别新增或更新。
8. 复核并汇报：逐项说明 `created / updated / unchanged / conflict / error` 及数量，不输出敏感明细。

## 幂等写入规则

- 先拉取目标范围的现有记录。
- 匹配顺序：优先 `preferred_match_keys`，否则用 `match_keys`。
- 已存在且字段一致：`unchanged`，跳过。
- 已存在且字段不同：`updated`，带上当前 `version`。
- 不存在：`created`。
- 绝不按行号或姓名自动覆盖；源文件缺失某行不触发删除；确需删除须老师单独确认。

## API 基础

基础地址：服务器 `https://47.120.37.126`；Windows 单机 `http://127.0.0.1:18680` 或实际安装端口。

- `GET /api/auth/session/`：取得 `csrf_token` 和当前用户。
- `POST /api/auth/login/`：`{username, password}` 登录，返回新 CSRF token。
- 写请求需带 `X-CSRFToken`，并带 `Origin` / `Referer`。
- `GET /api/classes/`：分页，支持 `search`、`archived`。
- `POST /api/classes/`：`{name, description?}` 创建班级（管理员）。

各实体自己的端点写在它的 schema 文件 `api` 块里；`student` 实体现有端点见 `references/schemas/student-roster.json`。

## 结果与验收

完成后只汇报：

- 目标实体、班级/范围与导入记录总数。
- `created / updated / unchanged / conflict / error` 各多少。
- 枚举分布（如走读/住宿/半走读人数）。
- 已忽略的源表列、所有“待确认”冲突项（用列名或规则描述，不暴露敏感值）。
- 建议老师复核的点，例如源表隐藏列、缺失列、非标准枚举。

家长信息与班务结构是 `ready` 实体；事件仍是 `draft`（不要自动导入事件）。导入只写目标班级，且敏感字段不得进入汇报。

## 维护约定

系统每增加一个可导入实体，或修改现有实体字段时，同步：

1. 新增/更新 `references/schemas/<entity>.json`，递增 `schema_version`，更新 `system_version` 和 `changelog`。
2. 在 `references/index.json` 登记该实体及状态。
3. 需要时更新 `references/add-entity.md` 里的示例。

AI 永远先读 index 和对应 schema，不依赖记忆或过期字段。字段格式以 `references/schema-format.schema.json` 为准。
