# API接口使用说明

服务根地址为http://127.0.0.1:8000。交互式参数、字段类型和响应Schema见`/docs`，完整机器可读定义见`docs/openapi.json`。响应采用JSON，输入错误返回400或422，资源不存在返回404，文件过大返回413，外部数据源失败返回502。智能分析输出为SSE。

## 接口目录

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | /api/health | 服务状态与画像快照 |
| GET | /api/dashboard | 概览指标与分布趋势 |
| GET | /api/data/sources | 来源配置与必要字段 |
| PUT | /api/data/sources/{source} | 来源启停与说明 |
| GET | /api/data/quality | 清洗报告 |
| GET | /api/data/imports | 导入记录 |
| POST | /api/data/import | CSV/Excel multipart上传 |
| POST | /api/data/sync/api | HTTP JSON接入 |
| POST | /api/data/sync/sqlite | SQLite文件和表名只读同步 |
| POST | /api/data/rebuild | 重算画像 |
| GET | /api/profiles | 搜索、筛选、分页与排序 |
| GET | /api/profiles/compare | 2至4个用户对比 |
| GET | /api/profiles/{uid} | 用户画像与最近订单 |
| GET | /api/tags | 标签定义、覆盖、方差与特征选择 |
| GET | /api/tags/{field}/distribution | 标签分布 |
| GET | /api/segments | 人群列表 |
| POST | /api/segments/rules/preview | 规则匹配预览 |
| POST | /api/segments/rules | 保存规则分群 |
| POST | /api/segments/cluster | 三种算法聚类并保存 |
| GET | /api/segments/compare | 分群对比 |
| GET | /api/segments/{sid} | 群体详情与成员 |
| POST | /api/segments/{sid}/refresh | 刷新规则成员 |
| GET POST | /api/marketing/templates | 查询或创建策略模板 |
| PUT | /api/marketing/templates/{tid} | 保存模板新版本 |
| GET | /api/marketing/matches | 模板匹配人数 |
| GET POST | /api/marketing/campaigns | 查询或创建活动 |
| GET | /api/marketing/campaigns/{cid} | 固定分组与活动快照 |
| GET | /api/marketing/campaigns/{cid}/outbox | JSON或CSV本地投放队列 |
| POST | /api/marketing/campaigns/{cid}/events | 实测事件批量回传 |
| POST | /api/marketing/campaigns/{cid}/simulate | 独立生成模拟事件 |
| GET | /api/analysis/{cid} | 实测或模拟效果与前后测 |
| POST | /api/analysis/{cid}/measurements | 等窗口前后测记录 |
| GET | /api/reports/preview | Markdown报告预览 |
| GET | /api/reports/export | PDF、Word或Markdown导出 |
| GET | /api/llm/status | 模型模式、配置和预算 |
| GET | /api/llm/history | 最近30次会话 |
| POST | /api/llm/chat | SSE智能分析 |
| GET PUT | /api/system/settings | 查询或调整观察日 |
| PUT | /api/system/llm | 保存模型连接与调用参数并立即生效 |
| POST | /api/system/llm/test | 用表单配置测试流式连接 |
| GET | /api/system/logs | 最近100条业务操作 |

## 请求示例

规则分群请求：

```json
{"name":"高消费活跃人群","logic":"and","conditions":[{"field":"monetary","op":"gte","value":1000},{"field":"lifecycle","op":"eq","value":"活跃客"}]}
```

聚类请求：

```json
{"name":"用户价值探索","algorithm":"kmeans","n_clusters":4,"eps":1.1,"min_samples":8}
```

活动请求，使用模板id与可选segment_id：

```json
{"name":"会员权益实验","template_id":"vip","channel":"APP推送","budget":300,"cost_per_contact":0.1,"max_users":500,"treatment_ratio":0.5,"seed":42}
```

事件回传请求，one_id必须来自该活动固定分组：

```json
{"events":[{"event_id":"channel-unique-event-id","one_id":"替换为活动中的真实OneID","type":"reached","timestamp":"2026-11-11T08:00:00Z","cost":0.1,"amount":0}]}
```

同窗口前后测请求需包含该活动全部用户。下面只展示一个row的字段结构，不能直接作为完整活动请求：

```json
{"one_id":"替换为活动中的真实OneID","active_before":true,"active_after":true,"orders_before":1,"orders_after":2,"amount_before":100,"amount_after":240,"retained_before":null,"retained_after":null,"nps_before":8,"nps_after":9}
```

SSE请求：

```json
{"question":"总结当前用户画像与生命周期分布","segment_id":null,"purpose":"chat","history":[]}
```

流事件依次包含meta、多个delta、done。失败时返回error事件，已输出部分内容会保存为failed。前端保留未完整接收的数据帧，在下一块到达时继续解析，支持中文UTF-8分片与停止生成。

模型保存与测试接收 `enabled`、`base_url`、`model`、`max_output_tokens`、`daily_token_budget` 和 `timeout_seconds`。同一地址下省略 `api_key` 会保留当前值，设置 `clear_api_key: true` 可在保存时清空。测试使用表单里的配置，保留已保存的设置并计入每日预算。配置响应和状态接口以 `configured` 标识密钥是否存在。

报告查询参数：format为pdf/docx/md，campaign_id可选，mode为real/simulated，conversation_id可附完整智能分析。没有campaign_id时导出总体数据报告。
