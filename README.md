# 新零售用户画像与精准营销分析平台

基于 FastAPI、Vue 3、Element Plus 和 ECharts 的本地分析平台。将会员、线上商城、线下门店、社交媒体和客服记录关联为统一用户画像，按消费行为筛选人群，再用 A/B 分组和转化漏斗评估营销活动。

[快速开始](#快速开始) · [功能](#功能) · [数据规范](docs/data-spec.md) · [API 指南](docs/api.md) · [部署说明](docs/deployment.md)

![数据看板展示统一用户数、净消费、订单和用户分布](docs/images/dashboard.jpg)

<details>
<summary>查看营销效果分析界面</summary>

![营销活动效果分析](docs/images/analysis.jpg)

</details>

截图来自原项目运行环境。公开版使用合成数据，指标数值会有所不同。默认无需配置大模型密钥。

## 快速开始

### Windows

在 PowerShell 中运行以下命令。首次安装需要联网，安装脚本会检查 Python 3.12 x64 和 Node.js 22，并安装锁定版本的依赖。

```powershell
git clone https://github.com/Klick-gif/retail-profile-platform.git
cd retail-profile-platform
.\setup.ps1
.\.venv\Scripts\python.exe scripts\generate_demo.py
.\start.ps1
```

打开 [数据看板](http://127.0.0.1:8000)，或访问 [交互式 API 文档](http://127.0.0.1:8000/docs)。首次运行后，[健康检查](http://127.0.0.1:8000/api/health) 应返回 `status` 为 `ok`、`users` 为 **120**。以后只需运行 `.\start.ps1`。

### Docker Compose

克隆仓库后，在项目根目录使用 Python 3 生成示例文件，再启动容器。生成脚本仅使用标准库。如果已生成示例文件，可跳过第一条命令。

```bash
python3 scripts/generate_demo.py
docker compose up --build
```

### 第一次分析

1. 在「数据管理」查看五个来源的质量报告，进入「用户画像」对比两位用户的消费频次和品类偏好。
2. 在「用户分群」按累计净消费筛选用户，预览命中人数并保存人群。
3. 在「营销策略」选择人群并创建活动，查看 A/B 分组。在「效果分析」中使用模拟模式查看转化漏斗。

平台只生成本地待发送队列，不会实际发送短信或推送。模拟事件与实测事件分别保存，请勿将模拟结果作为实际投放成效。

## 功能

| 页面 | 可执行操作 |
| --- | --- |
| 数据看板 | 用户、订单、净消费、生命周期、价值、品类与月度趋势，导出报告 |
| 数据管理 | CSV/Excel追加导入、JSON API接入、SQLite只读同步、来源启停、质量报告、画像重建 |
| 用户画像 | 搜索筛选、分页、用户详情、渠道身份、最近订单、2–4人对比、标签口径与分布 |
| 用户分群 | AND/OR规则预览保存、K-Means/DBSCAN/层次聚类、轮廓系数与CH、分群对比和快照刷新 |
| 营销策略 | 五类模板、自动匹配、模板版本历史、预算控制、固定A/B分组、本地出站队列导出 |
| 效果分析 | 实测事件录入、幂等校验、漏斗、转化/ROI/复购/NPS、置信区间与双侧检验、前后测提升与GMV贡献、独立模拟模式 |
| 智能分析 | 统计问答、分群分析、文案与综合报告、SSE流式输出、中文TF-IDF本地向量检索、会话记录 |
| 系统设置 | 大模型配置台、观察日配置、操作日志 |


## 接入自己的数据

原始业务文件、运行状态和密钥均未随仓库发布。生成脚本采用虚构身份及测试号码，遇到同名业务文件会停止，避免覆盖已有数据。请勿使用测试号码联系任何人。

建议在全新副本中按[数据规范](docs/data-spec.md)将以下文件放入 `data/`，跳过示例生成步骤，直接启动服务。

| 文件 | 业务来源 |
| --- | --- |
| `member_system.csv` | 会员资料与积分 |
| `online_mall.csv` | 商城订单 |
| `offline_store.csv` | 门店交易 |
| `social_media.csv` | 浏览与互动 |
| `service_records.csv` | 客服与满意度 |

系统通过共享手机号、会员号和平台账号关联身份。净消费和购买频次仅统计明确未退货的订单。默认观察日取最新业务日期，可通过 `REFERENCE_DATE` 指定。用券比例用于估计促销敏感度，不能据此推断促销带来的增量。

服务默认仅供本机使用。请勿直接暴露到公网。启用远程模型前，请确认聚合统计与提问内容可以发送给所选服务商。

## 大模型配置

在「系统设置 → 大模型配置台」填入 OpenAI 兼容服务的 API 地址、模型 ID 和 API Key。可调整单次输出上限、每日 Token 预算和超时。点击「测试连接」会发送一条简短的测试消息并计入预算。启用远程模型并点击「保存配置」后，下一次智能分析会使用新设置。

同一 API 地址下，密钥留空会保留当前值。填写新密钥可替换，勾选「清除当前密钥」后保存可清除。更换地址时请填写新地址对应的密钥或清除旧密钥。

`.env` 中的 `LLM_*` 环境变量提供初始设置。通过网页保存的设置优先读取，保存在服务端的 `DATA_DIR/state/llm_settings.json`。接口只返回密钥的配置状态。关闭远程模型或清除密钥后，平台使用本地分析。

智能分析通过 `/chat/completions` 接收 SSE 流。上下文注入聚合统计和规则，用户文本中的 11 位手机号会脱敏。每日 Token 预算按 UTC 统计，发起请求前预留，调用中断也计入预算。


## 开发与测试

完成安装后，在两个终端分别运行 `python run.py --reload` 和 `cd frontend && npm run dev`。请先激活 Python 虚拟环境。Vite 会将 API 请求代理到本机 8000 端口。

```bash
python -m pytest -q
cd frontend
npm test
npm run build
```

后端使用本地 JSON 文件保存状态，请以单进程运行。执行数据维护脚本前请先停止服务。

## 技术文档

- [工程架构](docs/architecture.md)
- [营销策略与评估方法](docs/marketing-evaluation.md)
- [OpenAPI 接口定义](docs/openapi.json)
- [原项目测试报告](docs/test-report.md)（基于原始数据，规模与公开演示版不同）
