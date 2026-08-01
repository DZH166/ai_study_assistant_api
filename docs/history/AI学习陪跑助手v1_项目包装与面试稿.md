# 历史快照：AI 学习陪跑助手 v1 项目包装与面试稿

> 本文是 RAG 引擎加入前的历史材料，仅用于记录项目演进。当前项目名称、能力与边界以根目录 README 和 `docs/溯知_项目讲解与面试提纲.md` 为准。

## 0. 面试定位

项目名称：AI 学习陪跑助手 v1

项目定位：一个具备工程化能力的 AI 学习助手后端。

项目一句话：

```text
基于 FastAPI 构建的 AI 学习陪跑助手后端，支持多场景 Prompt、结构化输出、多轮对话、摘要记忆、SSE 流式响应、Tool Calling 和工具权限边界。
```

面试时不要说：

```text
我跟着教程做了一个聊天接口。
```

应该说：

```text
我实现了一个 AI 学习助手后端，把大模型调用封装成可复用、可演示、可扩展的工程化服务，并围绕上下文管理、结构化输出、流式响应和工具调用安全做了完整链路设计。
```

当前真实技术边界：

1. 当前 v1 已实现 FastAPI、Pydantic、httpx、SSE、JSON 持久化、Tool Calling。
2. 当前 v1 没有把核心模型调用全面改成 async/await，也没有真正接入 LangChain。
3. 面试时可以说“后续可演进到 async httpx、LangChain/LangGraph 编排”，不要把它们说成当前已完成。

## 模块一：高质量 README 核心内容

### 1.1 项目定位

`AI Study Assistant API` 是一个面向学习场景的 AI 应用后端。项目不是简单地把用户问题转发给大模型，而是将大模型能力封装到稳定的后端工程中，提供聊天、结构化提取、多轮对话、摘要记忆、流式输出、工具调用和权限边界管理。

核心目标：

```text
把大模型能力从“脚本调用”升级成“可被前端调用、可维护、可扩展、可面试展示”的 AI 应用后端。
```

### 1.2 核心功能亮点

| 功能 | 工程价值 |
|---|---|
| `/chat` 核心聊天接口 | 将模型能力封装为稳定 HTTP 服务 |
| 三种 Prompt 场景 | 支持学习助手、面试助手、总结助手，避免所有业务共用一套 Prompt |
| 结构化数据提取 | 将学习笔记转换为核心概念、薄弱点、复习建议、抽问题和面试题 |
| 模型输出修复 | 对不稳定 JSON 输出做解析、校验和有限 repair |
| 多轮对话 | 用 `conversation_id` 保存和读取历史上下文 |
| 摘要记忆 | 将较早历史压缩成 `summary_memory`，降低上下文成本 |
| JSON 本地持久化 | 服务重启后仍能恢复会话 |
| SSE 流式输出 | 长回答不再一次性等待，前端可边接收边展示 |
| 前端 Demo | 原生 HTML/JS 调用后端，形成可演示闭环 |
| Tool Calling | 模型可请求后端工具生成学习计划、复习任务或查询笔记 |
| 权限边界 | 只读工具直接执行，写入工具必须确认，降低工具调用风险 |

### 1.3 技术栈说明

已实现技术栈：

| 技术 | 项目中的用途 |
|---|---|
| Python | 后端主语言 |
| FastAPI | HTTP API、自动文档、路由管理 |
| Pydantic | 请求体、响应体、工具参数和模型输出校验 |
| httpx | OpenAI-compatible 模型 HTTP 调用 |
| python-dotenv | `.env` 配置管理 |
| SSE / StreamingResponse | 流式响应 |
| JSON 文件 | 本地会话持久化 |
| HTML/CSS/JavaScript | 前端 Demo 和接口联调 |

后续可升级技术：

| 技术 | 可升级方向 |
|---|---|
| asyncio / async httpx | 将真实模型请求、工具调用或外部 API 调用改成异步，提高并发处理能力 |
| LangChain | 用于后续 RAG、工具编排和模型适配封装 |
| LangGraph | 用于后续复杂 Agent 状态机和多步流程编排 |
| 数据库 / Redis | 替换 JSON 文件持久化，支持多用户和更稳定状态管理 |

### 1.4 后端分层架构说明

```text
frontend / API client
-> routers
-> schemas
-> services
-> prompts / memory / tools / llm_client / data
-> unified response
```

| 层 | 职责 | 项目文件 |
|---|---|---|
| `router` | HTTP 入口层，只负责接请求、调 service、返回响应 | `app/routers/chat.py`、`app/routers/extract.py`、`app/routers/tools.py` |
| `schema` | 数据结构和校验层，定义请求体、响应体、工具确认体 | `app/schemas/chat.py`、`app/schemas/extract.py`、`app/schemas/tool_confirmation.py` |
| `service` | 业务编排层，组织 messages、调用模型、处理记忆、工具和响应 | `app/services/chat_service.py`、`app/services/extract_service.py` |
| `llm_client` | 模型适配层，负责 mock/真实模型切换、HTTP 请求、错误映射 | `app/llm_client/*` |
| `tools` | 工具能力层，定义 Tool Schema、工具函数、参数校验和权限元信息 | `app/tools/study_tools.py` |
| `data` | 数据访问层，负责会话持久化和待确认工具操作保存 | `app/data/*` |
| `utils` | 通用工具层，负责统一响应和模型输出解析 | `app/utils/*` |

分层的工程意义：

1. router 不写业务细节，接口层保持轻。
2. service 负责流程编排，但不直接堆模型适配和工具实现。
3. llm_client 隔离供应商差异，后续换模型不需要大改业务。
4. tools 隔离工具能力，后续扩展 RAG 检索、文件分析、数据库查询更清晰。
5. data 隔离存储方式，后续从 JSON 换数据库或 Redis 更容易。

### 1.5 核心接口列表

| Method | Path | 说明 |
|---|---|---|
| `GET` | `/` | 项目入口，返回 docs 地址和安全配置摘要 |
| `GET` | `/health` | 健康检查 |
| `POST` | `/chat` | 普通聊天，支持 Prompt 场景、多轮对话、摘要记忆和 Tool Calling |
| `POST` | `/chat/stream` | SSE 流式聊天 |
| `POST` | `/extract/study-note` | 学习笔记结构化提取 |
| `POST` | `/tools/confirm` | 写入工具确认或拒绝 |

## 模块二：简历 Bullet Points

### Bullet 1：项目整体架构

```text
设计并实现 AI 学习陪跑助手后端，基于 FastAPI 构建 `/chat`、`/chat/stream`、`/extract/study-note` 和 `/tools/confirm` 等核心接口，采用 router/schema/service/llm_client/tools/data 分层架构，将模型调用、Prompt 管理、会话记忆、工具执行和响应包装解耦，形成可演示、可扩展的 AI 应用工程骨架。
```

STAR 拆解：

| 维度 | 内容 |
|---|---|
| S | 需要把零散大模型调用升级成可被前端调用的后端服务 |
| T | 构建一个具备聊天、提取、记忆、流式和工具调用能力的 AI 学习助手 |
| A | 采用 FastAPI 分层架构，拆分 router/schema/service/llm_client/tools/data |
| R | 项目具备清晰接口、可运行 Demo、可扩展模型和工具能力 |

### Bullet 2：结构化输出和稳定性

```text
实现学习笔记结构化提取链路，通过 Prompt 约束模型输出 JSON，并使用 JSON 解析与 Pydantic 进行字段级校验；针对模型输出不稳定问题设计有限 repair 流程，将解析失败、校验失败和最终失败统一映射为可观测错误响应，提高前后端协作中的数据稳定性。
```

突出点：

1. 不是只让模型“总结文本”。
2. 强调后端对模型输出做解析、校验和兜底。
3. 体现 AI 应用工程里“模型输出不可盲信”的意识。

### Bullet 3：上下文管理和摘要记忆

```text
实现基于 `conversation_id` 的多轮对话管理，并引入“最近历史窗口 + summary memory”机制：保留最近 3 轮原文上下文，将较早对话压缩为摘要记忆后参与模型调用，在控制 Context Window 成本的同时保留用户长期学习目标、关键知识点和薄弱点信息。
```

突出点：

1. 说明你知道多轮对话不是模型天然记住。
2. 说明你知道 Context Window 有成本和长度限制。
3. 说明你做了工程取舍：近期语境保留原文，长期背景用摘要。

### Bullet 4：SSE 和 Tool Calling 安全边界

```text
实现 SSE 流式响应和 Tool Calling 工具调用链路：通过 `StreamingResponse` 按 `start/metadata/chunk/done/error` 事件推送长文本回答，并为工具调用设计白名单、参数校验、`read/write/sensitive` 权限分类、写入确认、参数 hash 防篡改和防重复执行机制，提升用户体验和工具调用安全性。
```

突出点：

1. SSE 体现用户体验优化。
2. Tool Calling 体现 AI 应用从“回答”走向“行动”。
3. 权限边界体现工程安全意识。

如果简历篇幅只能放 2 条，建议保留 Bullet 1 和 Bullet 4。

## 模块三：项目展示与讲解答辩脚本

### 3.1 演示前准备

启动服务：

```powershell
python -m uvicorn app.main:app --reload
```

打开接口文档：

```text
http://127.0.0.1:8000/docs
```

打开前端 Demo：

```text
web_demo/index.html
```

开场讲解：

```text
这个项目是我做的 AI 学习陪跑助手 v1，定位是一个工程化的 AI 应用后端。它不是单纯调用一次大模型 API，而是围绕真实 AI 应用常见问题做了分层设计，包括 Prompt 场景、结构化输出、多轮上下文、摘要记忆、流式响应、Tool Calling 和工具权限边界。接下来我按接口链路演示一遍。
```

### 3.2 第一步：健康检查

操作：

```text
GET /health
```

讲解词：

```text
我先调用健康检查接口，确认后端服务正常启动，并且可以看到当前安全配置摘要，比如是否使用 mock 模型、模型名称、是否配置 API Key。这里不会返回真实 API Key，避免配置泄露。
```

面试官可能追问：

```text
为什么健康检查里不能返回完整配置？
```

回答：

```text
健康检查可能被监控系统或前端访问，只应该返回可公开的状态信息。API Key、内部路径、详细错误栈等敏感信息不能暴露。
```

### 3.3 第二步：普通聊天

操作：

```text
POST /chat
```

示例请求：

```json
{
  "message": "请用简单的话解释什么是 Tool Calling",
  "mode": "study",
  "temperature": 0.3
}
```

讲解词：

```text
这里演示普通聊天接口。前端提交的是 ChatRequest，请求进入 router 后先由 Pydantic 做请求体校验，再进入 service 层。service 会根据 mode 选择对应 Prompt 场景，组装 system、history、summary memory 和当前 user 消息，最后通过 llm_client 调用 mock 或真实模型，并用统一响应结构返回 answer、conversation_id、model、usage 等字段。
```

强调点：

```text
这个接口不是简单 return 一个字符串，而是返回结构化响应，方便前端展示、后端排查、统计 usage 和继续多轮对话。
```

### 3.4 第三步：结构化提取

操作：

```text
POST /extract/study-note
```

示例请求：

```json
{
  "note": "今天学习了 Tool Calling。模型不会真正执行工具，只会返回 tool_calls，后端需要校验工具名和参数，再执行白名单工具。",
  "temperature": 0.2
}
```

讲解词：

```text
这一步演示结构化输出。普通聊天适合人看，但很多业务需要后端继续处理数据，所以我做了学习笔记结构化提取接口。模型会按 Prompt 输出 JSON，后端再做 JSON 解析和 Pydantic 校验。如果模型输出格式不稳定，会触发 repair prompt 做一次有限修复，仍失败就返回统一错误。
```

强调点：

```text
AI 输出不能默认可信，Prompt 只是第一层约束，后端解析和校验才是工程兜底。
```

### 3.5 第四步：SSE 流式输出

操作：

```text
POST /chat/stream
```

讲解词：

```text
长回答如果等模型全部生成完再返回，用户会感觉页面卡住。所以我实现了 SSE 流式输出接口。后端通过 StreamingResponse 返回 text/event-stream，并把过程拆成 start、metadata、chunk、done、error 事件。前端通过 fetch 读取 response.body 流，收到 chunk 就逐步渲染到页面。
```

前端配合说明：

```text
这里没有使用 EventSource，因为 EventSource 默认更适合 GET 请求，而当前聊天接口需要 POST 请求体传 message、mode、temperature 和 conversation_id。所以前端用 fetch + ReadableStream 读取流式响应。
```

强调点：

```text
SSE 改善的是首字响应和用户等待体验，不等于模型本身更快。它让用户可以边接收边阅读。
```

### 3.6 第五步：工具调用

操作：

```text
POST /chat
```

示例请求：

```json
{
  "message": "我明天有 3 小时，薄弱点是 Tool Calling 和代码阅读，帮我安排学习计划",
  "mode": "study",
  "temperature": 0.2
}
```

讲解词：

```text
这一步演示 Tool Calling。service 会先根据用户意图判断是否开放学习工具 schema。模型如果认为需要工具，会返回 tool_calls。后端不会直接相信模型，而是通过工具白名单和 Pydantic 参数校验，确认工具名和参数合法后执行 Python 工具函数，再把 tool_results 回填给模型，第二次模型调用生成最终回答。
```

强调点：

```text
模型不是自己执行工具，它只有请求调用工具的权利，真正执行权在后端。
```

### 3.7 第六步：写入确认

操作：

先触发写入类工具：

```json
{
  "message": "请帮我保存复习任务，薄弱点是 Tool Calling 和代码阅读",
  "mode": "study",
  "temperature": 0.2
}
```

响应中会看到：

```text
execution_status = pending_confirmation
confirmation_id = confirm_xxxxxxxx
arguments_hash = ...
```

再调用：

```text
POST /tools/confirm
```

示例请求：

```json
{
  "confirmation_id": "confirm_xxxxxxxx",
  "approved": true
}
```

讲解词：

```text
这里演示工具权限边界。生成计划、查询笔记这类只读工具可以直接执行；但保存复习任务属于写入操作，会修改系统状态，所以不能让模型直接执行。后端会先生成 pending_confirmation，让用户确认。确认后，后端还会检查 confirmation_id、操作状态、过期时间、arguments_hash 和参数 schema，确认没有重复提交和参数篡改后才真正执行。
```

强调点：

```text
用户确认的是操作意图，后端二次校验的是执行时仍然安全。
```

### 3.8 收尾讲解

```text
这个 v1 项目目前主要解决 AI 应用后端的基础工程能力：接口分层、模型调用、结构化输出、多轮记忆、流式体验和工具安全。后续如果继续升级，我会把 JSON 持久化替换为数据库或 Redis，把真实模型调用改成异步 httpx，并在 RAG 和 Agent 阶段引入 LangChain 或 LangGraph 做更复杂的检索和流程编排。
```

## 模块四：高频面试题及解答思路

### 问题 1：你是怎么处理多轮对话的 Context Window 限制的？

回答思路：

```text
我没有把完整历史无限塞进 messages，而是使用“最近历史窗口 + 摘要记忆”的策略。最近 3 轮对话保留原文，因为它最接近当前问题，语义细节最重要；更早的历史会压缩成 summary_memory，记录用户长期学习目标、已讨论的关键知识点、薄弱点和当前任务状态。模型调用时按 system -> summary_memory -> recent_history -> current_user 的顺序组装 messages。
```

实现细节：

1. `conversation_id` 标识一场对话。
2. `conversation_store` 保存 user/assistant 历史。
3. `memory_service` 判断历史是否超过阈值。
4. 超过阈值后调用模型生成 `summary_memory`。
5. `summarized_messages_count` 记录已经压缩过的消息数量，避免重复压缩。
6. 摘要失败不会阻断当前聊天，只记录 `memory_summary_failed`。

工程取舍：

```text
最近历史保留原文是为了减少摘要丢失当前语境；更早历史压缩是为了节省 tokens 和降低上下文成本。摘要记忆会损失细节，所以它不能完全替代最近对话，也不能替代后续 RAG。
```

### 问题 2：SSE 流式输出在工程实现中有什么坑？前端如何配合？

回答思路：

```text
SSE 的关键不是简单 return 多段文本，而是要遵守 text/event-stream 格式。每条事件需要包含 event 和 data，并且最后要有空行，浏览器或前端解析器才知道一条事件结束了。后端用 StreamingResponse 持续返回事件，前端用 fetch 读取 response.body 流，逐段解析并渲染 chunk。
```

工程坑点：

1. `media_type` 要设置为 `text/event-stream`。
2. 每条 SSE 事件最后必须有空行。
3. 需要设计 `start/metadata/chunk/done/error`，否则前端不知道什么时候开始、什么时候结束、什么时候报错。
4. 如果没有 `done`，前端可能一直保持 loading。
5. POST 场景下不能简单套用原生 `EventSource`，因为 `EventSource` 默认 GET 更自然。
6. 流式接口也要处理异常，不能连接断了但前端不知道原因。

前端配合：

```text
前端通过 fetch 发 POST 请求，然后读取 response.body 的 ReadableStream。收到 chunk 事件就追加到页面，收到 metadata 展示模型和 usage，收到 done 停止 loading，收到 error 展示错误提示。
```

### 问题 3：Tool Calling 的权限边界是如何划分和保证安全的？

回答思路：

```text
我不会让模型直接执行工具。模型只能提出 tool_call 请求，真正执行要经过后端白名单、权限分类和参数校验。当前项目把工具分为 read、write、sensitive。只读工具在参数合法后可以直接执行；写入工具会返回 pending_confirmation，用户确认后再调用 /tools/confirm；敏感工具后续需要更严格审批和审计。
```

安全机制：

1. 工具必须存在于后端注册表或白名单。
2. 工具参数必须通过 Pydantic schema 校验。
3. 写入工具必须先进入 `pending_confirmation`。
4. `confirmation_id` 用来找回待确认操作。
5. `arguments_hash` 用来确认参数没有被篡改。
6. 确认后仍要检查状态、过期时间、权限和参数 schema。
7. 已处理的确认操作不能重复执行。
8. 工具结果用 `executed/failed/rejected/empty_result/pending_confirmation` 区分。

核心表达：

```text
模型只有建议权和请求权，后端才有执行权和风控责任。
```

### 问题 4：Python 异步编程在当前项目中提升了哪个环节的性能？

安全回答：

```text
当前 v1 没有把核心模型 HTTP 调用全面改成 async/await，所以我不会把异步并发说成已经完成的性能优化。当前已经实现的是 SSE 流式响应，它主要提升用户感知体验，让用户不用等完整答案生成完才看到内容。
```

然后补充可升级方案：

```text
如果继续做性能升级，我会优先把真实模型调用和外部工具调用改造成异步。具体做法是把 router 改成 async def，在 llm_client 中使用 httpx.AsyncClient，把耗时的模型请求、RAG 检索、外部 API 工具调用放到异步链路中。这样在高并发场景下，服务不会因为等待网络 I/O 阻塞线程，可以更好地处理多个用户请求。
```

能提升的环节：

1. 等待大模型 HTTP 响应。
2. 等待外部工具 API。
3. 等待 RAG 检索或数据库查询。
4. 多个独立工具调用并发执行。

面试加分点：

```text
异步不是让单次模型生成更快，而是在 I/O 等待多、并发请求多时提升服务吞吐和资源利用率。
```

### 问题 5：为什么结构化输出不能只靠 Prompt？

回答思路：

```text
Prompt 只能提高模型按格式输出的概率，但不能保证模型永远返回合法 JSON。AI 输出本质上是不可信输入，所以后端必须做 JSON 解析和 Pydantic 校验。解析解决“是不是合法 JSON”，校验解决“字段是不是我们要的结构和类型”。如果失败，可以有限 repair；repair 后仍失败，就返回统一错误，不把坏数据交给前端或数据库。
```

项目实现：

1. `extract_prompts.py` 约束输出格式。
2. `parse_json_object` 解析模型原始文本。
3. `StudyNoteExtractData` 校验字段结构。
4. `repair_prompts.py` 在失败后进行一次修复。
5. `LLM_OUTPUT_REPAIR_FAILED` 表示修复后仍失败。

### 问题 6：为什么要做 router/schema/service/llm_client/tools/data 分层？

回答思路：

```text
分层的目的不是为了显得复杂，而是为了让变化点隔离。router 只处理 HTTP，schema 负责数据结构，service 负责编排业务流程，llm_client 隔离模型供应商差异，tools 负责具体工具能力，data 负责存储。这样后续换模型、加工具、换数据库、改 Prompt 或加前端，都不会牵一发而动全身。
```

举例：

```text
如果要从 mock 模型切到 DeepSeek 或 CloseAI，主要改 llm_client 和 .env，不需要改 router。
如果要新增 RAG 检索工具，主要加 tools 和 service 编排，不需要把工具逻辑塞进 HTTP 入口。
如果要从 JSON 文件换数据库，主要改 data 层，不需要重写聊天业务。
```

面试总结：

```text
这个项目的分层设计，是为了把 AI 应用中最容易变化的部分隔离出来：模型供应商会变，Prompt 会变，工具会变，存储会变，但 HTTP 接口和业务主流程应该尽量稳定。
```

## 5. 最终 60 秒项目介绍

```text
我做的项目叫 AI 学习陪跑助手 v1，是一个基于 FastAPI 的 AI 应用后端。它不是简单调用大模型，而是把模型能力封装成工程化服务。项目支持普通聊天、三种 Prompt 场景、学习笔记结构化提取、多轮对话、摘要记忆、JSON 本地持久化、SSE 流式输出、前端 Demo 联调，以及 Tool Calling 工具调用。

技术上，我采用 router/schema/service/llm_client/tools/data 分层架构。router 负责 HTTP 入口，schema 做请求和响应校验，service 编排业务流程，llm_client 适配 mock 或真实模型，tools 管理工具 schema、参数校验和权限边界，data 负责会话和确认操作存储。

项目里我重点解决了几个 AI 应用常见工程问题：第一，模型输出不稳定，所以结构化提取要做 JSON 解析、Pydantic 校验和 repair；第二，多轮对话会受 Context Window 限制，所以我采用最近历史窗口加摘要记忆；第三，长回答等待体验差，所以用 SSE 做流式输出；第四，Tool Calling 不能让模型直接执行工具，所以我设计了只读、写入、敏感工具分类，写入工具需要 pending_confirmation 和二次校验。

后续我会把 JSON 存储升级成数据库或 Redis，把真实模型调用改成异步 httpx，并在 RAG 和 Agent 阶段引入 LangChain 或 LangGraph 做更复杂的检索和流程编排。
```
