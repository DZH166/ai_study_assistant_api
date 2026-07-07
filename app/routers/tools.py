# -*- coding: utf-8 -*-

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.llm_client.llm_error_handler import LLMClientError
from app.schemas.tool_confirmation import ToolConfirmRequest
from app.services.tool_confirmation_service import confirm_tool_operation
from app.utils.response import error_response, success_response


router = APIRouter(prefix="/tools", tags=["tools"])


@router.post("/confirm")
def confirm_tool(request: ToolConfirmRequest):
    """
    确认并执行等待确认的工具操作。
    """
    try:
        result = confirm_tool_operation(request)
    except LLMClientError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(
                message=exc.message,
                code=exc.code,
                detail=exc.detail,
            ),
        )

    data = result.model_dump() if hasattr(result, "model_dump") else result.dict()
    return success_response(message="工具确认处理完成", data=data)
