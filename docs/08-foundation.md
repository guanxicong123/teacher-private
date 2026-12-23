# 08 基座开发与运行

当前基座使用同仓库 Vue 3 + TypeScript + Element Plus 与 Django 5.2 + DRF。开发时 Vite 代理 `/api/` 到 Django。发布时前端编译产物放入应用的 `web` 目录，由 WhiteNoise 提供资源，Django 提供页面入口与 API。

界面采用 Element Plus 默认主题，使用标准容器、菜单、卡片、表单和信息展示组件。项目样式仅补充页面布局与间距。

## 已实现范围

- 全新实例在数据库迁移时自动创建默认超级管理员和用户账号，安装启动后直接登录。凭据见 [默认账号](../DEFAULT_ACCOUNTS.md)，两个角色均可在登录后修改自己的密码。
- 登录、退出、会话恢复与 CSRF 校验。未登录访问班级接口返回 401，用户修改班级返回 403。
- 班级新增、查询、编辑、删除、归档和恢复。支持搜索、全局当前班级选择、刷新后恢复选择。
- 用户只读访问班级标识、名称与归档状态。管理员备注由服务端过滤。班级修改和删除检查记录版本，过期提交返回 409。
- 统一 HTTP 入口、数据库迁移、服务器 PostgreSQL 与单机 SQLite 配置、双版本出包接入。
- Windows 启动器自动迁移、迁移前及每日首次启动的 SQLite 快照、回环地址监听、端口冲突回退、单实例入口和托盘退出。

班级目前尚无学生和事件关联。后续新增关联模型时需扩展删除影响预览和关联保护，并保持归档后的业务只读要求。完整文件备份恢复、Office 模板及业务模块仍按需求实施。当前 SQLite 快照只覆盖基座数据库。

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

写请求携带 `X-CSRFToken`。前端先获取 session，再提交登录，成功后使用新 token。修改密码保留当前会话，其他会话在下次请求时重新登录。状态修改统一依赖服务端角色校验。班级 ID 使用 UUID，学号等学生业务尚待后续模块接入。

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

当前后端 20 项用例覆盖默认账号生成、已有账号及改后密码保留、登录退出、修改密码及会话、CSRF、用户字段过滤和越权、班级生命周期、过期提交、自定义监听与域名探活、Windows 端口独占、重复启动及独立出包检查。浏览器覆盖默认账号登录、两种角色修改密码及重新登录、建班编辑、班级切换、归档恢复、退出登录、只读展示及直接越权请求。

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
