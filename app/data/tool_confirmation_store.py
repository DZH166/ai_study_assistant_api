# -*- coding: utf-8 -*-

import hashlib
import json
from datetime import datetime, timedelta
from uuid import uuid4

from pydantic import BaseModel, Field


class PendingToolOperation(BaseModel):
    """
    等待用户确认的工具操作快照。

    Module29 先用内存保存，后续可以替换成数据库或 Redis。
    """
    confirmation_id: str
    tool_name: str
    arguments: dict
    arguments_hash: str
    permission: str
    status: str = Field(default="pending")
    created_at: str
    expires_at: str


_PENDING_TOOL_OPERATIONS: dict[str, PendingToolOperation] = {}


def build_arguments_hash(arguments: dict) -> str:
    """
    给工具参数生成稳定 hash，用于确认后再次校验参数是否被篡改。
    """
    raw = json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def create_pending_tool_operation(
    tool_name: str,
    arguments: dict,
    permission: str,
    ttl_minutes: int = 10,
) -> PendingToolOperation:
    now = datetime.now()
    operation = PendingToolOperation(
        confirmation_id=f"confirm_{uuid4().hex[:8]}",
        tool_name=tool_name,
        arguments=arguments,
        arguments_hash=build_arguments_hash(arguments),
        permission=permission,
        created_at=now.isoformat(timespec="seconds"),
        expires_at=(now + timedelta(minutes=ttl_minutes)).isoformat(timespec="seconds"),
    )
    _PENDING_TOOL_OPERATIONS[operation.confirmation_id] = operation
    return operation


def get_pending_tool_operation(confirmation_id: str) -> PendingToolOperation | None:
    return _PENDING_TOOL_OPERATIONS.get(confirmation_id)


def mark_pending_tool_operation_status(confirmation_id: str, status: str) -> PendingToolOperation | None:
    operation = get_pending_tool_operation(confirmation_id)
    if not operation:
        return None

    operation.status = status
    _PENDING_TOOL_OPERATIONS[confirmation_id] = operation
    return operation
