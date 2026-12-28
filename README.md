# FitLog · 个人饮食与减脂日志

FitLog 把 Markdown 饮食笔记、训练记录和体重数据整理到一个按日期查询的网页看板里。你可以继续用自然语言记餐，也可以直接在网页上录入。系统根据已识别的食材和实际食用量，估算热量、蛋白质、脂肪和碳水化合物。

例如，记录「午餐 70g 生米，青椒炒肉（青椒 300g + 里脊肉 180g + 花生油 20g）吃了四成」时，分量规则会将括号里的食材折算为 120g 青椒、72g 里脊和 8g 油，生米仍按 70g 计算。

## 主要功能

- **每日看板**　切换 3 天、7 天或 30 天视图，按营养素筛选柱状图。悬停查看单项克数，点击查看当天饮食、训练和身体测量记录。
- **本地营养计算**　根据中文食材别名查询离线食物库，区分生重和熟重，保留食材明细与待复核项。
- **手动 Agent 分析**　导出包含原文、结构化食材和提示词的任务，交给自选模型处理。粘贴返回的 JSON，核对新旧数值后再保存。应用不会自动调用第三方模型。
- **日志管理**　支持单用户登录、新增、编辑和删除。网页修改或删除过的日期会受到保护，后续 Markdown 导入会跳过这些日期。
- **自动备份**　后端运行时每日生成快照，写入变更前也会备份。两类快照各保留最近 30 份。

> **如何读图**　淡色柱表示部分食材小计，实色柱表示手动录入或全天估算。空白表示没有计算结果。外食、带骨食材或缺少分量的菜品可能漏算，请先核对明细，再比较每日摄入。

## 技术栈

| 层级 | 技术 | 用途 |
| --- | --- | --- |
| 前端 | Vue 3、TypeScript、Vite 7 | 响应式看板、记录表单、浅色与深色主题 |
| 图表 | Apache ECharts 6 | 分组柱状图、图例筛选、单柱悬停提示 |
| 后端 | Python、FastAPI、Pydantic、Uvicorn | 登录会话、数据校验、日志与分析接口 |
| 存储 | SQLite、Python sqlite3 | 个人日志、离线食物库、在线备份 |
| 部署 | Linux、systemd、SSH 本地端口转发 | 后台运行和私有访问 |

## Windows 本地运行

### 首次克隆

建议使用 Python 3.12 或 3.13、Node.js 22.12+ 和 npm。在项目根目录打开 PowerShell，安装依赖并准备数据目录。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
New-Item -ItemType Directory -Force data
```

在第一个终端启动后端。

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend:app --host 127.0.0.1 --port 8000
```

在第二个终端进入同一目录，启动前端。

```powershell
npm.cmd run dev
```

打开 [FitLog 本地看板](http://127.0.0.1:5173/)，首次访问时设置登录密码。没有历史笔记也可以直接新增记录。后端提供 [健康检查](http://127.0.0.1:8000/api/health) 和 [接口文档](http://127.0.0.1:8000/docs)。

### 已配置的 Windows 环境

| 脚本 | 用途 | 前置条件 |
| --- | --- | --- |
| `start.cmd` | 启动或复用本地前后端并打开浏览器 | 已安装依赖，存在 `.venv`、`data` 和本机专用的 `package/bin/node.exe` |
| `import.cmd` | 预览并确认导入本地笔记 | 笔记位于导入脚本的默认目录 |
| `start-vps.cmd` | 通过 SSH 隧道访问服务器版 | 已单独配置本机 FitLogClient 和 SSH 身份 |

本地版和服务器版使用独立的账户与数据库，不会自动同步。上述专用运行环境和私钥不随仓库分发。

## 从 Markdown 导入

将以下三个 UTF-8 文件放在同一目录中。

- `饮食记录.md`　用年份标题和月日划分日志，例如 `## 26年` 下的 `12-21`，每餐一行。
- `体重记录.md`　记录称重、单位和身体围度。
- `减脂方案与饮食计划.md`　记录营养目标，计划中的示例菜单不会计入实际摄入。

把示例路径替换为你的笔记目录。先运行预览，检查 `data/review.md` 和 `data/preview.json`。

```powershell
.\.venv\Scripts\python.exe tools/import_notes.py --folder "D:\Notes\减脂"
```

确认后加入 `--apply` 写入本地数据库，刷新看板即可查看。

```powershell
.\.venv\Scripts\python.exe tools/import_notes.py --folder "D:\Notes\减脂" --apply
```

## 数据来源与隐私

食物库 `foods.sqlite` 来自 [USDA FoodData Central 的 SR Legacy 数据集](https://fdc.nal.usda.gov/download-datasets/)，中文映射见 [food-aliases.txt](food-aliases.txt)。本地计算按可食重量折算，蛋白质、脂肪和碳水分别采用每克 4、9、4 千卡。Agent 回填保留模型返回的热量值，便于对照。

个人日志位于 `data/fitlog.sqlite3`，快照位于 `data/backups/`。这些文件包含私人信息。请勿公开数据目录、SSH 私钥或含数据库的首次部署包。向外部 Agent 发送任务前，请先检查其中的饮食原文和其他生活记录。

## 开发与验证

```powershell
# 在临时数据库中测试登录、日志读写、Agent 导入及备份
.\.venv\Scripts\python.exe test_local.py

# 构建前端静态资源到 dist/
npm.cmd run build
```

后端入口为 [backend.py](backend.py)，前端入口为 [main.ts](main.ts)。饮食解析、营养计算和存储代码位于 [tools/](tools/)。Linux 部署示例位于 [deploy/](deploy/)，使用前需按实际环境调整路径和访问来源。
