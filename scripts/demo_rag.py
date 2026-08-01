# -*- coding: utf-8 -*-

"""不启动 HTTP 服务时，直接验证知识库检索与问答链路。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 演示默认走 mock 模型，避免依赖真实 API Key。
os.environ.setdefault("USE_MOCK_LLM", "true")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("LLM_MODEL_NAME", "mock-chat-model")

from app.services.knowledge_service import answer_from_knowledge, search_knowledge


def main() -> None:
    questions = [
        "FastAPI 项目应该如何启动？",
        "RAG 没有检索到相关资料时应该怎么做？",
        "Tool Calling 的安全边界是什么？",
        "怎么做红烧肉？",
    ]

    print("=== 仅检索 ===")
    for question in questions:
        result = search_knowledge(question)
        print(f"\nQ: {question}")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n=== 检索 + 生成 ===")
    for question in questions:
        result = answer_from_knowledge(question)
        print(f"\nQ: {question}")
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
