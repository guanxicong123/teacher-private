# 新增/更新一个可导入实体

系统业务成熟后，按以下步骤同步本 skill，而不是改写 `SKILL.md` 主流程。

1. 确认实体已存在稳定模型、接口和权限规则；未实现的实体只登记到 `index.json` 的 `planned_entities`。
2. 在 `references/schemas/` 下新建 `<entity>.json`，内容遵守 `references/schema-format.schema.json`。
3. 至少写清：`scope`、`match_keys`、`preferred_match_keys`、`write_roles`、`read_roles`、每个字段的 `name/type/required/约束/空值与未知值策略`、以及 `api` 端点。
4. 在 `index.json` 的 `entities` 中登记为 `status=ready`，并把它从 `planned_entities` 移除。
5. 递增该实体 schema 的 `schema_version`，更新 `system_version` 和 `changelog`。
6. 保持“缺行不删除、空值不覆盖、重复提交幂等、未知值不猜”的通用语义；实体有例外时在 schema 中显式写明。

示例：学生花名册见 `references/schemas/student-roster.json`。
