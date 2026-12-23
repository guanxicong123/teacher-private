# 08 基座开发与运行

当前基座使用同仓库 Vue 3 + TypeScript + Element Plus 与 Django 5.2 + DRF。开发时 Vite 代理 `/api/` 到 Django。发布时前端编译产物放入应用的 `web` 目录，由 WhiteNoise 提供资源，Django 提供页面入口与 API。

界面采用 Element Plus 默认主题，使用标准容器、菜单、卡片、表单和信息展示组件。项目样式仅补充页面布局与间距。登录后的应用外壳固定为视口高度：顶部栏与侧边栏固定，仅中间 `.content` 区域独立纵向滚动（`overflow-y: auto`），避免整个页面随内容滚动。

## 已实现范围

- 全新实例在数据库迁移时自动创建默认超级管理员和用户账号，安装启动后直接登录。凭据见 [默认账号](../DEFAULT_ACCOUNTS.md)，两个角色均可在登录后修改自己的密码。
- 登录、退出、会话恢复与 CSRF 校验。未登录访问班级接口返回 401，用户修改班级返回 403。
- 班级新增、查询、编辑、删除、归档和恢复。支持搜索、全局当前班级选择、刷新后恢复选择。
- 用户只读访问班级标识、名称与归档状态。管理员备注由服务端过滤。班级修改和删除检查记录版本，过期提交返回 409。
- 学生花名册按班级嵌套管理：保留文本学号（班内唯一）、姓名、走读/住宿/半走读和课间餐标记。管理员可新增、查询、编辑、删除；普通用户仅获得学号、姓名、住宿安排等白名单字段，课间餐标记、版本和时间不下发。归档班级的学生数据只读；学生修改和删除检查版本，返回 409 表示过期。
- 班级存在学生时禁止删除并返回学生人数，页面引导先移除学生或归档；学生记录保留稳定 UUID，关联事件的学生不能直接删除。批量导入由数据初始化 skill 负责，不提供固定 Excel 解析页面。
- 事件核心（仅超级管理员）：事件按班级年月日班内序号编号（`YYYYMMDD-XXX`，每天重置、不随编辑变化）；支持多选本班参与学生、发生日期/日期待核实、四段时段、11 个固定事件类型、优先级跟进标记。事件可修改、带版本删除、结案（可记处理结果）和重新开启，结案后仍可编辑。
- 处理时间线支持 11 种固定记录类型及各自字段子集，按日期与上午/下午/晚上/时间不详排序，日期待核实记录单列在最后；记录可追加、编辑、删除，均检查版本，归档班级只读。
- 通知按“事件 + 参与学生 + 关系（父亲/母亲/监护人/其他）”独立维护四种状态：待通知、暂不通知、已尝试联系、已通知；支持沟通内容、暂不通知原因、计划日期。设计划日期时自动生成/更新关联待办（不重复），标记已通知时完成该通知的未完成待办，不自动结案。
- 待办为事件后续动作，支持手动新增、编辑、完成/重新打开、删除，无数量上限；没有日期的待办一直显示，日期可为今天/已逾期/未来。完成最后一条未完成待办且事件为跟进中时，响应标记 `all_todos_done` 并展示事件过程摘要，允许老师直接确认结案或进入事件详情；完成待办本身绝不自动结案，仍有未完成待办时也允许从详情手动结案并提示未完成数。
- 事件列表支持姓名/学号/编号/标题/描述/处理内容/家长沟通内容搜索，及学生、类型、状态、发生日期范围、处理日期范围、日期待核实筛选；学生历史按事件和跨事件时间线查看，其他学生的单独谈话不会出现在该生时间线，全事件共用记录标注范围。
- 事件管理、待办事项、学生历史入口仅超级管理员可见；普通用户对事件/待办/历史所有接口均返回 403，列表、详情、摘要都不下发。
- 附件底座（0.4.0）：`apps.files.FileAsset` 存储原始名称、相对路径、扩展名、大小、SHA-256、MIME、类别与上传者；原件位于 `DATA_DIR/attachments/`，数据库存相对路径。支持 JPG/JPEG/PNG、PDF/DOC/DOCX/XLS/XLSX/PPT/PPTX、MP3/M4A/WAV、MP4；默认单文件上限 `TA_MAX_ATTACHMENT_BYTES`=50 MiB，线上 Nginx 通过 64 MiB multipart、300 秒读写超时。
- 事件附件：`EventAttachment` 归属一个事件，事件内编号 `A001` 起；可关联多个处理记录，也可直接挂在事件上；区分事件原始材料/学生自述/其他并可指定参与学生。同一事件内相同 SHA-256 重复上传复用既有附件并补充关联，不重复保存；同名不同内容不覆盖。支持版本修改、旋转 0/90/180/270、排序、删除，删除时清理原件。上传、预览、下载、导出均只允许 SUPER_ADMIN，并校验事件所属班级；归档班级仍可读取/导出但不可上传、修改、删除、重排。
- 附件查看：预览/下载由受控接口返回并带 `Content-Disposition`；支持 HTTP `Range` 206/416（音视频拖动播放），PDF 以同源允许的 iframe 内嵌预览，图片旋转只影响展示/导出副本，Office 文件显示信息和原件下载。逐文件上传进度、失败原因与重试互不影响，支持多选、拖入、粘贴剪贴板图片。
- 材料导出（0.4.1 简化）：用户点击事件详情“导出整件事件”或事件列表行“导出”后，直接下载该事件的完整材料 ZIP，**不弹选择框、不提供格式/学生/记录/附件勾选、不提供班级批量导出**。每次导出固定包含该事件全部处理记录、通知对象、待办事项、附件原件与目录；请求体中的旧筛选字段或类型字段会被忽略，始终导出整件事件。无附件仍可正常导出。
- 完整包固定含 `00_事件材料目录.xlsx`、`01_事件情况及处理经过.docx`、`02_事件处理时间线.xlsx` 及按来源/类别分类的 `03_…` 至 `11_…` 原件目录，目录在 Excel 中给出相对链接与“打开原件”。`02_事件处理时间线.xlsx` 固定包含三个工作表：`处理时间线`（全部记录）、`通知对象`（全部通知及状态/内容/计划日期）、`待办事项`（全部待办及备注/学生/截止日期/完成状态）；DOCX情况说明同样包含全部记录、通知、待办与附件目录。
- 一致性：导出前后核验全部附件原件存在、大小与 SHA-256 一致；缺失/损坏返回 409 和具体附件编号/文件名/原因，不报告完整成功。旧的多格式导出入口、选定范围脱敏逻辑、班级台账/多事件材料包接口和前端组件已移除。
- 统一 HTTP 入口、数据库迁移、服务器 PostgreSQL 与单机 SQLite 配置、双版本出包接入。
- Windows 启动器自动迁移、迁移前及每日首次启动的 SQLite 快照、回环地址监听、端口冲突回退、单实例入口和托盘退出。

花名册目前只包含基础身份和班务字段，尚无家长收集批次、成绩、座位、宿舍等。事件核心和附件/整件事件材料导出已可用；处理情况核对完整视图、Office 在线预览、自动备份/恢复仍未实现。后续新增关联模型时需扩展删除影响预览和关联保护，并保持归档后的业务只读要求。当前 SQLite 快照只覆盖基座数据库；开发阶段自动备份暂不实施，真实长期使用前补齐。

## Windows 开发环境

需要 Python 3.13、Node.js 22.12 以上和 npm。项目的 Python 版本与依赖范围由根目录 `pyproject.toml` 和 `.python-version` 指定，Python、npm 依赖分别使用已提交锁定文件安装。

在项目根目录执行以下命令。

```powershell
uv venv --python 3.13 .venv
uv pip sync backend/requirements-dev.txt
npm --prefix frontend ci
.\scripts\dev.ps1
```

浏览器打开 `http://127.0.0.1:5173`，使用 [默认账号](../DEFAULT_ACCOUNTS.md) 登录。系统初始班级列表为空。右上角「修改密码」用于修改当前账号的密码，需要验证原密码，并确认至少 10 位的新密码。新密码采用框架的常见密码与相似度校验。

`dev.ps1` 管理两个开发进程，Ctrl+C 后清理子进程。日志位于 `data/dev-logs`。也可分别在两个终端运行以下命令。

```powershell
.venv\Scripts\python backend/start.py --mode development
npm --prefix frontend run dev
```

开发数据默认保存在项目 `data` 目录。退出登录后页面清空账户与班级状态。密码忘记时，由实例维护人员在对应数据配置下运行 Django 的 `changepassword 用户名` 命令。

## 接口约定

| 方法与路径 | 行为 |
| --- | --- |
| GET `/api/health/` | 数据库连接和应用标识检查 |
| GET `/api/auth/session/` | 当前账号和 CSRF token |
| POST `/api/auth/login/` | 用户名、密码登录，返回账户与轮换后的 CSRF token |
| POST `/api/auth/logout/` | 销毁会话并返回新的 CSRF token |
| POST `/api/auth/password/` | 当前账号修改密码，提交 `old_password`、`new_password`、`new_password_confirm` |
| GET `/api/classes/` | 分页班级列表，支持 `search` 和 `archived=true/false` |
| POST `/api/classes/` | 管理员新增班级，字段为 `name`、可选 `description` |
| GET `/api/classes/{id}/` | 读取班级详情，按角色返回字段 |
| PATCH `/api/classes/{id}/` | 管理员修改名称、备注或归档状态，提交当前整数 `version` |
| DELETE `/api/classes/{id}/` | 管理员删除班级，JSON 请求体提交当前 `version` |
| GET `/api/classes/{class_id}/students/` | 当前班级花名册分页列表，支持 `search` 按姓名或学号查找 |
| POST `/api/classes/{class_id}/students/` | 管理员新增学生，提交 `student_number`、`name`、`boarding`（`DAY`/`BOARDING`/`HALF_DAY`）、`snack_marker` |
| GET `/api/classes/{class_id}/students/{student_id}/` | 读取当前班级的一名学生，按角色过滤字段 |
| PATCH `/api/classes/{class_id}/students/{student_id}/` | 管理员修改姓名、学号、住宿或课间餐，提交当前整数 `version` |
| DELETE `/api/classes/{class_id}/students/{student_id}/` | 管理员删除学生，JSON 请求体提交当前 `version` |
| GET/POST `/api/classes/{class_id}/events/` | 管理员分页事件列表（含多条件筛选）/创建事件 |
| GET/PATCH/DELETE `/api/classes/{class_id}/events/{event_id}/` | 事件详情（含参与学生、记录、通知、待办）/修改/带 version 删除 |
| POST `/api/classes/{class_id}/events/{event_id}/close/`、`reopen/` | 结案（可带 outcome）/重新开启，均提交当前 version |
| GET/POST `/api/classes/{class_id}/events/{event_id}/records/` | 时间线/追加处理记录；`records/{record_id}/` 支持 GET/PATCH/DELETE |
| GET/POST `/api/classes/{class_id}/events/{event_id}/notifications/` | 四态通知列表/创建；`notifications/{id}/` 支持 PATCH/DELETE |
| GET/POST `/api/classes/{class_id}/events/{event_id}/todos/` | 事件待办列表/新增；`todos/{todo_id}/` 支持 PATCH/DELETE，完成返回 `event_remaining_todos`、`all_todos_done` |
| GET `/api/classes/{class_id}/todos/` | 当前班未完成待办总览，支持 `scope=all/today/overdue/undated/upcoming` |
| GET `/api/classes/{class_id}/students/{student_id}/events/` | 学生按事件历史、跨事件时间线与统计（仅管理员） |
| GET/POST `/api/classes/{class_id}/events/{event_id}/attachments/` | 管理员附件列表（可按 category/source/student/record 筛选）/ multipart 单文件上传（`file`、可选 `record_id`、`source`、`student`） |
| PATCH/DELETE `/api/classes/{class_id}/events/{event_id}/attachments/{attachment_id}/` | 修改旋转、来源、指定学生、关联处理记录（带 version）/ 删除附件与原件 |
| POST `/api/classes/{class_id}/events/{event_id}/attachments/reorder/` | 提交当前事件全部附件 ID 的完整顺序 |
| GET `/api/classes/{class_id}/events/{event_id}/attachments/{attachment_id}/preview/`、`download/` | 管理员 inline 预览或附件下载，支持 `Range: bytes=…`（206/416）；缺失返回 404 |
| POST `/api/classes/{class_id}/events/{event_id}/exports/` | 导出整件事件完整材料 ZIP；不需要请求体选择范围/格式，传旧字段也会被忽略；始终包含全部记录、通知、待办与附件 |

学生路由嵌套在班级下，班级归属只取自 URL，不接受请求体改写；换用其他班级 ID 访问学生返回 404。`search` 只在当前班级内生效。写请求携带 `X-CSRFToken`，修改密码保留当前会话，其他会话在下次请求时重新登录，状态修改统一依赖服务端角色校验。教师/管理员的班级详情带有 `student_count`，普通用户不会收到该字段。

已归档班级须先提交 `archived=false` 和当前 `version` 恢复，再编辑名称或备注。删除前页面提示确认。冲突返回 409，老师刷新后核对当前记录再操作。

## 双版本构建与运行

统一入口沿用 [参数化出包手册](05-release.md)。Windows 构建环境需要已安装项目开发依赖和 Inno Setup 6，可用 `TA_ISCC` 指定 `ISCC.exe`。前端在同一批次中构建一次。

```powershell
.\scripts\release.ps1 -Target all -Version 0.1.5
```

服务器 ZIP 包含 Django 应用、迁移、前端产物、模板目录与服务端依赖锁。Windows EXE 包含 Python 运行时及应用，冻结入口默认选择 desktop 模式。构建过程使用隔离数据目录运行冻结程序 `--check`，失败则中止本次发布。

单机版安装后，首次启动创建 `%LOCALAPPDATA%\TeacherAssistant\Data` 并打开浏览器。重复启动打开已有实例，浏览器关闭后可从托盘重新打开，托盘退出会停止服务。程序文件和数据目录分别管理。

服务器运行前，维护人员在独立配置中设置以下变量。

| 变量 | 配置内容 |
| --- | --- |
| `TA_MODE` | `server` |
| `TA_DATA_DIR` | 独立持久化数据目录，必填 |
| `TA_SECRET_KEY` | 独立生成并长期保留的 Django 密钥，必填 |
| `TA_ALLOWED_HOSTS` | 允许访问的主机名，以逗号分隔 |
| `TA_CSRF_TRUSTED_ORIGINS` | 实际 HTTPS 入口，多个以逗号分隔 |
| `PGHOST`、`PGPORT`、`PGDATABASE`、`PGUSER`、`PGPASSWORD` | PostgreSQL 连接信息 |
| `TA_HOST`、`TA_PORT` | 内部监听地址与端口，默认 `127.0.0.1:18680` |

解压 ZIP 后安装 `requirements-server.txt`，随后在该应用目录运行以下命令。

```powershell
python manage.py migrate
python start.py
```

服务器执行迁移后自动创建默认双账号，与 Windows 单机版一致。升级已有实例时保留已有账号和已修改的密码。服务器会话 Cookie 要求 HTTPS，正式访问由反向代理提供 HTTPS。服务托管、证书和运维策略见 [部署说明](04-deployment.md)。

## 验证入口

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python backend/manage.py makemigrations --check --dry-run
npm --prefix frontend run build
npm --prefix frontend run test:e2e
node scripts/test-plan.cjs
.venv\Scripts\python backend/start.py --mode development --check
```

浏览器测试首次使用前执行 `npm --prefix frontend exec -- playwright install chromium`。测试自动创建隔离数据目录。生产构建会运行 `npm ci`，浏览器测试应在该步骤完成后执行。

当前后端 43 项用例覆盖默认账号、登录退出、改密及会话、CSRF、班级生命周期、学生 CRUD/唯一性/跨班/归档只读/版本冲突/删除保护、事件核心与通知/待办全流程，以及附件：上传、SHA-256 去重、同名不覆盖、多记录关联、旋转/重排、Range 206/416、下载原件、跨班/普通用户/归档限制、校验失败原因、级联清理、原文完整性、整件事件 ZIP 结构与相对链接、三工作表（记录/通知/待办）内容、旧筛选字段被忽略、批量导出接口已移除、缺件损坏 409。浏览器 5 项流程覆盖原基座/花名册、事件全链路、普通用户隔离、小视口固定布局，以及附件多文件上传→失败重试→图片旋转预览→关联记录→详情/列表直接下载整件事件 ZIP（且不存在旧导出对话框和班级批量按钮）。

### 0.2.1 花名册交付验证

| 验证内容 | 结果 |
| --- | --- |
| SQLite 后端测试 | 26 项通过，覆盖走读/住宿/半走读 |
| 服务器 PostgreSQL 15.20 | `students.0001_initial` 与 `students.0002_alter_student_boarding` 迁移成功；线上验证管理员学生增改、学号/姓名检索、重复学号拒绝、版本冲突 409、普通用户字段过滤与写入 403、有学生时删除班级 409 |
| 真实花名册导入 | 线上导入用户提供的 49 行花名册并按源表核对；重复执行不新增、不更新。源表隐藏列中的“半走读”保留为 `HALF_DAY`，源表缺失的课间餐保持未标记 |
| 线上 Chromium | 管理员和只读用户均显示 49 行、学号搜索准确；管理员可见课间餐标记和写操作，只读用户不可见；零 HTTP 错误 |
| 前端 | TypeScript 检查与 Vite 生产构建通过 |
| 学生接口 | 班级嵌套、字段过滤、版本冲突、归档只读、班级删除保护全部有自动化覆盖 |

最新产物位于 `releases/production/0.2.1/all`（服务器 ZIP 与 Windows 安装包均已生成并通过发布清单校验）。阿里云在 2026-12-23 16:09 全新生成了 `admin` / `user` 与空学生表后升级至 0.2.1，并已导入用户提供的真实班级花名册用于功能验证；真实学生个人信息不写入源码和本文档。部署与备份记录另见交接文档。

### 0.4.1 附件与整件事件导出验证（导出简化）

| 验证内容 | 结果 |
| --- | --- |
| 本地后端 | 43 项通过（附件/导出 4 项）；`makemigrations --check` 无遗漏 |
| 本地浏览器 | 5 项通过；覆盖上传/去重/坏格式/重试、图片预览旋转、关联记录，详情“导出整件事件”与列表行“导出”直接下载完整材料 ZIP，断言旧“导出材料”多选对话框、选定材料、导出班级材料入口不存在 |
| 本地前端 | `vue-tsc --noEmit` 与 Vite 生产构建通过 |
| 线上升级 | 0.4.0 → 0.4.1：无新增迁移/依赖，真实717班49学生、虚构验证班11事件/25记录/13待办保留 |
| 线上 API | 临时班隔离验收：3 个附件、重复去重、非法扩展名400、Range206、旋转/重排/搜索；另建通知对象与待办后，一次 POST 空请求体导出整件事件：ZIP 含全部原件，DOCX含通知内容和待办标题，XLSX含 `处理时间线`、`通知对象`、`待办事项` 三表；旧 `kind`/`record_ids`/`attachment_ids`/`student_ids` 被忽略仍返回整件事件；旧班级批量导出URL为404；普通用户403；清理后 file_assets/attachments/stored_files 均为0 |
| 线上 Chromium | 详情页无“导出材料”多选按钮，点击“导出整件事件”直接触发下载完整材料 ZIP（新约47.6KB，含00/01/02与原件），零 HTTP错误；原事件场景与固定布局回归通过 |
| 产物 | `releases/production/0.4.1/all` 服务器 ZIP 与 Windows EXE 生成、manifest 校验一致，线上运行0.4.1；Nginx仍为64m/300s；升级前备份 `pre-0.4.1-20261223-211324` |

### 0.3.0 事件核心交付验证

| 验证内容 | 结果 |
| --- | --- |
| SQLite 后端测试 | 39 项通过，其中事件核心新增 13 项 |
| 浏览器 | 3 项流程通过，新增事件完整纵向流程与待办总览/过程摘要/结案引导/学生历史/普通用户隔离 |
| 前端 | TypeScript 检查与 Vite 生产构建通过 |
| 事件模型 | 四项表：事件、处理记录、通知对象、待办；事件编号、参与者、四态通知、类型记录字段子集、版本与归档只读均已测试 |
| 发布 | `releases/production/0.3.0/all` 生成服务器 ZIP 与 Windows 安装包，并部署到线上验证 PostgreSQL 迁移、真实班级数据保留与接口/浏览器功能 |

### 0.3.1 布局修复验证

| 验证内容 | 结果 |
| --- | --- |
| 本地浏览器 | 4 项通过；新增布局回归在 1280×520 视口下确认 `.content.scrollHeight > clientHeight`，滚动内容后 `.topbar`、`.sidebar` 坐标与侧栏高度不变、`window.scrollY=0`、文档高度不超过视口、`content overflow-y=auto` |
| 线上 Chromium | 访问虚构场景事件详情（1188px 内容区），滚动内容 `scrollTop 0→728`，顶栏/侧栏 top 仍为 0、侧栏高度 520px，页面文档不滚动 |
| 数据与升级 | 0.3.0 → 0.3.1 无新增迁移，默认账号、真实 717班49学生、虚构验证班11事件/25记录/13待办均保留 |
| 产物 | `releases/production/0.3.1/all` 服务器 ZIP 与 Windows EXE 生成，SHA-256/大小与 manifest 一致，已部署线上 |

### 0.1.5 默认账号交付验证

| 验证内容 | 结果 |
| --- | --- |
| SQLite / PostgreSQL 16 | 各 20 项后端测试通过 |
| 浏览器 | 2 项流程通过，包含两种默认账号登录、修改密码及再次登录 |
| 双版本构建 | ZIP 与 EXE 生成，冻结入口检查通过 |
| 本机隔离安装 | 安装 EXE 后，两组默认凭据均可直接登录，修改密码后重启仍可登录 |
| Windows 启动 | 已占用端口回退、重复启动已有实例、正常运行时独立执行检查均通过 |

最新产物位于 `releases/production/0.1.5/all`。本机验证使用隔离的安装和数据目录，验证后已卸载测试程序。覆盖升级及换机恢复继续按部署验收执行。

| 0.1.1 基座验证记录 | 结果 |
| --- | --- |
| SQLite / PostgreSQL 16 | 各 14 项后端测试通过 |
| 浏览器全流程 | 1 项跨角色全流程通过 |
| 前端 | TypeScript 检查与 Vite 生产构建通过 |
| 发布参数 | 12 组用例通过 |
| 0.1.1 双版本正式构建 | ZIP 与 EXE 生成，manifest 文件大小与校验值核对通过 |
| Windows 冻结入口 | 隔离数据下迁移、HTTP、Vue 入口检查通过 |
| 服务器 ZIP | 干净 Python 虚拟环境安装包内依赖，中文路径解压，PostgreSQL 迁移及域名白名单、指定监听地址下启动检查通过 |

0.1.1 构建使用 Python 3.13.12、Node.js 22.21.1、Django 5.2.20、PyInstaller 6.22.3 与 Inno Setup 6.7.4。依赖完整版本见两个 Python 锁定文件和 `frontend/package-lock.json`。产物位于 `releases/production/0.1.1/all`。

干净 Windows 电脑上的安装、覆盖升级、卸载重装及换机恢复仍需后续验收。事件模块 E01–E14 和学生 Excel 回导属于后续业务交付。
