# 05 参数化出包手册

## 入口与产物

在项目根目录的 PowerShell 中调用统一入口。构建机需要 Node.js、Python 和所选目标的工具链。老师的 Windows 电脑只需要安装最终离线包，服务器版只需要浏览器。出包不会连接生产服务器、修改运行中的数据库或上传文件。

~~~powershell
.\scripts\release.ps1 -Target server  -Version 1.0.0
.\scripts\release.ps1 -Target windows -Version 1.0.0
.\scripts\release.ps1 -Target all     -Version 1.0.0
~~~

| 目标 | 分发脚本 | 正式发布文件 |
| --- | --- | --- |
| server | scripts/server.cjs | TeacherAssistant-Server-1.0.0.zip |
| windows | scripts/windows.cjs | TeacherAssistant-Setup-1.0.0-x64.exe |
| all | 依次调用上述两个脚本 | 同一批次下的 ZIP 与 EXE，前端只编译一次 |

版本号采用 X.Y.Z，每段为 0 至 65535 的十进制整数，不使用前导零。输出位于 releases/production/版本号/目标/，同时包含 manifest.json 与 SHA-256、文件大小。目标目录已存在就终止。双版本构建中任一步骤失败，不发布该批次。测试产物使用不同应用名、安装目录和 releases/probe 路径。

## 基座未完成时的验证

~~~powershell
node scripts/test-plan.cjs
.\scripts\release.ps1 -Target all -Version 0.1.0 -Plan
.\scripts\release.ps1 -Target server -Version 0.1.0 -Smoke
.\scripts\release.ps1 -Target all -Version 0.1.0 -Smoke
~~~

- 计划模式只输出目标、文件名和发布位置，不检查外部工具或写文件。也可直接调用 node scripts/release.cjs all 0.1.0 --plan。
- 测试模式使用 scripts/probe.py，避开尚未建立的业务工程。服务器验证包解压后运行 python start.py --check，自动检测本机 HTTP 响应并退出。Windows 验证安装包启动后应显示带版本号的 OK 页面，按回车退出。
- 服务器验证包只需要 Node.js 与 Python 3.11 以上。Windows 或 all 需要 Windows x64、64 位 Python、PyInstaller 6、支持 x64compatible 的 Inno Setup 6。TA_PYTHON 和 TA_ISCC 可指定解释器和编译器路径，未指定时依次查找项目 .venv、PATH 中的 Python、与 Node.js 同包的 Windows Python。Inno Setup 默认通过 PATH 查找 ISCC.exe。
- 测试模式会在打包过程中按目标运行服务端探针或 Windows 冻结程序的本机 HTTP 自检。任一检查失败即停止发布。测试模式不连接真实 PostgreSQL，不会启动正式工作台。只有业务工程接入且双端通过部署测试后才能发布正式版。

## 正式构建输入约定

| 输入 | 要求 |
| --- | --- |
| frontend/package.json、package-lock.json | npm ci 和 npm run build 成功，产出 frontend/dist/index.html 与资源文件 |
| backend/start.py | 统一运行入口。冻结版选择单机配置，非冻结版选择服务器配置。按入口所在目录读取 web、templates 和 VERSION，数据目录独立 |
| backend/manage.py、config、apps | 提供 config/wsgi.py 和 apps/__init__.py。业务模块、模板与迁移按目录收集 |
| backend/requirements-server.txt | 服务端依赖锁随 ZIP 提供，在服务器独立虚拟环境安装。ZIP 不包含数据库、证书或 Python 运行时 |
| templates/builtin | 仅放允许分发的空白 .xlsx、.docx 和映射 JSON，不放老师真实材料 |
| deploy/windows/installer.iss | 定义当前用户安装、快捷方式、启动和卸载。生产启动器应持有 Local\TeacherAssistantRunning 互斥锁 |
| deploy/windows/pyinstaller.args.json | 可选字符串数组，用于第三方插件和动态导入。发布前在隔离的构建环境安装项目所需 Windows 依赖 |

**服务器版。** 在服务端新版本目录解压 ZIP，创建 Python 3.13 虚拟环境，安装 requirements-server.txt，按第 04 篇配置独立数据库和文件根目录。完成备份与迁移后由服务管理器启动 start.py。域名、证书、服务器系统和备份位置属于部署环境，不应写死在出包命令里。

**单机版。** PyInstaller 生成 onedir，Inno Setup 将整个目录封成离线 EXE。编译和安装都在 Windows 验证。模板、迁移和静态资源不得依赖开发目录。签名、升级回滚和用户数据保留需要用真实运行入口单独验收。

**上线前检查。** 发布目录不纳入源码管理。只使用经审核的干净构建输入，检查 ZIP 和安装目录中是否混入环境变量文件、媒体文件、真实数据或凭据。分别验证新装、升级、恢复、导入回导及受限用户下载。

## 已验证的范围

2026-12-22 在 Windows 11 x64 使用 Node.js 24.22.3、Python 3.12.14、PyInstaller 6.22.3 和 Inno Setup 6.7.4 运行了 0.0.2 双目标测试出包。两个探针通过本机 HTTP 自检，生成服务器 ZIP、Windows 安装 EXE 和 manifest.json。测试使用独立临时工具链，未将编译器安装到系统或修改全局 PATH。正式业务版仍按 Python 3.13 选型执行验证。

测试包只验证构建、分包与本机进程启动。它不含正式前后端、账号、班级或真实数据库，不能供老师日常使用。Windows 安装向导、升级和卸载仍需在独立测试机验证。
