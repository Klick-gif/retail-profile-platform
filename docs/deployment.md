# 本地与Docker部署方案

## 本地单服务

在 Windows x64 上，从项目根目录执行 `.\setup.ps1` 初始化，再执行 `.\start.ps1` 启动。初始化脚本准备 Python 3.12、Node.js 22 或更新版本和锁定依赖，并构建前端静态资源。解压到新位置时同样使用此流程。具体步骤见 README。

服务默认监听 `127.0.0.1:8000`，以单进程单 worker 运行。启动时读取原始 CSV、清洗并构建画像。访问 `/api/health` 确认服务就绪。

开发模式分别执行`python run.py --reload`和`frontend`目录中的`npm run dev`。前端开发服务器代理后端，不需要放开跨域。

## Docker

Dockerfile先在Node构建阶段产出Vue静态文件，再放入Python3.12运行镜像。Compose绑定本机8000端口并挂载项目data目录，实现导入、画像、分群、活动和日志持久化。

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f retail
docker compose down
```

`.env` 可为模型提供初始设置。网页保存的大模型配置在当前进程立即生效，并随挂载的 data 目录保留。健康检查每30秒访问`/api/health`，启动宽限30秒。镜像构建上下文排除本机环境、缓存、密钥和动态运行数据。Compose需要支持可选env_file语法的Docker Compose v2.24及以上。

当前机器未安装Docker，因此提供配置但未实际构建/启动容器；本次完成了本地服务运行与接口验证。

## 配置与数据

`DATA_DIR`控制数据与运行状态根目录，默认项目data。`REFERENCE_DATE`留空时自动推断。LLM相关变量见.env.example；修改配置后重启进程。来源启停和观察日可从系统页面即时更新。

默认入口面向单机工程实践，没有用户认证模块，不用于直接公开到互联网。需要团队或公网部署时，应依据实际使用场景接入认证与HTTPS，并替换多进程共享文件存储。当前交付不添加与项目要求无关的账号体系。

## 运行维护

所有增量导入在data/raw，状态在data/state，清洗和画像分别位于data/cleaned与data/profiles。备份前停止写入，整体复制data目录和.env；恢复时先停止服务，再将备份放回原位置。仅启动一个后端写进程。运行seed_demo、benchmark与generate_deliverables等维护脚本前先停止正在运行的后端。

监控入口包括`/api/health`、响应头`X-Process-Time-Ms`、Uvicorn运行日志和系统设置页操作日志。出现数据格式错误时查看数据质量报告。模型失败时可在大模型配置台测试连接并检查预算。网页保存的密钥位于服务端 `DATA_DIR/state/llm_settings.json`，备份 data 目录时请按密钥文件管理该备份。
