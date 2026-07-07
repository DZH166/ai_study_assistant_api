# -*- coding: utf-8 -*-

from datetime import datetime

from pydantic import ValidationError

from app.data.tool_confirmation_store import (
    build_arguments_hash,
    get_pending_tool_operation,
    mark_pending_tool_operation_status,
)
from app.llm_client.llm_error_handler import LLMClientError
from app.schemas.tool_confirmation import ToolConfirmRequest, ToolConfirmResponse
from app.tools.study_tools import execute_study_tool, get_study_tool_metadata, validate_study_tool_arguments


def confirm_tool_operation(request: ToolConfirmRequest) -> ToolConfirmResponse:
    """
    确认并执行一个等待确认的工具操作。

    用户确认后仍要再次校验：工具名、参数 hash、参数 schema、过期时间和状态。
    """
    operation = get_pending_tool_operation(request.confirmation_id)
    if not operation:
        raise LLMClientError(
            message="待确认工具操作不存在",
            code="TOOL_CONFIRMATION_NOT_FOUND",
            status_code=404,
            detail=f"confirmation_id={request.confirmation_id}",
        )

    if not request.approved:
        mark_pending_tool_operation_status(request.confirmation_id, "rejected")
        return ToolConfirmResponse(
            confirmation_id=operation.confirmation_id,
            tool_name=operation.tool_name,
            permission=operation.permission,
            execution_status="rejected",
            error_code="TOOL_CONFIRMATION_REJECTED",
            error_message="用户拒绝执行该工具操作",
        )

    if operation.status != "pending":
        raise LLMClientError(
            message="该工具操作已处理，不能重复执行",
            code="TOOL_CONFIRMATION_ALREADY_USED",
            status_code=409,
            detail=f"status={operation.status}",
        )

    if datetime.now() > datetime.fromisoformat(operation.expires_at):
        mark_pending_tool_operation_status(request.confirmation_id, "expired")
        raise LLMClientError(
            message="待确认工具操作已过期",
            code="TOOL_CONFIRMATION_EXPIRED",
            status_code=409,
            detail=f"expires_at={operation.expires_at}",
        )

    metadata = get_study_tool_metadata(operation.tool_name)
    if not metadata["requires_confirmation"]:
        raise LLMClientError(
            message="该工具不需要确认流程",
            code="TOOL_CONFIRMATION_NOT_REQUIRED",
            status_code=400,
            detail=operation.tool_name,
        )

    current_hash = build_arguments_hash(operation.arguments)
    if current_hash != operation.arguments_hash:
        mark_pending_tool_operation_status(request.confirmation_id, "rejected")
        raise LLMClientError(
            message="工具参数校验失败，疑似被篡改",
            code="TOOL_ARGUMENTS_CHANGED",
            status_code=409,
            detail=operation.tool_name,
        )

    try:
        validate_study_tool_arguments(operation.tool_name, operation.arguments)
        result = execute_study_tool(operation.tool_name, operation.arguments)
    except ValidationError as exc:
        mark_pending_tool_operation_status(request.confirmation_id, "failed")
        raise LLMClientError(
            message="确认后工具参数再次校验失败",
            code="TOOL_ARGUMENT_INVALID_AFTER_CONFIRMATION",
            status_code=400,
            detail=str(exc.errors()),
        ) from exc

    mark_pending_tool_operation_status(request.confirmation_id, "executed")
    return ToolConfirmResponse(
        confirmation_id=operation.confirmation_id,
        tool_name=operation.tool_name,
        permission=operation.permission,
        execution_status="executed",
        result=result,
    )
