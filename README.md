# AI 学习陪跑助手 v1

一个面向学习场景的 AI 应用后端项目。它不是把问题直接转发给大模型的单次调用脚本，而是把聊天、结构化输出、多轮记忆、流式响应和工具调用封装成可被前端稳定调用的 FastAPI 服务。

## 项目定位

项目围绕“学习陪跑”这个具体场景，提供从用户请求到模型结果返回的完整后端链路：

```text
前端 / API Client
-> router 接收 HTTP 请求
-> schema 校验请求体
-> service 编排对话、记忆和工具流程
-> llm_client 调用 mock 或真实模型
-> 统一响应返回给调用方
```

项目重点是 AI 应用工程能力：模型输出不可信、上下文会增长、工具不能被模型随意执行、前端需要稳定的响应格式。这些问题都在项目中有对应的处理。

## 核心能力

| 能力 | 说明 |
|---|---|
| 多场景聊天 | `POST /chat` 支持学习讲解、面试训练、学习总结三种 Prompt 场景。 |
| 结构化提取 | `POST /extract/study-note` 把学习笔记转成固定 JSON，包含知识点、薄弱点、复习建议和题目。 |
| 输出校验与修复 | 模型输出先解析、再用 Pydantic 校验；格式不合格时允许一次有限修复。 |
| 多轮会话与摘要记忆 | 前端通过 `conversation_id` 继续会话；较早历史压缩为摘要，最近三轮保留原文。 |
| JSON 本地持久化 | 会话保存到本地 JSON 文件，服务重启后可按会话编号恢复。 |
| SSE 流式输出 | `POST /chat/stream` 通过 `text/event-stream` 分段返回回答。 |
| Tool Calling | 模型可请求学习计划、复习任务、笔记查询等后端工具，再依据工具结果组织回答。 |
| 工具权限边界 | 只读工具可直接执行；写入工具必须先生成待确认操作，再由用户调用确认接口。 |
| 模型供应商适配 | 支持 mock 与 OpenAI-compatible 模型切换；配置与供应商差异收敛在适配层。 |
| 前端 Demo | `web_demo/index.html` 支持普通聊天和流式聊天的本地联调。 |

## 演示路径

面试或本地验收时，建议按这条顺序展示：

```text
1. GET /health 验证服务已启动
2. POST /chat 普通聊天
3. POST /extract/study-note 结构化提取
4. POST /chat/stream SSE 流式输出
5. POST /chat 触发工具调用
6. POST /tools/confirm 确认写入类工具
```

## 快速开始

### 1. 环境要求

- Python 3.10 或更高版本
- Git（用于克隆和提交项目，若已下载源码可跳过）

### 2. 获取并进入项目

```powershell
git clone https://github.com/DZH166/ai_study_assistant_api.git
cd ai_study_assistant_api
```

### 3. 创建虚拟环境并安装依赖

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

如果 PowerShell 阻止激活脚本，可以只在当前终端执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 4. 准备本地配置

首次运行时，从配置模板创建本地配置：

```powershell
Copy-Item .env.example .env
```

默认的 `.env.example` 使用 mock 模型，不需要 API Key，也能跑通全部接口与前端演示。

> 不要提交 `.env`，也不要把真实 API Key 写进 README、代码或请求示例。项目只允许提交 `.env.example`。

### 5. 启动后端

```powershell
python -m uvicorn app.main:app --reload
```

看到类似 `Uvicorn running on http://127.0.0.1:8000` 表示服务已启动。

### 6. 验证服务

先访问健康检查，确认后端进程和路由正常：

- [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

`/health` 正常但聊天失败，说明 FastAPI 服务本身已经启动，应继续排查模型配置、请求体或模型服务，而不是从头检查端口。

### 7. 打开前端 Demo

启动后端后，在浏览器直接打开：

```text
web_demo/index.html
```

页面默认请求 `http://127.0.0.1:8000`，支持普通聊天和流式聊天。

## 配置说明

项目通过 `.env` 读取配置，下面是字段含义：

| 配置 | 用途 |
|---|---|
| `APP_ENV` | 当前环境，例如 `dev` 或 `prod`。 |
| `USE_MOCK_LLM` | 是否使用 mock 模型。学习和演示阶段推荐 `true`。 |
| `ENABLE_MOCK_FALLBACK` | 开发环境下，部分可恢复的真实模型错误是否临时降级到 mock。 |
| `LLM_PROVIDER` | 模型供应商标识，例如 `mock`、`deepseek`。 |
| `LLM_API_KEY` | 模型 API Key，只保存在本机 `.env` 或部署环境变量。 |
| `LLM_BASE_URL` | OpenAI-compatible 模型服务地址。 |
| `LLM_MODEL_NAME` | 要调用的具体模型名称。 |
| `LLM_TIMEOUT` | 请求模型服务的最长等待时间，单位为秒。 |

切换为真实 OpenAI-compatible 模型时，在本机 `.env` 中配置类似内容：

```text
USE_MOCK_LLM=false
ENABLE_MOCK_FALLBACK=false
LLM_PROVIDER=deepseek
LLM_API_KEY=your-real-api-key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL_NAME=deepseek-chat
LLM_TIMEOUT=30
```

真实模型的模型名、服务地址和鉴权方式以供应商官方文档为准。

## 接口概览

| 方法 | 路径 | 作用 |
|---|---|---|
| `GET` | `/` | 返回项目入口信息、接口地址和安全配置摘要。 |
| `GET` | `/health` | 健康检查，确认服务已启动。 |
| `POST` | `/chat` | 一次性返回 JSON 的普通聊天接口。 |
| `POST` | `/chat/stream` | 以 SSE 事件持续返回聊天内容。 |
| `POST` | `/extract/study-note` | 从学习笔记中提取稳定的结构化数据。 |
| `POST` | `/tools/confirm` | 确认或拒绝一项等待确认的写入类工具操作。 |

接口字段的实时定义以 FastAPI 自动生成的 [Swagger UI](http://127.0.0.1:8000/docs) 为准；典型请求、响应、错误码和调用顺序见 [接口文档](docs/接口文档.md)。

## 架构概览

```mermaid
flowchart TD
    A["Frontend Demo / API Client"] --> B["routers"]
    B --> C["schemas"]
    B --> D["services"]
    D --> E["prompts"]
    D --> F["memory service"]
    D --> G["tools"]
    D --> H["llm_client"]
    D --> I["data / storage"]
    H --> J["Mock LLM or OpenAI-compatible API"]
```

| 目录 | 主要职责 |
|---|---|
| `app/routers` | HTTP 入口：接收请求、调用 service、返回 HTTP 响应或 SSE 响应。 |
| `app/schemas` | Pydantic 数据模型：校验请求、定义响应和工具参数结构。 |
| `app/services` | 业务编排：组装 messages、管理会话记忆、处理 Tool Calling。 |
| `app/prompts` | Prompt 模板：管理不同场景的 system prompt 和结构化/修复 prompt。 |
| `app/llm_client` | 模型调用与供应商适配：mock/真实模型切换、错误映射、usage 提取。 |
| `app/tools` | 工具 Schema、白名单、参数校验、权限元信息和具体工具函数。 |
| `app/data`、`app/storage` | 会话和待确认工具操作的存取与 JSON 本地持久化。 |
| `app/utils` | 通用能力，例如统一响应包装和模型输出解析。 |

完整调用链、分层边界和修改影响说明见 [架构设计说明](docs/架构设计说明.md)。

## 目录结构

```text
app/
  main.py                     FastAPI 应用入口
  core/config.py              .env 与运行配置
  routers/                    HTTP 与 SSE 接口
  schemas/                    请求、响应与工具参数模型
  services/                   聊天、记忆、结构化提取、工具确认流程
  prompts/                    Prompt 模板
  llm_client/                 mock/真实模型调用、供应商适配与错误处理
  tools/                      学习工具、权限和参数校验
  data/                       会话和待确认操作的数据访问
  storage/                    本地 JSON 持久化目录
  utils/                      统一响应、输出解析等通用能力
docs/                         接口、架构、演进和面试材料
web_demo/index.html           原生 HTML/CSS/JavaScript 前端演示页
.env.example                  可提交的配置模板
requirements.txt              Python 依赖
```

## 文档导航

- [接口文档](docs/接口文档.md)：接口请求、响应、SSE 事件和错误处理。
- [架构设计说明](docs/架构设计说明.md)：分层职责、核心流程、会话记忆和工具安全边界。
- [项目学习演进记录](docs/项目学习演进记录.md)：从最小聊天接口到 Tool Calling 的演进过程和设计取舍。
- [项目包装与面试稿](docs/AI学习陪跑助手v1_项目包装与面试稿.md)：简历表达、面试答辩脚本和高频问题。

## 当前版本边界

1. 会话目前用 JSON 文件持久化，适合学习和演示；生产环境建议换成数据库或 Redis。
2. SSE 链路已完整跑通；mock 模式下先模拟分段输出，真实模型 token streaming 可在 `llm_client` 层继续升级。
3. Tool Calling 已有白名单、参数校验、调用上限和写入确认；更复杂的 Agent 规划、长期记忆和 RAG 检索留在后续版本。
4. 当前 CORS 为本地 Demo 开发便利而放开；生产环境必须改为明确的前端域名白名单。

## 安全约束

- API Key 只能放在 `.env` 或部署平台的环境变量中。
- `/health` 和 `/` 只返回脱敏后的安全配置摘要，不返回真实密钥。
- 模型只能请求工具；是否允许执行、是否需要用户确认，始终由后端决定。
- 供应商原始错误会被映射为统一响应，避免把内部细节直接暴露给前端。
