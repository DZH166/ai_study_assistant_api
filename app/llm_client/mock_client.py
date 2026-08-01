# -*- coding: utf-8 -*-

import json
import re

from app.schemas.chat import ChatMessage


def build_mock_study_note_extract_answer(latest_user_message: str) -> str:
    """
    为学习笔记提取场景返回稳定 JSON。

    mock 的目标不是假装模型很聪明，而是让后端链路可以在没有真实 API Key 时跑通：
    Prompt -> LLM -> JSON 解析 -> Pydantic 校验 -> 统一响应。
    """
    result = {
        "core_concepts": [
            "结构化输出可以把模型生成的文本转换成后端可处理的数据",
            "Prompt 负责约束模型输出格式，Pydantic 负责校验输出结构",
            "学习笔记提取接口需要经过请求、模型、解析、校验和响应几个步骤",
        ],
        "weak_points": [
            "容易把普通文本回答和结构化 JSON 输出混在一起",
            "容易默认相信模型一定会输出合法 JSON",
        ],
        "review_suggestions": [
            "复习 JSON 字符串、Python dict 和 Pydantic 模型之间的关系",
            "画出 /extract/study-note 的完整调用链路",
        ],
        "quiz_questions": [
            {
                "question": "为什么 AI 应用不能只返回普通文本？",
                "reference_answer": "普通文本适合人看，但不稳定，后端难以继续解析、存储和统计。",
            },
            {
                "question": "Pydantic 在结构化输出里负责什么？",
                "reference_answer": "负责校验模型输出字段是否存在、类型是否符合预期。",
            },
        ],
        "interview_questions": [
            {
                "question": "你如何保证大模型输出能被后端稳定处理？",
                "answer_hint": "通过 Prompt 约束输出格式，再用 JSON 解析和 Pydantic 校验做兜底。",
            }
        ],
    }
    return json.dumps(result, ensure_ascii=False)


def build_mock_repair_answer(latest_user_message: str) -> str:
    """
    为 repair 场景返回合法 JSON。

    真实模型会根据坏输出和错误原因修复；mock 只需要模拟“修复后可通过校验”的结果。
    """
    result = {
        "core_concepts": [
            "模型输出修复用于处理结构化输出不稳定问题",
            "解析失败和校验失败需要被后端区分和兜底",
        ],
        "weak_points": [
            "容易把 repair 理解成重新生成业务答案",
        ],
        "review_suggestions": [
            "记住 repair 的目标是修格式，不是重新自由总结",
        ],
        "quiz_questions": [
            {
                "question": "为什么结构化输出失败后不能直接返回原始结果？",
                "reference_answer": "因为原始结果不稳定，前端和后端都难以继续处理。",
            }
        ],
        "interview_questions": [
            {
                "question": "你如何处理大模型没有按 JSON 格式返回的情况？",
                "answer_hint": "先解析和校验，失败后用 repair prompt 有限重试，仍失败则返回统一错误。",
            }
        ],
    }
    return json.dumps(result, ensure_ascii=False)


def build_mock_memory_summary_answer(latest_user_message: str) -> str:
    """
    为会话记忆压缩场景返回稳定摘要。

    mock 不负责真正理解全部历史，只负责让摘要压缩链路可测试。
    """
    return (
        "用户正在学习 AI 应用开发，当前主线是把聊天接口升级成具备上下文能力的学习助手。"
        "此前已讨论过 router/schema/service/llm_client 分层、messages 组装、多轮对话和 conversation_id。"
        "用户容易在代码阅读时把数据结构、业务流程和模型适配层联系不起来，后续回答应继续强调执行链路、职责边界和工程化原因。"
        f"本次压缩依据：{latest_user_message[:120]}"
    )


def _extract_available_hours(text: str) -> float:
    """
    从用户文本中提取学习时长。

    mock 只做教学演示，不追求覆盖所有中文表达。
    """
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:小时|h|H)", text)
    if not match:
        return 3
    return float(match.group(1))


def _extract_weak_points(text: str) -> list[str]:
    weak_points = []
    known_points = ["Tool Calling", "tool calling", "代码阅读", "SSE", "RAG", "Agent", "Prompt", "FastAPI"]

    for point in known_points:
        if point in text:
            weak_points.append(point)

    return weak_points or ["当前模块核心链路"]


def build_mock_rag_answer(latest_user_message: str) -> str:
    """为知识库问答返回可检查的确定性模拟回答。"""
    context_marker = "参考资料：\n"
    context = latest_user_message.partition(context_marker)[2].strip()
    if not context:
        return "知识库资料不足，无法生成基于资料的回答。"

    first_source = context.split("[资料 2]", 1)[0].strip()
    title_match = re.search(r"文档：(.+)", first_source)
    section_match = re.search(r"章节：(.+)", first_source)
    content = first_source.partition("内容：")[2].strip()
    excerpt = content.replace("\n", " ")[:260]
    title = title_match.group(1).strip() if title_match else "未知文档"
    section = section_match.group(1).strip() if section_match else "未知章节"
    return f"根据知识库资料：{excerpt}\n依据：《{title}》/{section}。"


def build_mock_tool_call(latest_user_message: str, tools: list[dict] | None) -> list[dict]:
    """
    模拟模型提出工具调用请求。

    真实模型会根据 tools schema 自己决定是否返回 tool_calls；
    mock 通过关键词模拟这个过程，方便我们先跑通后端链路。
    """
    if not tools:
        return []

    wants_save_review_tasks = "保存" in latest_user_message and "复习任务" in latest_user_message
    if wants_save_review_tasks:
        weak_points = _extract_weak_points(latest_user_message)
        return [
            {
                "id": "mock_tool_call_1",
                "name": "save_review_tasks",
                "arguments": {
                    "title": "复习任务",
                    "tasks": [
                        {
                            "weak_point": point,
                            "task": f"复习 {point} 并完成一个小例子。",
                        }
                        for point in weak_points
                    ],
                },
            }
        ]

    wants_knowledge = any(
        keyword in latest_user_message
        for keyword in [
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
            "如何启动",
            "怎么启动",
            "启动命令",
        ]
    )
    if wants_knowledge:
        return [
            {
                "id": "mock_tool_call_1",
                "name": "search_knowledge_base",
                "arguments": {
                    "question": latest_user_message,
                    "top_k": 3,
                    "min_score": 0.55,
                },
            }
        ]

    wants_review_tasks = any(keyword in latest_user_message for keyword in ["复习任务", "薄弱", "复习"])
    if wants_review_tasks:
        return [
            {
                "id": "mock_tool_call_1",
                "name": "generate_review_tasks",
                "arguments": {
                    "weak_points": _extract_weak_points(latest_user_message),
                    "task_count": 3,
                },
            }
        ]

    wants_plan = any(keyword in latest_user_message for keyword in ["学习计划", "明天", "安排", "计划"])
    if not wants_plan:
        return []

    return [
        {
            "id": "mock_tool_call_1",
            "name": "generate_tomorrow_plan",
            "arguments": {
                "available_hours": _extract_available_hours(latest_user_message),
                "weak_points": _extract_weak_points(latest_user_message),
            },
        }
    ]


def build_mock_tool_final_answer(latest_user_message: str) -> str:
    """
    根据工具结果生成最终回答。

    这里模拟“工具结果回填给模型后，模型再组织自然语言答案”的过程。
    """
    marker = "TOOL_RESULTS_JSON:"
    if marker not in latest_user_message:
        return f"这是 mock 模型回答：{latest_user_message}"

    raw_json = latest_user_message.split(marker, 1)[1].strip()
    try:
        tool_results = json.loads(raw_json)
    except json.JSONDecodeError:
        return "工具结果解析失败，请检查后端 tool result 回填格式。"

    if not tool_results:
        return "没有可用的工具结果，暂时无法生成学习计划。"

    first_tool_result = tool_results[0]
    status = first_tool_result.get("execution_status")
    if status == "pending_confirmation":
        return (
            "这个操作需要你确认后才能执行："
            f"{first_tool_result.get('confirmation_message')} "
            f"工具：{first_tool_result.get('tool_name')}，"
            f"权限等级：{first_tool_result.get('permission')}。"
        )
    if status == "failed":
        return f"工具调用失败：{first_tool_result.get('error_message')}"
    if status == "rejected":
        return f"工具调用被拒绝：{first_tool_result.get('error_message')}"
    if status == "empty_result":
        result = first_tool_result.get("result") or {}
        if result.get("tool_name") == "search_knowledge_base":
            return "我已经查询了本地知识库，但没有找到足够相关的资料，因此不能凭空猜测答案。"
        return "工具已成功执行，但没有查询到匹配数据。"

    result = tool_results[0]["result"]
    if result["tool_name"] == "search_knowledge_base":
        matches = result.get("matches") or []
        if not matches:
            return "我已经查询了本地知识库，但没有找到足够相关的资料。"

        lines = [
            f"我根据知识库检索到 {result.get('retrieved_count', len(matches))} 条相关资料。",
            "回答依据如下：",
        ]
        for index, item in enumerate(matches, start=1):
            lines.append(
                f"{index}. 《{item.get('title', '未知文档')}》/"
                f"{item.get('section', '未知章节')} "
                f"(score={item.get('final_score', 0)}): {item.get('snippet', '')}"
            )
        lines.append("请优先依据以上资料理解问题，不要脱离知识库补充外部事实。")
        return "\n".join(lines)

    if result["tool_name"] == "generate_review_tasks":
        task_lines = [
            f"已根据薄弱点生成 {result['task_count']} 个复习任务。",
            f"薄弱点：{', '.join(result['weak_points'])}。",
            "复习任务：",
        ]
        for item in result["tasks"]:
            task_lines.append(
                f"- 任务 {item['task_id']}：{item['task']} 验收标准：{item['acceptance']}"
            )
        return "\n".join(task_lines)

    if result["tool_name"] == "generate_tomorrow_plan":
        plan_lines = [
            f"明天可用学习时间：{result['available_hours']} 小时。",
            f"重点薄弱点：{', '.join(result['focus_points'])}。",
            "建议安排：",
        ]
        for item in result["plan"]:
            plan_lines.append(f"- {item['stage']}：{item['minutes']} 分钟，{item['task']}")
        return "\n".join(plan_lines)

    return f"工具 {result.get('tool_name')} 已执行完成。"


def call_mock_llm(
    messages: list[ChatMessage],
    temperature: float,
    model_name: str,
    tools: list[dict] | None = None,
) -> dict:
    """
    模拟大模型调用。

    现在先不用真实 API，是为了专注理解 /chat 的工程链路：
    router -> schema -> service -> llm_client -> response。
    等链路稳定后，只需要替换这个 client，就可以接入真实模型。

    model_name 来自 .env 配置，而不是写死在函数里。
    """
    latest_user_message = messages[-1].content
    system_prompt = messages[0].content if messages else ""

    tool_calls = build_mock_tool_call(latest_user_message, tools)
    if tool_calls:
        answer = ""
    elif latest_user_message.startswith("TOOL_RESULTS_JSON:"):
        answer = build_mock_tool_final_answer(latest_user_message)
    elif "JSON 输出修复器" in system_prompt:
        answer = build_mock_repair_answer(latest_user_message)
    elif "MEMORY_SUMMARIZER" in system_prompt:
        answer = build_mock_memory_summary_answer(latest_user_message)
    elif "STUDY_NOTE_EXTRACTOR" in system_prompt:
        answer = build_mock_study_note_extract_answer(latest_user_message)
    elif "知识库问答模块" in system_prompt:
        answer = build_mock_rag_answer(latest_user_message)
    else:
        answer = (
            "这是 mock 模型回答：我已经收到你的问题："
            f"{latest_user_message}。当前 temperature={temperature}。"
        )

    result = {
        "answer": answer,
        "model": model_name,
        "usage": {
            "prompt_tokens": len(str(messages)),
            "completion_tokens": len(answer),
            "total_tokens": len(str(messages)) + len(answer),
        },
    }
    if tool_calls:
        result["tool_calls"] = tool_calls

    return result
