# -*- coding: utf-8 -*-

import json
import time
from collections.abc import Iterator

from pydantic import ValidationError

from app.data.tool_confirmation_store import create_pending_tool_operation
from app.data.conversation_store import (
    ConversationNotFoundError,
    append_message,
    count_messages,
    count_rounds,
    create_conversation,
    get_recent_history,
)
from app.llm_client.client_factory import call_llm
from app.llm_client.llm_error_handler import LLMClientError
from app.prompts.chat_prompts import build_system_prompt
from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse, MessageItem
from app.services.memory_service import (
    MemorySummaryResult,
    build_summary_memory_message,
    refresh_summary_memory,
)
from app.tools.study_tools import (
    STUDY_TOOL_SCHEMAS,
    execute_study_tool,
    get_study_tool_metadata,
    validate_study_tool_arguments,
)


STREAM_CHUNK_SIZE = 12
STREAM_DELAY_SECONDS = 0.05
MAX_TOOL_CALLS_PER_REQUEST = 5


def convert_history_to_chat_messages(history: list[MessageItem]) -> list[ChatMessage]:
    """
    把后端存储的历史消息转换成大模型需要的 messages 格式。

    存储层只保存 user/assistant，system prompt 每次临时拼接。
    """
    return [
        ChatMessage(role=message.role, content=message.content)
        for message in history
    ]


def build_messages(
    request: ChatRequest,
    history: list[MessageItem],
    memory_summary_result: MemorySummaryResult,
) -> list[ChatMessage]:
    """
    把接口请求体转换成大模型需要的 messages。

    顺序非常重要：
    1. system：先给模型长期规则
    2. summary_memory：再给较早历史的压缩记忆
    3. history：再给最近几轮原文上下文
    4. user：最后放当前问题，让模型回答最新输入
    """
    system_prompt = build_system_prompt(request.current_prompt_scene())
    system_message = ChatMessage(role="system", content=system_prompt)
    summary_messages = (
        [build_summary_memory_message(memory_summary_result.summary_memory)]
        if memory_summary_result.summary_memory
        else []
    )
    history_messages = convert_history_to_chat_messages(history)
    user_message = ChatMessage(role="user", content=request.current_message())

    return [system_message] + summary_messages + history_messages + [user_message]


def prepare_conversation(request: ChatRequest) -> tuple[str, list[MessageItem]]:
    """
    准备会话编号和最近历史。

    第一次请求：创建 conversation_id，历史为空。
    后续请求：根据 conversation_id 读取最近 N 轮历史。
    """
    if request.conversation_id:
        try:
            history = get_recent_history(request.conversation_id)
        except ConversationNotFoundError as exc:
            raise LLMClientError(
                message="会话不存在，请重新开始一次对话",
                code="CONVERSATION_NOT_FOUND",
                status_code=404,
                detail=str(exc),
            ) from exc
        return request.conversation_id, history

    conversation = create_conversation(mode=request.mode)
    return conversation.conversation_id, []


def should_enable_study_tools(request: ChatRequest) -> bool:
    """
    判断本次请求是否需要开放学习工具菜单。

    当前使用关键词做轻量工具选择；
    工具继续增加时，可以拆到 services/tool_selector.py。
    """
    message = request.current_message()
    keywords = [
        "学习计划",
        "明天",
        "安排",
        "计划",
        "复习任务",
        "复习",
        "薄弱",
        "知识库",
        "资料",
        "文档",
        "FastAPI",
        "RAG",
        "检索",
        "引用",
        "来源",
        "Tool Calling",
        "分层",
        "摘要记忆",
    ]
    return any(keyword in message for keyword in keywords)


def combine_usage(first_usage: dict, second_usage: dict) -> dict:
    """
    合并两次模型调用的 usage。

    Tool Calling 常见流程会调用两次模型：
    1. 第一次让模型判断是否需要工具
    2. 第二次让模型基于工具结果生成最终回答
    """
    keys = set(first_usage) | set(second_usage)
    combined = {}
    for key in keys:
        first_value = first_usage.get(key, 0)
        second_value = second_usage.get(key, 0)
        combined[key] = first_value + second_value if isinstance(first_value, int) and isinstance(second_value, int) else second_value
    return combined


def execute_tool_calls(tool_calls: list[dict]) -> list[dict]:
    """
    执行模型提出的工具调用请求。

    这里是安全边界：模型只能提出请求，后端通过白名单和参数校验后才执行。
    """
    tool_results = []
    for tool_call in tool_calls:
        tool_name = tool_call.get("name")
        arguments = tool_call.get("arguments") or {}
        if not tool_name or not isinstance(arguments, dict):
            tool_results.append(
                {
                    "tool_call_id": tool_call.get("id"),
                    "tool_name": tool_name,
                    "permission": "unknown",
                    "requires_confirmation": False,
                    "execution_status": "failed",
                    "arguments": arguments,
                    "result": None,
                    "error_code": "TOOL_CALL_INVALID",
                    "error_message": "工具调用缺少合法的 name 或 arguments",
                }
            )
            continue

        try:
            metadata = get_study_tool_metadata(tool_name)
            validated_args = validate_study_tool_arguments(tool_name=tool_name, arguments=arguments)
            normalized_arguments = validated_args.model_dump()
            if metadata["requires_confirmation"]:
                pending_operation = create_pending_tool_operation(
                    tool_name=tool_name,
                    arguments=normalized_arguments,
                    permission=metadata["permission"],
                )
                tool_results.append(
                    {
                        "tool_call_id": tool_call.get("id"),
                        "tool_name": tool_name,
                        "permission": metadata["permission"],
                        "requires_confirmation": True,
                        "execution_status": "pending_confirmation",
                        "arguments": normalized_arguments,
                        "confirmation_id": pending_operation.confirmation_id,
                        "arguments_hash": pending_operation.arguments_hash,
                        "expires_at": pending_operation.expires_at,
                        "result": None,
                        "confirmation_message": "该工具会修改系统状态，需要用户确认后才能执行。",
                    }
                )
                continue

            result = execute_study_tool(tool_name=tool_name, arguments=normalized_arguments)
        except ValidationError as exc:
            metadata = get_study_tool_metadata(tool_name)
            tool_results.append(
                {
                    "tool_call_id": tool_call.get("id"),
                    "tool_name": tool_name,
                    "permission": metadata["permission"],
                    "requires_confirmation": metadata["requires_confirmation"],
                    "execution_status": "failed",
                    "arguments": arguments,
                    "result": None,
                    "error_code": "TOOL_ARGUMENT_INVALID",
                    "error_message": "工具参数不合法",
                    "error_detail": exc.errors(),
                }
            )
            continue
        except ValueError as exc:
            tool_results.append(
                {
                    "tool_call_id": tool_call.get("id"),
                    "tool_name": tool_name,
                    "permission": "unknown",
                    "requires_confirmation": False,
                    "execution_status": "rejected",
                    "arguments": arguments,
                    "result": None,
                    "error_code": "TOOL_NOT_ALLOWED",
                    "error_message": str(exc),
                }
            )
            continue

        if result.get("matches") == [] or result.get("status") == "no_context":
            execution_status = "empty_result"
        else:
            execution_status = "executed"
        tool_results.append(
            {
                "tool_call_id": tool_call.get("id"),
                "tool_name": tool_name,
                "permission": metadata["permission"],
                "requires_confirmation": metadata["requires_confirmation"],
                "execution_status": execution_status,
                "arguments": arguments,
                "result": result,
            }
        )

    return tool_results


def build_tool_result_message(tool_results: list[dict]) -> ChatMessage:
    """
    把工具执行结果回填给模型。

    当前使用普通 user 消息承载工具结果；
    后续接入供应商标准工具协议时，可以升级为 tool message。
    """
    return ChatMessage(
        role="user",
        content="TOOL_RESULTS_JSON:\n" + json.dumps(tool_results, ensure_ascii=False),
    )


def complete_answer_with_tools(
    messages: list[ChatMessage],
    first_llm_result: dict,
    temperature: float,
) -> tuple[dict, list[dict], list[ChatMessage]]:
    """
    如果模型提出 tool_calls，则执行工具，并再次调用模型生成最终回答。
    """
    tool_calls = first_llm_result.get("tool_calls") or []
    if not tool_calls:
        return first_llm_result, [], messages
    if len(tool_calls) > MAX_TOOL_CALLS_PER_REQUEST:
        raise LLMClientError(
            message=f"单次请求工具调用次数超过上限（最多 {MAX_TOOL_CALLS_PER_REQUEST} 次）",
            code="TOOL_CALLS_LIMIT_EXCEEDED",
            status_code=429,
            detail=f"模型请求了 {len(tool_calls)} 次工具调用，超过最大限制 {MAX_TOOL_CALLS_PER_REQUEST}",
        )

    try:
        tool_results = execute_tool_calls(tool_calls)
    except Exception as exc:
        raise LLMClientError(
            message="工具调用失败",
            code="TOOL_EXECUTION_FAILED",
            status_code=500,
            detail=str(exc),
        ) from exc

    tool_messages = [
        ChatMessage(
            role="assistant",
            content="模型请求调用工具：" + json.dumps(tool_calls, ensure_ascii=False),
        ),
        build_tool_result_message(tool_results),
    ]
    final_messages = messages + tool_messages
    final_llm_result = call_llm(messages=final_messages, temperature=temperature)
    final_llm_result["usage"] = combine_usage(
        first_llm_result.get("usage", {}),
        final_llm_result.get("usage", {}),
    )

    return final_llm_result, tool_results, final_messages


def chat_with_ai(request: ChatRequest) -> ChatResponse:
    """
    聊天业务主流程。

    service 层像导演：它不接 HTTP，不直接关心前端；
    它负责组织 messages、调用模型客户端、整理最终业务结果。
    """
    try:
        current_message = request.current_message()
    except ValueError as exc:
        raise LLMClientError(
            message="用户消息不能为空",
            code="CHAT_MESSAGE_REQUIRED",
            status_code=422,
            detail=str(exc),
        ) from exc

    conversation_id, history = prepare_conversation(request)
    memory_summary_result = refresh_summary_memory(conversation_id)
    messages = build_messages(
        request=request,
        history=history,
        memory_summary_result=memory_summary_result,
    )
    tools = STUDY_TOOL_SCHEMAS if should_enable_study_tools(request) else None
    first_llm_result = call_llm(
        messages=messages,
        temperature=request.temperature,
        tools=tools,
    )
    llm_result, tool_results, final_messages = complete_answer_with_tools(
        messages=messages,
        first_llm_result=first_llm_result,
        temperature=request.temperature,
    )

    append_message(conversation_id, role="user", content=current_message)
    append_message(conversation_id, role="assistant", content=llm_result["answer"])

    return ChatResponse(
        answer=llm_result["answer"],
        conversation_id=conversation_id,
        model=llm_result["model"],
        usage=llm_result["usage"],
        messages_count=len(final_messages),
        current_prompt_scene=request.current_prompt_scene(),
        history_rounds=count_rounds(conversation_id),
        stored_messages_count=count_messages(conversation_id),
        memory_summary=memory_summary_result.summary_memory,
        memory_summary_used=memory_summary_result.used,
        memory_summary_updated=memory_summary_result.updated,
        memory_summary_failed=memory_summary_result.failed,
        memory_summary_error=memory_summary_result.error,
        tool_used=bool(tool_results),
        tool_calls_count=len(tool_results),
        tool_results=tool_results,
        fallback_used=llm_result.get("fallback_used", False),
        fallback_reason=llm_result.get("fallback_reason"),
    )


def split_text_for_stream(text: str, chunk_size: int = STREAM_CHUNK_SIZE) -> Iterator[str]:
    """
    把完整文本切成多个小片段，用于模拟流式输出。

    当前实现应用层 SSE 事件链路；
    后续接入真实 streaming SDK 时，可以替换成供应商返回的 token 流。
    """
    for start in range(0, len(text), chunk_size):
        yield text[start:start + chunk_size]


def stream_chat_events(request: ChatRequest) -> Iterator[dict]:
    """
    生成聊天流式事件。

    事件不是最终 HTTP 文本，router 层会把这些 dict 包装成 SSE 格式。
    """
    try:
        current_message = request.current_message()
        current_prompt_scene = request.current_prompt_scene()
        conversation_id, history = prepare_conversation(request)
        memory_summary_result = refresh_summary_memory(conversation_id)
        messages = build_messages(
            request=request,
            history=history,
            memory_summary_result=memory_summary_result,
        )

        yield {
            "event": "start",
            "data": {
                "conversation_id": conversation_id,
                "current_prompt_scene": current_prompt_scene,
                "messages_count": len(messages),
                "memory_summary_used": memory_summary_result.used,
            },
        }

        llm_result = call_llm(messages=messages, temperature=request.temperature)

        yield {
            "event": "metadata",
            "data": {
                "conversation_id": conversation_id,
                "model": llm_result["model"],
                "usage": llm_result["usage"],
                "fallback_used": llm_result.get("fallback_used", False),
                "fallback_reason": llm_result.get("fallback_reason"),
            },
        }

        for chunk in split_text_for_stream(llm_result["answer"]):
            yield {
                "event": "chunk",
                "data": {"content": chunk},
            }
            time.sleep(STREAM_DELAY_SECONDS)

        append_message(conversation_id, role="user", content=current_message)
        append_message(conversation_id, role="assistant", content=llm_result["answer"])

        yield {
            "event": "done",
            "data": {
                "conversation_id": conversation_id,
                "history_rounds": count_rounds(conversation_id),
                "stored_messages_count": count_messages(conversation_id),
                "memory_summary": memory_summary_result.summary_memory,
                "memory_summary_updated": memory_summary_result.updated,
                "memory_summary_failed": memory_summary_result.failed,
                "memory_summary_error": memory_summary_result.error,
            },
        }
    except LLMClientError as exc:
        yield {
            "event": "error",
            "data": {
                "message": exc.message,
                "code": exc.code,
                "status_code": exc.status_code,
                "detail": exc.detail,
            },
        }
    except ValueError as exc:
        yield {
            "event": "error",
            "data": {
                "message": "用户消息不能为空",
                "code": "CHAT_MESSAGE_REQUIRED",
                "status_code": 422,
                "detail": str(exc),
            },
        }
