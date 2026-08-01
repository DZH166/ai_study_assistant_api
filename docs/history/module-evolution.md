# 历史演进快照：AI 学习陪跑助手与 RAG 工作台

> 本文保留项目早期 Module15-29 的学习与演进记录，不代表当前“溯知”版本的功能边界、依赖或启动方式。当前说明以仓库根目录 README 为准。

## 项目定位

这是一个基于 FastAPI 的 AI 学习陪跑助手与本地知识库工作台。项目在聊天、多轮记忆、SSE、结构化输出和 Tool Calling 基础上，加入多格式文档解析、本地 OCR、持久化索引、BM25 + 向量混合检索、RRF 融合、可选 reranker、来源引用和自动化评估。

访问 `http://127.0.0.1:8000/demo/` 可以使用完整中文工作台；`/docs` 保留给接口调试。

后端链路：

```text
前端请求
-> FastAPI router
-> Pydantic schema 校验
-> service 编排业务流程
-> prompt / memory / tool / llm_client 分层协作
-> 统一响应给前端
```

## 核心功能亮点

| 功能 | 说明 |
|---|---|
| 多场景聊天接口 | `/chat` 支持学习助手、面试助手、总结助手三种 Prompt 场景 |
| 结构化数据提取 | `/extract/study-note` 将学习笔记提取为核心知识点、薄弱点、复习建议、抽问题和面试题 |
| 模型输出修复 | 对结构化输出进行 JSON 解析、Pydantic 校验和有限 repair |
| 多轮对话 | 使用 `conversation_id` 管理会话历史 |
| 摘要记忆 | 对较早历史压缩为 `summary_memory`，降低上下文成本 |
| 本地持久化 | 使用 JSON 文件保存会话，服务重启后可恢复历史 |
| SSE 流式输出 | `/chat/stream` 通过 `text/event-stream` 分段返回回答 |
| 前端工作台 | `/demo/` 提供聊天问答、知识库管理、检索调试和评估中心四个中文工作区 |
| Tool Calling | 模型可请求后端生成计划、复习任务、查询笔记或检索知识库 |
| 工具权限边界 | 只读工具可直接执行，写入工具需要 `pending_confirmation` 和 `/tools/confirm` |
| 多格式资料解析 | 支持 Markdown、TXT、文本/扫描 PDF、DOCX、PNG/JPG/WEBP；扫描资料使用本地 RapidOCR |
| 混合检索 | 使用 Jieba + BM25 与 BGE + FAISS 双路召回，通过 RRF 排名融合 |
| 可选重排 | 支持本地 CrossEncoder reranker；默认关闭，模型不可用时降级为 RRF |
| 索引持久化 | FAISS、chunk 元数据与 manifest 版本化保存，重建失败保留旧索引 |
| 低相关拒答与来源 | 无有效候选时拒答；返回文档、章节、页码和各阶段分数 |
| 自动化评估 | 提供 Recall@K、MRR、来源命中率和拒答准确率 |
| 真实 LLM 联调 | 支持 DeepSeek（OpenAI-compatible），通过 `.env` 在 mock/真实模型间切换 |

## 技术栈

当前已实现：

| 技术 | 用途 |
|---|---|
| Python | 后端主语言 |
| FastAPI | HTTP API 服务、自动接口文档、请求响应处理 |
| Pydantic | 请求体、响应体、工具参数、模型输出结构校验 |
| httpx | OpenAI-compatible 模型 HTTP 调用 |
| python-dotenv | `.env` 环境变量管理 |
| sentence-transformers | 本地中文 BGE Embedding 与可选 CrossEncoder 重排 |
| faiss-cpu / numpy | 向量索引、余弦相似度检索与持久化 |
| rank-bm25 / jieba | 中文关键词检索 |
| pypdfium2 / python-docx | 当前 PDFium 与 Word 文档解析 |
| RapidOCR / ONNX Runtime | 本地图片与扫描 PDF OCR |
| SSE / StreamingResponse | 流式响应 |
| 原生 HTML/CSS/JavaScript | 中文 RAG 可视化工作台 |
| JSON 文件存储 | 会话历史本地持久化 |
| ProviderAdapter | 供应商适配层，封装 tool_choice/stream/header 差异，一键切换供应商 |

当前未宣称已完成，但后续可升级：

| 技术 | 当前状态 |
|---|---|
| asyncio / async httpx | 当前 v1 重点是工程链路和流式体验，后续可把真实模型调用改为异步并发 |
| LangChain / LangGraph | 当前 v1 先手写底层链路，后续 RAG 和 Agent 阶段再引入框架对照 |

## 后端分层架构

```mermaid
flowchart TD
    A["Frontend Demo / API Client"] --> B["routers"]
    B --> C["schemas"]
    B --> D["services"]
    D --> E["prompts"]
    D --> F["memory_service"]
    D --> G["tools"]
    D --> H["llm_client"]
    D --> I["data / storage"]
    H --> K["provider_adapter"]
    K --> J["Mock LLM or OpenAI-compatible API"]
```

| 分层 | 职责 |
|---|---|
| `routers` | HTTP 入口层，负责接收请求、调用 service、返回统一响应 |
| `schemas` | 数据结构层，负责请求体、响应体、工具确认体、结构化输出字段校验 |
| `services` | 业务编排层，负责组织 messages、调用模型、处理记忆、工具调用和响应组装 |
| `prompts` | Prompt 模板层，负责不同场景 system prompt、结构化提取 prompt 和 repair prompt |
| `llm_client` | 模型适配层，负责 mock/真实模型切换、HTTP 请求、usage 提取和错误映射 |
| `tools` | 工具能力层，负责 Tool Schema、工具参数校验、工具函数和权限元信息 |
| `data` | 数据访问层，负责会话存储、JSON 持久化、工具确认快照 |
| `utils` | 通用工具层，负责统一响应和模型输出解析 |

## 核心接口列表

| Method | Path | 作用 |
|---|---|---|
| `GET` | `/` | 跳转到中文工作台 `/demo/` |
| `GET` | `/health` | 健康检查、模型配置摘要与知识库状态 |
| `GET` | `/knowledge-base/status` | 索引、OCR、重排和文档规模状态 |
| `GET` | `/knowledge-base/documents` | 查看资料列表 |
| `POST` | `/knowledge-base/documents/upload` | 上传并解析资料、原子重建索引 |
| `DELETE` | `/knowledge-base/documents/{id}` | 删除上传资料并重建索引 |
| `POST` | `/knowledge-base/search/debug` | 展示 BM25、向量、RRF 与重排候选 |
| `POST` | `/knowledge-base/evaluation/run` | 运行固定评估集 |
| `POST` | `/knowledge-base/ask` | 知识库问答、拒答与来源引用 |
| `POST` | `/chat` | 多场景聊天、多轮记忆与 Tool Calling |
| `POST` | `/chat/stream` | SSE 流式聊天 |
| `POST` | `/extract/study-note` | 学习笔记结构化提取 |
| `POST` | `/tools/confirm` | 写入类工具人工确认 |

## 项目演示顺序

建议面试展示时按这个顺序演示：

```text
1. GET /health
2. POST /chat 普通聊天
3. POST /extract/study-note 结构化提取
4. POST /chat/stream SSE 流式输出
5. POST /knowledge-base/ask 知识库问答与来源引用
6. POST /chat 触发 Tool Calling（含 search_knowledge_base）
7. POST /tools/confirm 确认写入类工具
```

## 简历表达

```text
AI 学习陪跑助手：基于 FastAPI 构建 AI 应用后端与中文 RAG 工作台，支持多场景 Prompt、结构化输出、多轮会话、摘要记忆、SSE、Tool Calling 和工具权限边界。实现 Markdown/TXT/PDF/DOCX/扫描图片本地解析与 OCR，采用标题优先切块、BGE + FAISS 向量召回、Jieba + BM25 关键词召回和 RRF 排名融合，并提供可选 CrossEncoder 重排、低相关拒答、来源引用、版本化索引持久化与 Recall@K/MRR 自动评估。知识库既可通过独立 API 问答，也可作为只读工具接入聊天流程；通过 ProviderAdapter 支持 mock 与 DeepSeek OpenAI-compatible API 切换。
```

## 当前版本边界

1. Reranker 已接入为可选能力，但默认关闭；启用会首次下载较大的本地模型，并增加 CPU/内存与响应时间。未启用时使用 BM25 + 向量 + RRF。
2. 本地 OCR 已验证中文图片和扫描 PDF；识别质量仍取决于清晰度、版面、字体和表格复杂度。
3. 支持 `.docx`，不支持旧 `.doc`；旧格式请先在 Word 中另存为 `.docx`。
4. 当前索引适合单机学习与演示；多进程生产部署还需要外部任务队列、共享存储、权限和配额。
5. SSE 当前用于跑通接口与前端链路，真实模型 token streaming 与 async 并发仍可继续升级。
6. 若 DeepSeek Key 失效，生成回答会返回结构化鉴权错误；检索、调试与评估仍可在 mock 模式独立验证。

---

## 学习演进记录

本项目从 `module15_chat_api` 演进而来，当前定位是 `ai_study_assistant_api` 的第一版后端骨架。

它的目标不是只做一个普通聊天接口，而是逐步升级成 AI 学习陪跑助手，支持多场景 Prompt、结构化输出、多轮上下文、流式响应、工具调用和学习记录管理。

本项目从 Module15 的 `/chat` 接口升级而来。

Module15 重点：把 Prompt、messages、模型调用和 FastAPI 接口串成一个最小可运行的聊天接口。

Module16 重点：把模型供应商、API Key、base_url、model、timeout、是否使用 mock 等配置从代码里抽出来，统一交给 `.env` 和配置层管理。

## 文件结构

```text
app/
  main.py                 主应用入口，创建 FastAPI app 并挂载路由
  core/config.py          配置中心，负责读取 .env 和环境变量
  data/conversation_store.py  会话存储层，负责保存和读取多轮对话历史
  routers/chat.py         HTTP 接口层，负责接请求、调 service、返回响应
  schemas/chat.py         请求体和响应体结构，Pydantic 在这里做字段校验
  services/chat_service.py 聊天业务流程，负责组装 messages 并调用模型客户端
  services/memory_service.py 会话记忆压缩服务，负责生成和包装 summary memory
  tools/study_tools.py     学习工具层，负责 Tool Schema、工具参数校验和工具函数执行
  llm_client/client_factory.py 统一模型调用入口，根据配置决定使用 mock 还是真实模型
  llm_client/mock_client.py 模拟大模型调用，后续可替换成真实模型 API
  llm_client/openai_compatible_client.py 真实 OpenAI-compatible HTTP 调用客户端
  llm_client/provider_adapter.py       供应商适配层，封装 tool_choice/stream/header 差异
  llm_client/llm_error_handler.py 模型调用错误映射，把供应商错误转换成安全响应
  utils/response.py       统一响应格式
web_demo/
  index.html              Module27 前端演示页，调用 /chat 和 /chat/stream
```

## 配置文件

项目根目录有两个配置文件：

```text
.env.example  配置模板，可以分享给别人
.env          本地真实配置，不应该提交到 GitHub
```

当前 `.env` 示例：

```text
APP_ENV=dev
USE_MOCK_LLM=true

LLM_PROVIDER=mock
LLM_API_KEY=
LLM_BASE_URL=https://api.example.com/v1
LLM_MODEL_NAME=mock-chat-model-from-env
LLM_TIMEOUT=30
```

字段解释：

1. `APP_ENV`：当前运行环境，例如 dev、test、prod。
2. `USE_MOCK_LLM`：是否使用 mock 模型。学习阶段先用 true。
3. `LLM_PROVIDER`：模型供应商名称，例如 mock、deepseek、closeai、openai-compatible。
4. `LLM_API_KEY`：模型调用密钥，真实项目不能写死在代码里。
5. `LLM_BASE_URL`：模型服务地址。
6. `LLM_MODEL_NAME`：具体模型名称。
7. `LLM_TIMEOUT`：模型请求最多等待多少秒。

注意：真实 API Key 只能放在你本机 `.env` 或服务器环境变量里，不要写进 Python 文件，不要发到聊天窗口，不要提交到 GitHub。

## 切换真实模型

如果要调用 DeepSeek、CloseAI 或其他 OpenAI-compatible 平台，可以在 `.env` 中改成类似：

```text
USE_MOCK_LLM=false
LLM_PROVIDER=deepseek
LLM_API_KEY=你的真实密钥
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL_NAME=deepseek-chat
LLM_TIMEOUT=30
```

当前真实模型调用逻辑在：

```text
app/llm_client/openai_compatible_client.py
```

它负责构造 `headers`、`json` 请求体，发送 HTTP 请求，并从响应中提取 `answer` 和 `usage`。

## 启动方式

本地学习环境曾将依赖和模型缓存放在非系统盘；当前版本已改为可配置缓存目录。

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

或使用同样固定为 8000 端口的包入口：

```powershell
.\.venv\Scripts\python.exe -m app
```

启动后访问：

```text
中文工作台：http://127.0.0.1:8000/demo/
接口文档：http://127.0.0.1:8000/docs
健康检查：http://127.0.0.1:8000/health
```

工作台包含聊天问答、知识库管理、检索调试和评估中心，不需要手动填写 API 地址。

## 测试请求

`POST /chat`

```json
{
  "message": "什么是 FastAPI router？",
  "mode": "study",
  "temperature": 0.3,
  "prompt_scene": "learning_assistant"
}
```

首次请求不需要传 `conversation_id`，后端会自动创建会话编号并返回。

多轮请求示例：

```json
{
  "conversation_id": "conv_76f8a110",
  "message": "那 schema 又是什么？",
  "mode": "study",
  "temperature": 0.3
}
```

Module23 之后，前端不再需要每次都传完整 `history`。前端只需要保存并回传 `conversation_id`，后端会根据这个编号读取最近几轮历史，再组装成大模型需要的 `messages`。

旧字段仍然兼容：

```json
{
  "question": "什么是 Prompt 工程化？",
  "prompt_scene": "interview_assistant",
  "temperature": 0.3
}
```

兼容旧字段的原因是：真实项目接口升级不能突然破坏已有前端、测试脚本或外部调用方。新字段 `message/mode` 让接口更业务化，旧字段 `question/prompt_scene` 保证历史调用还能继续运行。

## Prompt 场景

Module20 新增了 Prompt 模板工程化能力。Prompt 不再写死在 `service` 层，而是统一放在：

```text
app/prompts/chat_prompts.py
```

当前 `/chat` 支持 3 种 `prompt_scene`：

| prompt_scene | 场景 | 用途 |
|---|---|---|
| `learning_assistant` | 学习助手 | 解释概念、拆解知识点、辅助理解代码和工程意义 |
| `summary_assistant` | 总结助手 | 根据学习内容提炼重点、难点、易错点和面试点 |
| `interview_assistant` | 面试助手 | 把知识点整理成更接近面试表达的回答 |

请求示例：

```json
{
  "question": "什么是 Prompt 工程化？",
  "history": [],
  "temperature": 0.3,
  "prompt_scene": "interview_assistant"
}
```

工程意义：

1. `service` 层只负责业务流程，不维护大段 Prompt 文本。
2. Prompt 属于高频变化的业务资产，单独放在 `prompts` 层更方便维护和扩展。
3. 后续结构化输出、RAG Prompt、Agent Prompt 都可以复用这套拆分方式。

面试表达：

```text
我把 Prompt 从业务 service 中拆成独立 prompts 层，并通过 prompt_scene 支持学习助手、总结助手和面试助手等多场景切换。这样可以避免 Prompt 和业务流程耦合，后续扩展 RAG Prompt、结构化输出 Prompt 或 Agent Prompt 时，只需要扩展 Prompt 模板层。
```

## 学习笔记结构化提取

Module21 新增了结构化输出能力。接口不再让 AI 返回一段普通文本，而是把学习笔记提取成后端可继续处理的固定字段。

接口：

```text
POST /extract/study-note
```

请求示例：

```json
{
  "note": "今天学习了 Prompt 工程化。Prompt 不应该直接写死在 service 里，因为它是高频变化的业务资产。service 更适合负责业务流程，prompts 层负责管理不同场景的 system prompt。",
  "temperature": 0.2
}
```

响应中的 `data.extraction` 会包含：

| 字段 | 含义 |
|---|---|
| `core_concepts` | 核心知识点 |
| `weak_points` | 薄弱点 |
| `review_suggestions` | 复习建议 |
| `quiz_questions` | 知识点抽问题 |
| `interview_questions` | 面试题 |

工程链路：

```text
router 接收请求
-> schema 校验 note / temperature
-> service 组装结构化提取 Prompt
-> llm_client 调用 mock 或真实模型
-> output_parser 解析 JSON
-> Pydantic 校验输出结构
-> router 返回统一响应
```

工程意义：

1. 普通文本适合人看，但不适合后端继续处理。
2. 结构化输出可以继续用于前端展示、复习文档生成、知识卡片、数据库存储和后续统计。
3. Prompt 只能要求模型输出 JSON，后端还必须用解析器和 Pydantic 做结构校验。

面试表达：

```text
我在 AI 学习助手项目中实现了学习笔记结构化提取接口。用户输入一段学习笔记后，后端通过 Prompt 约束模型输出固定 JSON，再用 output_parser 解析成 Python dict，并用 Pydantic 校验字段结构，最终返回核心知识点、薄弱点、复习建议、抽问题和面试题。这样模型输出不再只是展示文本，而是可以继续被系统处理的数据。
```

## 模型输出修复

Module22 新增了结构化输出修复策略。结构化输出不能只依赖 Prompt，因为模型可能返回非法 JSON、缺字段、字段类型错误，或者在 JSON 前后添加多余解释。

当前 `/extract/study-note` 的处理链路升级为：

```text
第一次模型输出
-> JSON 解析和 Pydantic 校验
-> 如果失败，构造 repair prompt
-> 让模型只修复上一轮坏输出
-> 再解析和校验一次
-> 仍失败则返回统一错误
```

成功响应会记录修复状态：

```json
{
  "repaired": true,
  "repair_reason": "第一次输出缺少字段"
}
```

这两个字段用于排查模型输出稳定性。真实项目中可以统计修复比例，用来判断 Prompt 是否需要优化、schema 是否过严、模型是否不稳定。

面试表达：

```text
我没有只依赖 Prompt 保证模型输出格式，而是在结构化提取接口中增加了解析、Pydantic 校验和一次 repair 重试。第一次输出不符合 JSON 或字段结构时，后端会把原始输出、错误原因和目标 schema 交给模型做格式修复；修复成功后记录 repaired 和 repair_reason，修复失败则返回统一错误。这样可以提升 AI 输出稳定性，同时保留可观测性。
```

## 多轮对话上下文管理

Module23 新增了后端会话管理能力。以前的 `/chat` 接口如果要多轮对话，需要前端每次把完整 `history` 传给后端；这会让前端承担过多上下文管理责任，也容易导致历史格式混乱、请求体越来越大。

当前升级后的链路是：

```text
第一次请求不传 conversation_id
-> 后端创建 conv_xxxxxxxx
-> 调用模型并保存 user/assistant 两条消息
-> 返回 conversation_id 给前端

第二次请求带 conversation_id
-> 后端读取最近 N 轮历史
-> 组装 system + recent_history + 当前 user
-> 调用模型
-> 继续保存本轮 user/assistant
```

核心文件：

| 文件 | 职责 |
|---|---|
| `app/data/conversation_store.py` | 临时会话仓库，负责创建会话、读取会话、追加消息、截取最近历史 |
| `app/schemas/chat.py` | 定义 `MessageItem`、`Conversation`、`ChatRequest`、`ChatResponse` 等结构 |
| `app/services/chat_service.py` | 组织聊天主流程，决定创建新会话还是读取旧会话，并组装大模型 `messages` |

当前历史截取策略：

```text
MAX_HISTORY_ROUNDS = 3
```

也就是每次调用大模型时，最多带最近 3 轮上下文。一轮通常包含一条 `user` 消息和一条 `assistant` 消息，所以最多带 6 条历史消息，再加上当前 `system` 和当前 `user`。

这样做的原因：

1. 避免上下文无限增长，导致请求越来越慢、token 成本越来越高。
2. 避免很久以前的低价值历史干扰当前回答。
3. 为后续升级摘要记忆、长期记忆、RAG 记忆和 Agent 状态管理打基础。

典型响应字段：

| 字段 | 含义 |
|---|---|
| `conversation_id` | 当前会话编号，前端后续请求要继续带回来 |
| `messages_count` | 本次真正发给大模型的消息数量 |
| `history_rounds` | 当前会话已经保存的对话轮数 |
| `stored_messages_count` | 当前会话内存中保存的消息条数 |

面试表达：

```text
我把聊天接口从单次问答升级成了后端管理上下文的多轮对话接口。第一次请求时后端创建 conversation_id，并在模型回答成功后保存 user 和 assistant 消息；后续请求只需要带 conversation_id，后端会读取最近几轮历史，组装成 system + recent_history + current_user 后再调用模型。同时我限制了历史窗口大小，避免上下文无限增长，为后续摘要记忆、长期记忆和 Agent 状态管理打基础。
```

## 会话记忆压缩

Module24 新增了 `summary memory`。Module23 解决的是“后端能保存并读取多轮历史”，Module24 解决的是“历史变长后，不能只靠最近几轮，也不能把全部历史都塞给模型”。

当前策略：

```text
较早历史 -> 压缩成 summary_memory
最近 3 轮 -> 保留原文
当前问题 -> 放在最后
```

最终发给大模型的 messages 顺序：

```text
system
summary_memory
recent_history
current_user
```

为什么要这样做：

1. 完整历史会让 token 成本和响应时间持续增长。
2. 只保留最近几轮可能丢失长期学习目标、薄弱点和任务状态。
3. 摘要记忆能保留长期主线，最近历史能保留当前语境。
4. 这是后续 RAG 记忆、Agent 状态管理和长期学习记录的基础。

核心文件：

| 文件 | 职责 |
|---|---|
| `app/services/memory_service.py` | 判断哪些旧消息需要压缩，调用模型生成 summary memory，并包装成可放入 messages 的 system 消息 |
| `app/data/conversation_store.py` | 保存 `summary_memory` 和 `summarized_messages_count`，避免重复压缩同一批消息 |
| `app/services/chat_service.py` | 在聊天主流程中刷新摘要记忆，并按 `system + summary + recent + user` 组装上下文 |

响应中新增记忆状态字段：

| 字段 | 含义 |
|---|---|
| `memory_summary` | 当前会话已生成的摘要记忆 |
| `memory_summary_used` | 本次调用是否把摘要记忆放入 messages |
| `memory_summary_updated` | 本次调用是否更新了摘要记忆 |
| `memory_summary_failed` | 本次是否尝试更新摘要但失败 |
| `memory_summary_error` | 摘要失败的错误原因 |

摘要压缩不是无损的。它会保留主线、目标、关键知识点、薄弱点和任务状态，但可能丢失原始措辞、细节顺序、语气和一些低频上下文。所以当前策略不是“只用摘要”，而是：

```text
摘要记忆负责长期主线
最近 3 轮负责当前语境
```

面试表达：

```text
我在多轮聊天接口中加入了 summary memory 机制。当会话历史超过最近 3 轮窗口后，后端会把更早且尚未压缩的 user/assistant 消息压缩成摘要记忆，并记录 summarized_messages_count，避免重复压缩同一批历史。后续调用模型时，messages 会按 system + summary_memory + recent_history + current_user 组装。这样既控制了上下文长度和 token 成本，又尽量保留长期学习目标、薄弱点和任务状态，为后续 RAG 记忆和 Agent 状态管理打基础。
```

## Module25：会话持久化

Module25 解决的是“服务重启后会话丢失”的问题。Module23 和 Module24 都已经让后端具备了多轮历史和摘要记忆能力，但它们默认保存在 Python 进程的内存对象里。只要服务停止、电脑关机、进程重启，内存里的 `_CONVERSATIONS` 就会清空。

本模块先使用 JSON 文件做轻量持久化，不直接上数据库。这样做的目的不是说 JSON 比数据库更专业，而是先把“持久化的本质”学清楚：

```text
内存对象 -> 序列化 -> JSON 文件
JSON 文件 -> 反序列化 -> 内存对象
```

保存内容包括：

| 字段 | 为什么必须保存 |
|---|---|
| `conversation_id` | 让前端下次还能继续找到同一段会话 |
| `messages` | 原始 user/assistant 历史，是最重要的原始数据 |
| `summary_memory` | Module24 生成的摘要记忆，避免重启后丢失长期主线 |
| `summarized_messages_count` | 记录已经压缩到哪里，避免重复压缩旧消息 |
| `created_at/updated_at` | 用于后续排序、排查和会话管理 |

核心文件：

| 文件 | 职责 |
|---|---|
| `app/data/conversation_file_store.py` | 负责 Conversation 对象和 JSON 文件之间的序列化、反序列化、保存、读取 |
| `app/data/conversation_store.py` | 仍然作为会话仓库入口，先查内存，内存没有再从 JSON 文件恢复 |
| `app/storage/conversations/` | 保存运行时会话 JSON 文件，真实数据被 `.gitignore` 忽略 |

调用行为：

```text
创建会话 -> 写入内存 -> 保存 JSON
追加 user 消息 -> 更新内存 -> 保存 JSON
追加 assistant 消息 -> 更新内存 -> 保存 JSON
更新 summary_memory -> 更新内存 -> 保存 JSON
服务重启后再次传 conversation_id -> 内存没有 -> 从 JSON 恢复
```

为什么不只保存 `summary_memory`：

```text
summary_memory 是加工后的摘要，不是原始数据。
messages 是原始对话记录。
原始数据可以重新生成摘要，但摘要不能完整还原原始对话。
```

面试表达：

```text
我在多轮聊天项目中加入了轻量级会话持久化。之前会话历史和 summary memory 都保存在 Python 进程内存里，服务重启后会丢失。现在我把 Conversation 对象序列化成 JSON 文件保存，并在内存找不到 conversation_id 时从文件反序列化恢复。这样既保留了 Module23 的多轮历史，也保留了 Module24 的摘要记忆状态。这个版本先用 JSON 理解持久化本质，后续可以平滑替换成 SQLite、MySQL 或 PostgreSQL。
```

## Module26：SSE 流式输出

Module26 新增了 `POST /chat/stream`。它不是替代普通 `/chat`，而是在聊天、长文本讲解、报告生成这类需要等待模型输出的场景下，提供更好的交互体验。

普通 `/chat` 的响应模式是：

```text
前端发送请求
-> 后端等待模型完整生成
-> 一次性返回 JSON
```

`/chat/stream` 的响应模式是：

```text
前端发送请求
-> 后端开始处理
-> 后端持续推送 start / metadata / chunk / done / error 事件
-> 前端收到 chunk 就可以逐步显示内容
```

SSE 的本质是：

```text
text/event-stream 响应类型 + event/data 事件格式
```

其中 `yield` 不是 SSE 本身。`yield` 只是 Python 生成器用来分段产出内容的方式；真正让客户端按 SSE 事件流理解响应的，是 `media_type="text/event-stream"` 和下面这种事件格式：

```text
event: chunk
data: {"content": "一小段回答"}

```

核心链路：

```text
service 生产事件 dict
-> router 转成 SSE 文本
-> StreamingResponse 带着 text/event-stream 类型持续返回
-> 前端根据 start/chunk/done/error 判断当前生成状态
```

核心文件：

| 文件 | 职责 |
|---|---|
| `app/routers/chat.py` | 新增 `/chat/stream`，把 service 事件包装成 SSE 文本，并用 `StreamingResponse` 返回 |
| `app/services/chat_service.py` | 新增 `stream_chat_events()`，复用现有聊天链路并生成 `start/metadata/chunk/done/error` 事件 |

事件含义：

| 事件 | 作用 |
|---|---|
| `start` | 告诉前端流已经开始，并返回 `conversation_id`、`messages_count` 等初始化信息 |
| `metadata` | 返回模型名、usage、fallback 状态等模型调用元信息 |
| `chunk` | 返回真正的回答片段，前端把 `content` 持续拼接到页面上 |
| `done` | 告诉前端本次生成正常结束，可以停止 loading、恢复输入框、保存最终状态 |
| `error` | 告诉前端流式过程中发生错误，避免连接突然断开但前端不知道原因 |

调用示例：

```powershell
curl.exe -N -X POST "http://127.0.0.1:8000/chat/stream" -H "Content-Type: application/json" -d '{\"message\":\"请用一句话解释SSE\",\"mode\":\"study\",\"temperature\":0.3}'
```

返回示例：

```text
event: start
data: {"conversation_id": "conv_xxxxxxxx", "messages_count": 2, "memory_summary_used": false}

event: metadata
data: {"conversation_id": "conv_xxxxxxxx", "model": "mock-chat-model-from-env", "usage": {...}}

event: chunk
data: {"content": "这是 mock 模型回答"}

event: done
data: {"conversation_id": "conv_xxxxxxxx", "history_rounds": 1, "stored_messages_count": 2}
```

当前版本使用 mock 模型模拟流式输出：模型先一次性生成完整 `answer`，后端再按固定长度切成多个 `chunk`。真实大模型 streaming 是模型在生成过程中持续返回 token 或文本片段，后端收到一段就转发一段。Module26 的重点是先跑通 SSE 接口设计、事件格式和前端接收方式，后续接入真实 streaming SDK 时替换底层 `llm_client` 即可。

面试表达：

```text
我在 AI 学习助手项目中新增了 /chat/stream 流式接口。后端通过 FastAPI 的 StreamingResponse 返回 text/event-stream 响应，并把模型生成内容包装成 start、metadata、chunk、done、error 等 SSE 事件持续推送给前端。普通 /chat 继续保留，用于一次性结构化 JSON 返回；/chat/stream 用于长文本生成和聊天场景，前端可以边接收边渲染，提升首字响应速度和用户等待体验。为了保持分层清晰，我让 service 层只生产 event/data 业务事件，router 层再把事件转换成 SSE 文本格式，这样后续即使替换成 WebSocket 或真实模型 streaming，也不会破坏核心业务流程。
```

## Module27：前端展示层补充

Module27 新增了一个轻量前端演示页：

```text
web_demo/index.html
```

它解决的问题是：`/chat` 和 `/chat/stream` 是后端 API，不是普通网页。浏览器地址栏直接访问 `/chat` 时会发 GET 请求，但我们的聊天接口需要前端用 POST 请求提交 JSON 请求体。

前端展示层的完整链路：

```text
用户在网页输入问题
-> JavaScript 读取输入框内容
-> fetch 发送 POST 请求到 FastAPI
-> FastAPI 调用 service 和 llm_client
-> 后端返回 JSON 或 SSE
-> JavaScript 把答案渲染到页面
```

页面支持两种调用方式：

| 按钮 | 调用接口 | 展示方式 |
|---|---|---|
| 普通发送 | `POST /chat` | 等后端返回完整 JSON 后一次性显示 |
| 流式发送 | `POST /chat/stream` | 用 `fetch + ReadableStream` 接收 SSE 事件，收到 `chunk` 就逐步显示 |

为什么流式按钮不用浏览器原生 `EventSource`：

```text
EventSource 默认只能发 GET 请求。
当前项目的 /chat/stream 是 POST 接口，需要请求体传 message、mode、temperature 和 conversation_id。
所以前端用 fetch 发送 POST，再读取 response.body 流。
```

核心文件：

| 文件 | 职责 |
|---|---|
| `web_demo/index.html` | 前端页面，包含 HTML/CSS/JS，负责输入、发送请求、展示结果 |
| `app/main.py` | 增加开发阶段 CORS 配置，让本地 demo 页面可以请求 FastAPI |
| `app/routers/chat.py` | 提供 `/chat` 和 `/chat/stream` 两个后端接口 |

开发阶段 CORS 说明：

```text
Module27 为了方便本地 HTML 页面请求 FastAPI，暂时允许所有来源访问。
生产环境不能直接照搬，需要改成明确的前端域名白名单。
```

运行方式：

1. 启动后端：

```powershell
python -m uvicorn app.main:app --reload
```

2. 打开前端页面：

```text
web_demo/index.html
```

3. 页面默认请求：

```text
http://127.0.0.1:8000
```

面试表达：

```text
我为 AI 学习助手补充了一个轻量前端 demo，用原生 HTML/CSS/JS 调用 FastAPI 后端。页面支持普通 /chat JSON 响应和 /chat/stream SSE 流式响应，能够展示 answer、conversation_id、model、usage 等关键字段。这个 demo 的价值是把后端 API 能力变成可演示的 AI 应用链路，也方便截图、README 展示和面试讲解。
```

## Module28：Tool Calling 基础

Module28 新增了最小 Tool Calling 链路，让 AI 学习助手不再只是直接回答问题，而是可以在需要时请求后端工具生成学习计划或复习任务。

Tool Calling 的核心不是“模型自己执行工具”，而是：

```text
模型提出工具调用请求
-> 后端校验工具名和参数
-> 后端执行白名单内的 Python 工具函数
-> 工具结果回填给模型
-> 模型基于工具结果生成最终回答
```

当前新增的学习工具：

| 工具 | 作用 |
|---|---|
| `generate_tomorrow_plan` | 根据明天可用学习时间和薄弱点生成学习计划 |
| `generate_review_tasks` | 根据薄弱点生成可执行复习任务 |

核心文件：

| 文件 | 职责 |
|---|---|
| `app/tools/study_tools.py` | 定义工具参数模型、`STUDY_TOOL_SCHEMAS`、工具函数和 `execute_study_tool` |
| `app/services/chat_service.py` | 判断是否开放学习工具菜单，处理 `tool_calls`，执行工具并回填工具结果 |
| `app/llm_client/mock_client.py` | 在 mock 模式下模拟模型返回 `tool_calls`，方便无真实 API Key 时测试链路 |
| `app/llm_client/openai_compatible_client.py` | 支持把 `tools` 发送给 OpenAI-compatible 模型，并解析返回的 `tool_calls` |

当前 Tool Calling 链路：

```text
router 接收 POST /chat
-> ChatRequest 校验请求体
-> service 组装 messages
-> should_enable_study_tools 判断是否开放 STUDY_TOOL_SCHEMAS
-> 第一次 call_llm，让模型判断是否返回 tool_calls
-> execute_tool_calls 执行模型请求的工具
-> execute_study_tool 校验工具名和参数，并调用具体 Python 工具
-> tool_results 回填给模型
-> 第二次 call_llm 生成最终 answer
-> ChatResponse 返回 tool_used、tool_calls_count、tool_results 等可观测字段
```

测试示例：

```json
{
  "message": "我明天有3小时，薄弱点是 Tool Calling 和代码阅读，帮我安排学习计划",
  "mode": "study",
  "temperature": 0.2
}
```

预期行为：

```text
tool_used = true
tool_calls_count = 1
tool_results[0].tool_name = generate_tomorrow_plan
```

复习任务示例：

```json
{
  "message": "帮我根据薄弱点 Tool Calling 和代码阅读生成复习任务",
  "mode": "study",
  "temperature": 0.2
}
```

预期行为：

```text
tool_used = true
tool_results[0].tool_name = generate_review_tasks
```

工程意义：

1. `service` 不直接堆具体工具逻辑，只负责工具调用流程编排。
2. `tools` 层负责具体工具能力，后续可以继续扩展 RAG 检索、学习记录查询、文件分析等工具。
3. `should_enable_study_tools` 是轻量工具选择器，避免每次普通聊天都把所有工具菜单发给模型。
4. `execute_study_tool` 是安全执行关口，避免模型随意调用不存在或危险工具。
5. `tool_results` 返回到响应中，方便调试、前端展示和面试讲解。

面试表达：

```text
我在 AI 学习助手项目中实现了一个最小 Tool Calling 链路。后端先根据用户意图判断是否开放学习工具 schema，模型看到候选工具后可以返回 tool_calls。后端不会直接相信模型输出，而是通过 execute_study_tool 做工具白名单和 Pydantic 参数校验，再执行具体 Python 工具函数。工具结果会回填给模型，第二次模型调用再基于结果生成最终回答。这样既保留了模型的语义理解能力，又把真实执行权、安全边界和业务规则控制在后端。
```

## Module29：工具调用错误与权限边界

Module29 在 Module28 的 Tool Calling 最小链路上补充了安全边界。当前项目不再只关心“工具能不能被调用”，还会判断工具权限、工具状态、是否需要用户确认，以及工具失败时应该如何给前端和后端返回清晰信息。

新增工具和能力：

| 能力 | 说明 |
|---|---|
| 工具权限元信息 | 每个工具记录 `permission`、`requires_confirmation` 和说明 |
| 只读工具 | `generate_tomorrow_plan`、`generate_review_tasks`、`search_study_notes` 可在参数合法后直接执行 |
| 写入工具 | `save_review_tasks` 会修改系统状态，需要先返回 `pending_confirmation` |
| 空结果语义 | `search_study_notes` 查询成功但无匹配时返回 `empty_result`，不当作系统失败 |
| 工具确认接口 | 新增 `POST /tools/confirm`，用于确认或拒绝写入类工具 |
| 参数防篡改 | 使用 `arguments_hash` 确认待执行参数没有被修改 |
| 防重复执行 | 已处理的 `confirmation_id` 不能再次执行 |

当前工具状态：

| 状态 | 含义 |
|---|---|
| `executed` | 工具正常执行 |
| `failed` | 工具参数错误或执行失败 |
| `rejected` | 工具不允许执行、用户拒绝或确认无效 |
| `empty_result` | 工具执行成功，但业务结果为空 |
| `pending_confirmation` | 写入类工具等待用户确认 |

写入类工具完整链路：

```text
用户请求保存复习任务
-> 模型返回 save_review_tasks tool_call
-> 后端校验工具名和参数
-> 发现该工具 requires_confirmation = true
-> 创建待确认操作快照
-> 返回 confirmation_id、arguments_hash、expires_at
-> 前端展示确认操作
-> 用户调用 POST /tools/confirm
-> 后端检查状态、过期时间、权限、arguments_hash 和参数 schema
-> 后端执行 save_review_tasks 或拒绝执行
```

确认请求示例：

```json
{
  "confirmation_id": "confirm_xxxxxxxx",
  "approved": true
}
```

确认成功返回示例：

```json
{
  "success": true,
  "message": "工具确认处理完成",
  "data": {
    "confirmation_id": "confirm_xxxxxxxx",
    "tool_name": "save_review_tasks",
    "permission": "write",
    "execution_status": "executed",
    "result": {
      "tool_name": "save_review_tasks",
      "title": "复习任务",
      "saved_count": 2
    }
  }
}
```

核心文件：

| 文件 | 职责 |
|---|---|
| `app/tools/study_tools.py` | 工具权限元信息、参数 schema、工具函数和统一执行入口 |
| `app/services/chat_service.py` | 执行 tool calls，区分状态，写入工具进入确认流程 |
| `app/data/tool_confirmation_store.py` | 保存待确认工具操作，生成 `confirmation_id` 和 `arguments_hash` |
| `app/schemas/tool_confirmation.py` | 定义工具确认接口的请求体和响应体 |
| `app/services/tool_confirmation_service.py` | 处理确认、拒绝、过期、防重复、参数防篡改和最终执行 |
| `app/routers/tools.py` | 提供 `POST /tools/confirm` 接口 |

工程意义：

1. 模型只有请求工具的权利，真正执行权仍然在后端。
2. 工具必须经过白名单、权限和参数校验。
3. 写入类工具必须先确认，不能被模型直接执行。
4. 确认后仍要二次校验，防止重复提交、过期执行或参数篡改。
5. `failed`、`rejected`、`empty_result` 分开表达，方便前端提示和后端排查。
6. 当前机制为后续 Agent、MCP、数据库、文件系统和外部 API 工具调用打安全基础。

面试表达：

```text
我在 Tool Calling 基础链路上继续补充了工具权限边界。后端会给每个工具定义 read、write、sensitive 等权限元信息，并通过白名单和 Pydantic schema 校验模型返回的 tool_call。只读工具可以在参数合法后直接执行；写入工具会先返回 pending_confirmation，让前端展示待确认操作。用户确认后，后端通过 confirmation_id 找回原操作，并用 arguments_hash 校验参数没有被改过，再检查状态、过期时间和参数 schema，最后才真正执行。工具结果会用 executed、failed、rejected、empty_result、pending_confirmation 等状态返回，避免把空结果、失败和拒绝混在一起。这套机制本质上是在给后续 Agent 的多步工具调用建立安全边界。
```
