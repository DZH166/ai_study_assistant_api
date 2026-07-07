# -*- coding: utf-8 -*-

from pydantic import BaseModel, Field


class ToolConfirmRequest(BaseModel):
    confirmation_id: str = Field(min_length=1, description="待确认工具操作编号")
    approved: bool = Field(default=True, description="用户是否同意执行该工具操作")


class ToolConfirmResponse(BaseModel):
    confirmation_id: str
    tool_name: str
    permission: str
    execution_status: str
    result: dict | None = None
    error_code: str | None = None
    error_message: str | None = None
