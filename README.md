<div align="center">

# 新零售用户画像与精准营销分析平台

**Retail Analytics · 从五渠道数据到会员画像、分群与 A/B 营销评估**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-D4A017.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3-42B883?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![ECharts](https://img.shields.io/badge/ECharts-5-AA344D)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

[**下载完整项目 ZIP**](https://github.com/Klick-gif/retail-profile-platform/archive/refs/heads/main.zip) · [快速开始](#快速开始) · [跟做一次营销分析](#跟做一次营销分析) · [项目结构](#项目结构) · [接入数据](#接入自己的数据) · [二次开发](#二次开发) · [常见问题](#常见问题)

</div>

## 项目简介

同一个顾客在门店刷会员卡、在商城下单，又在社交平台收藏商品。如何避免把他统计成三个人？哪些顾客值得优先维护？给他们发放会员权益后，怎样比较两组的购买表现？

这个项目把上述问题串成一套可以在本机操作的分析流程。你可以从一条订单追溯到用户画像，再从一条分群规则追踪到营销活动及其转化漏斗。适合学习零售数据分析、练习全栈开发，或作为自有数据的本地分析原型。

- **统一身份**　用共享身份字段合并多渠道记录，保留渠道来源及清洗报告。
- **理解用户**　查看净消费、购买频次、最近购买时间和偏好，支持多人对比。
- **筛选人群**　用可解释的规则选人，或比较三种聚类算法的分群结果。
- **验证策略**　为目标用户固定 A/B 分组，分别查看模拟事件和实测事件。
- **本地运行**　演示自带合成数据生成器，无需数据库服务、模型密钥或短信账号。

![平台首页，展示会员规模、净消费、订单与用户分布](docs/images/dashboard.jpg)

> 两张截图均来自原项目。公开演示版使用 **120 位虚构用户**，页面布局相同，指标数值会有差异。

## 快速开始

| 你的环境 | 推荐方式 | 首次需要准备 |
| --- | --- | --- |
| Windows 64 位，只想体验 | [双击启动](#windows-双击启动) | 网络连接、可写的解压目录 |
| macOS、Linux 或已有 Docker | [容器运行](#docker-运行) | 启动 Docker，确认 Compose v2 可用 |
| 想修改源码、调试接口 | [开发模式](#二次开发) | Python 3.12、Node.js 22 和 npm |

### Windows 双击启动

1. [点击下载 ZIP](https://github.com/Klick-gif/retail-profile-platform/archive/refs/heads/main.zip)，右键选择「全部解压」。建议放在 `D:\Projects` 等较短的路径下。
2. 打开解压后的文件夹，在与 `README.md` 同一级的位置双击 **`demo.cmd`**。请勿在压缩包内直接运行。
3. 首次启动会检查 Python 与 Node.js，缺少时尝试下载运行时，随后安装依赖、构建网页并创建演示活动。请保持终端打开。
4. 等到终端显示 `Application startup complete`，用浏览器打开 **[http://127.0.0.1:8000](http://127.0.0.1:8000)**。

也可以用 Git 下载，在 PowerShell 逐行执行以下命令。

```powershell
git clone https://github.com/Klick-gif/retail-profile-platform.git
cd retail-profile-platform
.\demo.cmd
```

按 **Ctrl+C** 停止服务。下次双击同一个文件即可继续，演示状态保存在 `data/demo/`。如果已经下载过旧版且看不到 `demo.cmd`，请下载最新版本解压到新目录。

### Docker 运行

在解压后的项目根目录打开终端，确认能看到 `compose.yaml`。下面的命令在容器内生成演示数据，宿主机无需安装 Python 或 Node.js。

```bash
docker compose build retail
docker compose run --rm --service-ports retail python demo.py --host 0.0.0.0
```

打开 [本地首页](http://127.0.0.1:8000)。Compose 只将端口映射到本机。按 Ctrl+C 停止，重新运行第二条命令即可。`data/` 通过目录挂载保留，`--rm` 只移除本次运行的容器。

### 怎么判断启动成功

| 点击检查 | 初次启动应看到 |
| --- | --- |
| [健康检查](http://127.0.0.1:8000/api/health) | JSON 中 `status` 为 `ok`，`users` 为 `120` |
| [数据看板](http://127.0.0.1:8000/#/) | 统一用户总数为 120，图表显示消费与订单数据 |
| [效果分析](http://127.0.0.1:8000/#/analysis) | 可以选择「演示 高价值会员权益 A/B」 |
| [Swagger 接口文档](http://127.0.0.1:8000/docs) | 可以展开接口并使用 Try it out |

## 跟做一次营销分析

假设你负责会员运营，想为高价值会员设计一次积分活动。先用预置活动看结果，再沿着业务流程自己建一次。

```mermaid
flowchart LR
    A[五渠道记录] --> B[清洗与去重]
    B --> C[统一用户身份]
    C --> D[画像与标签]
    D --> E[规则或聚类分群]
    E --> F[策略匹配与 A/B 分组]
    F --> G[本地待发送队列]
    F --> H[模拟事件]
    I[录入实测事件] --> J[效果分析]
    H --> J
```

| 步骤 | 在页面上做什么 | 要回答的问题 |
| --- | --- | --- |
| 01 · [数据管理](http://127.0.0.1:8000/#/data) | 查看五个来源和质量报告，核对重复、隔离及保留记录 | 哪些数据进入了分析？ |
| 02 · [用户画像](http://127.0.0.1:8000/#/profiles) | 打开用户详情，查看渠道身份、最近订单，再选择两人对比 | 消费总额接近的两人，购买频次是否相同？ |
| 03 · [用户分群](http://127.0.0.1:8000/#/segments) | 查看「高价值用户」规则组，再与初始 K-Means 结果对照 | 规则筛选与行为相似度分群有何区别？ |
| 04 · [营销策略](http://127.0.0.1:8000/#/marketing) | 查看「高价值会员维护」模板及演示活动的目标人数与分组 | 本次活动实际选中了谁？ |
| 05 · [效果分析](http://127.0.0.1:8000/#/analysis) | 选择「演示 高价值会员权益 A/B」，切换到 **模拟演示**，比较两组漏斗 | 差异出现在触达、点击还是购买环节？ |
| 06 · [智能分析](http://127.0.0.1:8000/#/intelligence) | 尝试提问「高价值用户有多少人？」，回到分群页核对 | 分析结果是否与当前统计口径一致？ |

![效果分析页面，展示活动选择、事件模式和转化指标](docs/images/analysis.jpg)

**自己练一次。** 在营销策略中使用高价值会员模板新建一个不同名称的活动，设置预算和人数上限。进入效果分析，选择新活动，点击「生成模拟事件」。再切换到「实测数据」，观察两种模式的差别。

> 平台只生成本地待发送队列，不会实际发送短信或推送。模拟结果用于学习操作和验证计算逻辑，不能证明某种权益带来了真实销售增长。

## 项目结构

下图包含仓库中的全部源码目录和常用运行目录。标有「生成」的内容在安装、首次启动或导入数据后出现。

```text
retail-profile-platform/
├── demo.cmd                  # Windows 双击入口，按需安装并启动演示
├── demo.py                   # 独立演示环境、初始化标记和服务入口
├── setup.ps1                 # Windows 运行时检查、安装依赖、构建网页
├── start.ps1                 # 使用常规业务数据启动
├── run.py                    # Uvicorn 命令行入口，支持热重载
├── main.py                   # FastAPI 应用工厂、生命周期与静态资源
├── config.py                 # 路径、观察日与模型配置
├── .env.example              # 本地配置示例
├── engines/                  # 可独立阅读和测试的计算逻辑
│   ├── data_cleaner.py       # 清洗、身份关联和数据标准化
│   ├── tag_engine.py         # 用户特征与标签计算
│   ├── cluster_engine.py     # 聚类与质量评估
│   └── llm_client.py         # 远程模型请求与流式响应
├── routers/                  # HTTP 入口，按业务拆分 API
│   ├── schemas.py            # 请求参数定义与校验
│   └── *_router.py           # 数据、画像、分群、营销、分析、模型、系统
├── services/                 # 业务流程、状态与文件读写
│   ├── storage.py            # 本地文件存储
│   ├── data_service.py       # 数据接入、清洗和快照
│   ├── profile_service.py    # 用户查询、比较与标签统计
│   ├── segment_service.py    # 规则人群与聚类结果
│   ├── marketing_service.py  # 模板、活动、分组与出站队列
│   ├── analysis_service.py   # 漏斗、转化与实验评估
│   ├── llm_service.py        # 问答、上下文与模型预算
│   └── report_service.py     # 报告生成与导出
├── frontend/                 # Vue 3 + TypeScript + Vite
│   ├── src/
│   │   ├── main.ts           # 前端应用入口
│   │   ├── App.vue           # 布局和导航
│   │   ├── api/              # HTTP 请求封装
│   │   ├── router/           # 页面路由和菜单元数据
│   │   ├── views/            # 八个业务页面
│   │   ├── components/       # 图表、规则编辑、模型设置和前后测
│   │   ├── composables.ts    # 可复用的界面逻辑
│   │   └── style.css         # 全局样式
│   ├── tests/                # Vitest 规则和流式响应测试
│   ├── node_modules/         # 前端依赖（生成）
│   ├── dist/                 # FastAPI 托管的静态网页（生成）
│   ├── package*.json         # npm 命令、依赖和锁定版本
│   └── vite.config.ts        # 构建配置和开发代理
├── data/                     # 常规模式的源文件及运行数据
│   ├── upload_sample.csv     # 手动导入练习，含重复行和异常年龄
│   ├── demo/                 # 独立的演示源文件与下列各类状态（生成）
│   ├── raw/                  # 新导入的原始文件（生成）
│   ├── cleaned/              # 清洗结果（生成）
│   ├── profiles/             # 统一画像（生成）
│   ├── segments/             # 分群快照（生成）
│   ├── reports/              # 质量报告、索引与出站文件（生成）
│   └── state/                # 活动、事件、设置和日志（生成）
├── scripts/                  # 命令行维护工具
│   ├── generate_demo.py      # 生成五份虚构 CSV
│   ├── seed_demo.py          # 创建示例分群、活动与模拟事件
│   ├── benchmark.py          # 性能基准
│   └── generate_deliverables.py  # 导出报告和接口说明
├── tests/                    # pytest 引擎、接口、演示、导出与模型测试
├── docs/                     # 架构、数据规范、API、部署与评估文档
│   ├── images/               # README 截图
│   └── reports/              # 本地分析报告（生成）
├── artifacts/                # 本地验证和导出产物（生成）
├── .cache/                   # 安装缓存和临时文件（生成）
├── .venv/                    # Python 虚拟环境（生成）
├── .conda/                   # 可选的本地 Conda 环境
├── requirements.txt          # Python 依赖范围
├── requirements-lock.txt     # 可复现安装的锁定版本
├── pytest.ini                # 后端测试配置
├── Dockerfile                # 多阶段构建前端与后端
├── compose.yaml              # 容器端口、配置与数据挂载
├── .dockerignore             # 排除本地构建上下文
├── .gitignore                # 排除密钥、业务数据及生成文件
├── LICENSE                   # Apache License 2.0 许可证全文
└── README.md                 # 当前使用指南
```

## 八个功能模块

| 页面 | 可执行操作 |
| --- | --- |
| 数据看板 | 用户、订单、净消费、生命周期、价值、品类与月度趋势，导出报告 |
| 数据管理 | CSV / Excel 追加导入、JSON API 接入、SQLite 只读同步、来源启停、质量报告、画像重建 |
| 用户画像 | 搜索筛选、分页、用户详情、渠道身份、最近订单、2–4 人对比、标签口径与分布 |
| 用户分群 | AND / OR 规则预览与保存、K-Means、DBSCAN、层次聚类、轮廓系数与 CH 指数、分群对比和快照刷新 |
| 营销策略 | 五类模板、自动匹配、模板版本历史、预算控制、固定 A/B 分组、本地出站队列导出 |
| 效果分析 | 实测事件录入、幂等校验、漏斗、转化率、ROI、复购率、NPS、置信区间与双侧检验、前后测提升与 GMV 贡献、独立模拟模式 |
| 智能分析 | 统计问答、分群分析、文案与综合报告、SSE 流式输出、中文 TF-IDF 本地向量检索、会话记录 |
| 系统设置 | 大模型配置台、观察日配置、操作日志 |

## 接入自己的数据

原始业务文件、运行状态和密钥均未随仓库发布。生成脚本采用虚构身份及测试号码，遇到同名业务文件会停止，避免覆盖已有数据。请勿使用测试号码联系任何人。

建议在全新副本中按[数据规范](docs/data-spec.md)将以下文件放入 `data/`，跳过示例生成步骤，使用常规模式启动。Windows 安装依赖后运行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`，其他系统在虚拟环境内运行 `python run.py`，容器用户运行 `docker compose up --build`。

| 文件 | 业务来源 |
| --- | --- |
| `member_system.csv` | 会员资料与积分 |
| `online_mall.csv` | 商城订单 |
| `offline_store.csv` | 门店交易 |
| `social_media.csv` | 浏览与互动 |
| `service_records.csv` | 客服与满意度 |

系统通过共享手机号、会员号和平台账号关联身份。净消费和购买频次仅统计明确未退货的订单。默认观察日取最新业务日期，可通过 `REFERENCE_DATE` 指定。用券比例用于估计促销敏感度，不能据此推断促销带来的增量。

服务默认仅供本机使用。请勿直接暴露到公网。启用远程模型前，请确认聚合统计与提问内容可以发送给所选服务商。

## 大模型配置（可选）

常规模式下，可将 `.env.example` 复制为 `.env`。其中 `APP_HOST` 和 `APP_PORT` 控制监听地址，`DATA_DIR` 指定运行状态目录，五份原始 CSV 仍从仓库的 `data/` 读取。演示入口使用独立目录并默认关闭远程调用。

在「系统设置 → 大模型配置台」填入 OpenAI 兼容服务的 API 地址、模型 ID 和 API Key。可调整单次输出上限、每日 Token 预算和超时。点击「测试连接」会发送一条简短的测试消息并计入预算。启用远程模型并点击「保存配置」后，下一次智能分析会使用新设置。

同一 API 地址下，密钥留空会保留当前值。填写新密钥可替换，勾选「清除当前密钥」后保存可清除。更换地址时请填写新地址对应的密钥或清除旧密钥。

`.env` 中的 `LLM_*` 环境变量提供初始设置。通过网页保存的设置优先读取，保存在服务端的 `DATA_DIR/state/llm_settings.json`。接口只返回密钥的配置状态。关闭远程模型或清除密钥后，平台使用本地分析。

智能分析通过 `/chat/completions` 接收 SSE 流。上下文注入聚合统计和规则，用户文本中的 11 位手机号会脱敏。每日 Token 预算按 UTC 统计，发起请求前预留，调用中断也计入预算。

## 二次开发

### 搭建环境

在项目根目录执行。Windows 用户如果已经通过 `demo.cmd` 启动过，可直接使用 `.venv`。开发前请确保终端能找到 `node` 和 `npm`。

**Windows PowerShell**

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
.\.venv\Scripts\python.exe demo.py
```

**macOS / Linux**（已安装 Python 3.12、Node.js 22 和 npm）

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python demo.py
```

保持后端运行，在第二个终端的仓库根目录执行 `npm --prefix frontend run dev`。Windows PowerShell 如果拦截 npm 脚本，请改用 `npm.cmd`。打开 Vite 打印的地址，通常为 http://127.0.0.1:5173 。开发服务器会将 `/api` 转发到 8000 端口。

修改 Vue 页面时，Vite 会自动更新。修改 `demo.py` 或 Python 服务后请重启演示进程。使用常规业务数据开发时，可用 `python run.py --reload` 开启后端热重载。要让 8000 端口的网页显示前端改动，请重新执行 `npm --prefix frontend run build`。

### 读懂一条请求

以「预览高价值用户」为例。启动演示后，打开 [Swagger](http://127.0.0.1:8000/docs)，展开 **POST /api/segments/rules/preview**，点击 **Try it out**，粘贴下面的 JSON，再点击 **Execute**。

```json
{
  "name": "VIP",
  "logic": "and",
  "conditions": [
    { "field": "value_group", "op": "eq", "value": "高价值用户" }
  ]
}
```

正常响应为 HTTP 200。把「高价值用户」改成「中价值用户」再执行一次，对比命中结果。预览不会保存人群，保存时使用 `POST /api/segments/rules`。

| 想修改的部分 | 从这里读代码 |
| --- | --- |
| 页面和筛选条件 | [Segments.vue](frontend/src/views/Segments.vue) → [RuleBuilder.vue](frontend/src/components/RuleBuilder.vue) |
| 请求发送与参数约束 | [API 封装](frontend/src/api/index.ts) → [请求模型](routers/schemas.py) |
| 预览或保存 | [分群路由](routers/segment_router.py) → [分群服务](services/segment_service.py) |
| 用户价值标签如何计算 | [标签引擎](engines/tag_engine.py) → [引擎测试](tests/test_engines.py) |
| 新增业务页面 | 在 `views/` 创建组件，参考[路由表](frontend/src/router/index.ts)注册路径，检查 [App.vue](frontend/src/App.vue) 的导航入口 |
| 新增后端功能 | 在 `services/` 编写业务逻辑，在 `routers/` 暴露接口，再到 [main.py](main.py) 注册并补充[接口测试](tests/test_api.py) |

### 测试与构建

在仓库根目录执行。以下命令假设已激活虚拟环境，Windows 也可以用 `.\.venv\Scripts\python.exe` 代替 `python`。

```bash
python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
```

[演示回归测试](tests/test_demo.py)会在临时目录连续启动两次，检查用户数量、活动去重、分组、模拟事件隔离和原有 CSV 保护。执行 `scripts/benchmark.py` 或 `scripts/generate_deliverables.py` 前请先停止服务，避免多个进程同时写入本地状态。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 双击后停在下载或安装 | 首次安装需要访问 NuGet、PyPI、Node.js 和 npm。检查网络，必要时先安装 Python 3.12 x64 和 Node.js 22，再从 PowerShell 执行上面的安装命令查看错误。 |
| 显示 10048、端口占用或打开的是另一个项目 | 在 PowerShell 设置 `$env:DEMO_PORT = "8001"`，再运行 `.\demo.cmd`，访问 http://127.0.0.1:8001 。开发模式还需同步调整 `frontend/vite.config.ts` 的代理目标。 |
| API 能打开，网页为空或显示旧版本 | 在根目录执行 `npm --prefix frontend run build`，重启服务并刷新页面。 |
| 只有实测空白，没有转化数据 | 选择演示活动并切到「模拟演示」。自建活动可点击「生成模拟事件」。 |
| 替换了业务 CSV，仍然看到 120 人 | 演示模式只读取 `data/demo/`。请停止演示，改用 `start.ps1` 或 `python run.py`，必要时在数据管理中重建画像。 |
| 想恢复初始演示 | 先停服，将 `data/demo/` 移至仓库外备份，再运行 `demo.cmd`。请保留其他业务目录。 |
| Docker 提示无法连接引擎 | 启动 Docker Desktop 或 Docker 服务，确认 `docker info` 成功后再构建。 |

## 文档与参与开发

[工程架构](docs/architecture.md) · [数据采集规范](docs/data-spec.md) · [营销评估方法](docs/marketing-evaluation.md) · [API 使用说明](docs/api.md) · [OpenAPI](docs/openapi.json) · [部署指南](docs/deployment.md) · [原项目测试报告](docs/test-report.md)

原项目报告使用的是原始数据集。复现公开演示时，请以本文的启动检查为准。

欢迎通过 [Issues](https://github.com/Klick-gif/retail-profile-platform/issues) 提交问题。请附上操作系统、启动方式、复现步骤和脱敏后的错误信息。提交 Pull Request 时，请说明功能变化和测试结果，界面改动可附截图。请勿上传真实会员信息、密钥或运行状态文件。

## 开源许可证

本项目采用 [Apache License 2.0](LICENSE) 开源。第三方依赖遵循各自的许可证。
