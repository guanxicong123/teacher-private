# 02 技术选型

## 选型结论

服务器版和 Windows 本地单机版均为一期交付目标。共用前端、Django 业务代码、迁移和内置模板。服务器采用 PostgreSQL，Windows 版使用 SQLite。构建参数选择目标，老师无需选择数据库或配置服务。

| 层次 | 选型 | 实现边界与取舍 |
| --- | --- | --- |
| 页面 | Vue 3、TypeScript、Vite | 构建静态资源，统一浏览器入口。Node.js 仅用于构建 |
| 界面与状态 | Element Plus、Vue Router、Pinia、Axios | 普通列表、表单、路由、当前账户与班级。座位、床位、课程表按业务布局开发 |
| 后端 | Python 3.13、Django 5.2 LTS、Django REST Framework | 复用账户、会话、ORM、数据库迁移和事务。业务代码按模块拆分，共用一个进程 |
| 会话 | Django Session、CSRF 校验 | 前端和 API 同源，写操作校验会话与角色。账户密码使用框架哈希机制 |
| 持久化 | Django ORM、Migrations | 服务器用 PostgreSQL 16 和 psycopg 3，单机用 SQLite。写入事务保持简短，文件解析在写入前完成 |
| 附件 | 服务器持久化目录或 Windows 当前用户数据目录 | 文件内容留在数据目录，数据库保存相对路径、来源、归属和校验信息 |
| Excel | openpyxl | 读取工作表、验证表头、写入工作簿和填充固定单元格或循环行 |
| Word | python-docx、docxtpl | 前者按固定格式读取表格和段落，后者用预置变量和循环填充文档 |
| 服务入口 | Waitress、WhiteNoise | 服务器由 HTTPS 代理转发，单机由本机启动器监听回环地址。两端均同源提供页面与 API，附件走受控下载 |
| 发布 | PowerShell 入口、Node.js 分发、Python 打包 | 服务器交付应用 ZIP。Windows 采用 PyInstaller onedir 和 Inno Setup，运行时托盘使用 pystray。两版均分离程序与数据 |
| 验证 | Vitest、pytest、Playwright | 前端状态、权限与数据处理、浏览器全流程。另做干净 Windows 试装 |

## 文件处理边界

| 格式 | 一期承诺 | 限制 |
| --- | --- | --- |
| .xlsx | 结构化导入、局部更新、固定模板填充、按可见范围导出 | 保留前导零和文本证件号。公式结果不能可靠读取时提示核对 |
| .xlsm | 为现有班务合集提供专用读取与迁移 | 不执行宏，不覆盖源文件，不承诺导出宏、控件或全部图形 |
| .docx | 固定表单导入、单份及批量生成 | 只接受已识别的段落或单元格布局，结构变化时提示模板不匹配 |
| .doc、.xls | 普通资料可保留原件 | 不承诺旧格式结构化解析。阶段性 Excel 收集按要求限定为 .xlsx |
| .ppt、.pptx | 上传归档、按权限下载 | 不依赖幻灯片编辑器 |
| .md、.jpg、.jpeg、.png | 按业务上传与查看，保留原件 | 不进入阶段性资料收集入口 |
| .pdf | 事件附件归档、在线预览、原件下载及打包 | 按事件权限访问，阶段性资料仍按其既定格式范围收集 |
| .mp3、.m4a、.wav、.mp4 | 事件录音及视频上传、在线播放、暂停、进度拖动、倍速、原件下载及打包 | 保留原件。可播放编码组合及上传大小限制通过部署测试确认，编码不受支持时提供原件下载 |

事件附件提供多文件上传、拖入及截图粘贴，逐文件显示进度和失败重试。预览、音视频分段读取及下载均走受控接口。完整材料包采用 ZIP，包含 DOCX、XLSX 和原件，目录使用离线可用的相对链接。细则见 [事件记录与历史追溯](07-event-traceability.md)。

## 保持简单的边界

不建设在线 Excel 编辑器、通用视图引擎、自定义表单、字段配置器或模板设计器。固定选项由代码维护，不提供标签和数据字典后台。老师可调整实际业务数据，如课程节次、值日安排和考试科目。

暂不引入手机适配、macOS、多人协作、AI 服务、OCR、自动排座、微服务、消息队列、Redis、对象存储和在线更新。前端不保存可离线写入的数据库副本。

## 依赖与兼容性验收

开发时锁定并记录依赖小版本、前端构建环境、打包工具和目标架构。技术栈选择不代表依赖组合已经通过验证。发布前检查 HTTPS 和本机入口、静态资源、数据库迁移、中文文件名、Office 样张与备份恢复。模板每次改版后重新执行回归测试。

## 参考资料

- [Django 支持周期](https://www.djangoproject.com/download/) · [Python 兼容范围](https://docs.djangoproject.com/en/5.2/faq/install/)
- [Django 数据库支持](https://docs.djangoproject.com/en/5.2/ref/databases/) · [PostgreSQL 备份](https://www.postgresql.org/docs/16/app-pgdump.html)
- [openpyxl 文件读写限制](https://openpyxl.readthedocs.io/en/stable/tutorial.html) · [docxtpl 模板语法](https://docxtpl.readthedocs.io/en/latest/)
- [反向代理配置](https://docs.pylonsproject.org/projects/waitress/en/stable/reverse-proxy.html) · [Django 上线检查](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
