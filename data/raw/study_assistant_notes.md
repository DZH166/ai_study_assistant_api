# 溯知工程笔记

## 分层架构

溯知采用 router / schema / service / llm_client / tools / rag / data 分层。router 负责 HTTP 入口，schema 负责请求与响应校验，service 负责业务编排，llm_client 负责 mock 与真实模型切换，tools 负责工具白名单和参数校验，rag 负责文档解析、切块、索引、检索与评估，data 负责会话持久化。

## Tool Calling 安全边界

Tool Calling 的正确边界是：模型只能提出 tool_calls，后端通过工具白名单、参数校验和权限元信息决定是否执行。只读工具可以直接执行，写入类工具需要 pending_confirmation 和二次确认。

## 摘要记忆

当会话历史变长时，系统会把较早消息压缩为 summary_memory，只把摘要和最近几轮原文一起发给模型。这样可以控制上下文长度，同时保留关键学习进度。
