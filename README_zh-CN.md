# OpenAI Agents Starter (Python)

跑在 EdgeOne Makers 上的全栈 Python Agent 模板：基于 OpenAI Agents SDK（Python）的流式聊天，包含自定义工具与基于 `context.store` 的会话记忆。

**Framework：** OpenAI Agents SDK · **Category：** Quick Start <!-- TODO: confirm --> · **Language：** Python

[![Deploy to EdgeOne Makers](https://cdnstatic.tencentcs.com/edgeone/pages/deploy.svg)](https://console.cloud.tencent.com/edgeone/pages/new?template=openai-agents-starter-python)

<!-- ![preview](./assets/preview.png)  TODO: confirm -->

## 概述

把 OpenAI Agents SDK（Python）接到 EdgeOne Makers 上的最小但贴近生产形态的模板。完整跑通了流式响应、自定义工具注册、会话存储这条链路，方便你直接 fork，把示例工具（`get_weather`、`get_clothing_advice`、`translate_text`、`text_statistics`）替换成你自己的实现。

- **SSE 流式聊天** —— 逐 token 推 `text_delta`，命中工具时推 `tool_called`。
- **自定义 Agent 工具** —— 四个 `@function_tool` 示例，可直接替换。
- **会话粘性记忆** —— `context.store.openai_session(cid)` 直接喂给 `Runner.run_streamed()` 的 `session` 参数。
- **可信取消** —— 后端 `context.utils.abort_active_run()` 真正中断 LLM 调用。
- **后端拆两层** —— 有状态的长连接放 `agents/`，无状态的 `/history` 放 `cloud-functions/`。
- **出行决策** —— 输入位置 + 想逛的店铺，通过高德地图 Web 服务 API 检索附近商场，按距离推荐同时命中全部店铺的商场。

## 出行决策能力

在聊天框里直接说，例如：

> 我在红莲南路地铁站附近，想去一个既有倍轻松又有西厅村屋、离得近的商场，帮我推荐。

`recommend_malls` 工具会：

1. `/v3/place/text` 把「红莲南路地铁站」解析成 GCJ-02 坐标（失败时回退 `/v3/geocode/geo`）；
2. `/v3/place/around` 以 `types=060100`（商场）检索半径内商场，拿到名称、地址、POI 直线距离；
3. 对最近的至多 8 个商场，各自在 300 米内检索每个店铺关键词，判断是否同时命中；
4. 按「命中数量 → 距离」排序，返回商场地址、距离、命中的店铺（名称/楼层/地址）与缺失店铺。

> 距离是 POI 直线距离，不是步行/驾车路线距离；店铺命中基于关键词检索，可能漏检，请出发前二次确认。
> 仅使用合规的国内地图服务（高德地图），代码不内置任何 Key，需自行申请（见下）。

## 环境变量

| 变量 | 必填 | 说明 |
|------|------|------|
| `AI_GATEWAY_API_KEY` | 是 | 模型网关 API Key。可填 Makers Models 的 API Key，也可以是任意 OpenAI 兼容服务商的 Key。 |
| `AI_GATEWAY_BASE_URL` | 是 | 网关 Base URL。Makers Models 请使用 `https://ai-gateway.edgeone.link/v1`。 |
| `AI_GATEWAY_MODEL` | 否 | 模型 ID。默认 `@makers/deepseek-v4-flash`（内置免费模型）。 |
| `AMAP_API_KEY` | 出行决策功能是 | 高德开放平台 **Web 服务** 类型 Key，用于位置解析与 POI 检索。 |

### 如何获取 `AMAP_API_KEY`

1. 打开 [高德开放平台控制台](https://console.amap.com/dev/key/app)，注册/登录并完成开发者认证。
2. 进入 **应用管理 → 创建新应用**，填写应用名称。
3. 在该应用里点 **添加 Key**，服务平台务必选择 **Web 服务**（`Web端(JS API)` 类型不能用于本接口）。
4. 复制生成的 Key，填入 `.env` 的 `AMAP_API_KEY`，并在 Makers 控制台项目的「环境变量」中同名配置。
5. 在 [控制台 → 流量分析 → 配额管理](https://console.amap.com/dev/flow/manage) 查看每日配额与 QPS 限制；代码已做 8 商场 / 4 店铺上限与 ~4.5 QPS 节流。

模板遵循 OpenAI 兼容协议，可以指向 Makers Models，也可以指向任意 OpenAI 兼容的服务商。

### 如何获取 `AI_GATEWAY_API_KEY`

1. 打开 [Makers 控制台](https://console.cloud.tencent.com/edgeone/makers)。
2. 登录并开通 Makers。
3. 进入 **Makers → Models → API Key**，新建一个 Key。
4. 把它粘到 `AI_GATEWAY_API_KEY`。

内置的 `@makers/deepseek-v4-flash` 免费但有用量限制，适合验证；生产建议自行绑定付费厂商（BYOK）。

## 本地开发

前置依赖：Node.js ≥ 18、Python ≥ 3.10，以及 EdgeOne CLI（`npm i -g edgeone`）。

```bash
npm install
pip install -r requirements.txt
cp .env.example .env       # 然后填入 AI_GATEWAY_API_KEY / AI_GATEWAY_BASE_URL
edgeone makers dev
```

本地观测面板：`http://localhost:8080/agent-metrics`。

## 项目结构

```text
openAI-agent-starter-python/
├── agents/                          # 有状态的 EdgeOne Makers Agent Functions（Python）
│   ├── chat/index.py               # POST /chat —— SSE 流式聊天
│   ├── chat/stop.py                # POST /chat/stop —— 中断当前 agent
│   ├── _logger.py                  # 日志工具（私有）
│   ├── _amap.py                    # 高德 Web 服务客户端：位置解析/商场/店铺检索（私有）
│   └── _tools.py                   # Agent 工具定义，含 recommend_malls（私有）
├── cloud-functions/                 # 无状态的 EdgeOne Makers Python cloud functions
│   ├── history/index.py            # POST /history —— 拉取对话消息
│   └── _logger.py                  # 日志工具
├── src/                             # React + Vite + TypeScript 前端
│   ├── App.tsx                     # 主应用 + SSE 流生命周期管理
│   ├── api.ts                      # /chat、/chat/stop、/history 接口封装
│   └── components/                 # ChatWindow、ChatInput、CodeViewer、ToolIndicators 等
├── package.json                     # 前端依赖
├── requirements.txt                 # Python 依赖
├── edgeone.json                     # framework=openai-agents-sdk
├── vite.config.ts
├── tsconfig.json
└── .gitignore
```

> 以 `_` 开头的文件是私有模块，不会暴露为公开路由。

## 资源

- [EdgeOne Makers Agents 文档](https://cloud.tencent.com/document/product/1552/132759)
- [EdgeOne Makers 快速开始](https://cloud.tencent.com/document/product/1552/132786)
- [Makers Models](https://cloud.tencent.com/document/product/1552/132748)

## License

MIT.
