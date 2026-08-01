# -*- coding: utf-8 -*-

from pydantic import BaseModel, Field


TOOL_PERMISSION_READ = "read"
TOOL_PERMISSION_WRITE = "write"
TOOL_PERMISSION_SENSITIVE = "sensitive"


STUDY_TOOL_METADATA = {
    "generate_tomorrow_plan": {
        "permission": TOOL_PERMISSION_READ,
        "requires_confirmation": False,
        "description": "根据学习时间和薄弱点生成学习计划，不修改系统状态。",
    },
    "generate_review_tasks": {
        "permission": TOOL_PERMISSION_READ,
        "requires_confirmation": False,
        "description": "根据薄弱点生成复习任务，不修改系统状态。",
    },
    "search_study_notes": {
        "permission": TOOL_PERMISSION_READ,
        "requires_confirmation": False,
        "description": "查询模拟学习笔记，只返回匹配结果，不修改系统状态。",
    },
    "search_knowledge_base": {
        "permission": TOOL_PERMISSION_READ,
        "requires_confirmation": False,
        "description": "从本地知识库检索相关学习资料，并返回可引用片段，不修改系统状态。",
    },
    "save_review_tasks": {
        "permission": TOOL_PERMISSION_WRITE,
        "requires_confirmation": True,
        "description": "保存复习任务，会修改系统状态，必须先得到用户确认。",
    },
}


def get_study_tool_metadata(tool_name: str) -> dict:
    """
    获取工具权限和风险元信息。
    """
    if tool_name not in STUDY_TOOL_METADATA:
        raise ValueError(f"未知工具：{tool_name}")
    return STUDY_TOOL_METADATA[tool_name]


class TomorrowPlanArgs(BaseModel):
    """
    generate_tomorrow_plan 工具的参数结构。

    Tool Calling 里，模型给出的参数不能直接信任，后端仍然要用 schema 校验。
    """
    available_hours: float = Field(gt=0, le=12, description="明天可用于学习的小时数")
    weak_points: list[str] = Field(default_factory=list, description="当前薄弱点")


class ReviewTasksArgs(BaseModel):
    """
    generate_review_tasks 工具的参数结构。
    """
    weak_points: list[str] = Field(min_length=1, description="需要复习的薄弱点")
    task_count: int = Field(default=3, ge=1, le=10, description="需要生成的复习任务数量")


class SearchStudyNotesArgs(BaseModel):
    """
    search_study_notes 工具的参数结构。
    """
    keyword: str = Field(min_length=1, description="要查询的学习笔记关键词")


class SearchKnowledgeBaseArgs(BaseModel):
    """
    search_knowledge_base 工具的参数结构。
    """
    question: str = Field(min_length=1, description="需要从知识库中检索的问题")
    top_k: int = Field(default=3, ge=1, le=10, description="最多返回多少条相关资料")
    min_score: float = Field(
        default=0.55,
        ge=-1.0,
        le=1.0,
        description="相似度阈值，低于该值的结果会被过滤",
    )


class SaveReviewTasksArgs(BaseModel):
    """
    save_review_tasks 工具的参数结构。
    """
    title: str = Field(min_length=1, description="本组复习任务标题")
    tasks: list[dict] = Field(min_length=1, description="准备保存的复习任务列表")


STUDY_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "generate_tomorrow_plan",
            "description": "根据明天可用学习时间和当前薄弱点，生成一份结构化学习计划。",
            "parameters": TomorrowPlanArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_review_tasks",
            "description": "根据当前薄弱点生成可执行的复习任务列表。",
            "parameters": ReviewTasksArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_study_notes",
            "description": "根据关键词查询已有学习笔记，可能返回空结果。",
            "parameters": SearchStudyNotesArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "从本地知识库检索相关学习资料，并返回可引用片段。",
            "parameters": SearchKnowledgeBaseArgs.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_review_tasks",
            "description": "保存复习任务。该工具会修改系统状态，必须先获得用户确认。",
            "parameters": SaveReviewTasksArgs.model_json_schema(),
        },
    },
]


MOCK_STUDY_NOTES = [
    {
        "title": "Tool Calling 基础",
        "content": "模型提出 tool_calls，后端校验工具名和参数，再执行白名单工具。",
    },
    {
        "title": "SSE 流式输出",
        "content": "SSE 使用 text/event-stream 和 event/data 格式，让前端逐步接收 chunk。",
    },
]


def generate_tomorrow_plan(available_hours: float, weak_points: list[str]) -> dict:
    """
    根据可用学习时间和薄弱点，生成明日学习计划。

    这是后端真正执行的工具函数，不是模型自己执行。
    """
    args = TomorrowPlanArgs(
        available_hours=available_hours,
        weak_points=weak_points,
    )

    focus_points = args.weak_points or ["复习当前模块核心链路"]
    review_minutes = min(60, int(args.available_hours * 60 * 0.25))
    coding_minutes = min(120, int(args.available_hours * 60 * 0.45))
    summary_minutes = max(20, int(args.available_hours * 60) - review_minutes - coding_minutes)

    return {
        "tool_name": "generate_tomorrow_plan",
        "available_hours": args.available_hours,
        "focus_points": focus_points,
        "plan": [
            {
                "stage": "复习回忆",
                "minutes": review_minutes,
                "task": "回忆上一模块的核心链路，并用自己的话复述。",
            },
            {
                "stage": "代码实操",
                "minutes": coding_minutes,
                "task": f"围绕薄弱点进行小改造：{', '.join(focus_points)}。",
            },
            {
                "stage": "总结验收",
                "minutes": summary_minutes,
                "task": "整理复习文档，完成费曼复述和面试表达。",
            },
        ],
    }


def generate_review_tasks(weak_points: list[str], task_count: int = 3) -> dict:
    """
    根据薄弱点生成复习任务。
    """
    args = ReviewTasksArgs(
        weak_points=weak_points,
        task_count=task_count,
    )
    tasks = []
    for index in range(args.task_count):
        weak_point = args.weak_points[index % len(args.weak_points)]
        tasks.append(
            {
                "task_id": index + 1,
                "weak_point": weak_point,
                "task": f"用自己的话解释 {weak_point}，再写一个最小例子验证理解。",
                "acceptance": "能说清概念、能指出使用场景、能完成一个小改造或小测试。",
            }
        )

    return {
        "tool_name": "generate_review_tasks",
        "weak_points": args.weak_points,
        "task_count": args.task_count,
        "tasks": tasks,
    }


def search_study_notes(keyword: str) -> dict:
    """
    查询模拟学习笔记。

    查询成功但没有命中时，返回空列表，用于区分 empty_result 和 failed。
    """
    args = SearchStudyNotesArgs(keyword=keyword)
    matches = [
        note
        for note in MOCK_STUDY_NOTES
        if args.keyword.lower() in note["title"].lower()
        or args.keyword.lower() in note["content"].lower()
    ]

    return {
        "tool_name": "search_study_notes",
        "keyword": args.keyword,
        "matches": matches,
    }


def search_knowledge_base(question: str, top_k: int = 3, min_score: float = 0.55) -> dict:
    """
    从本地知识库检索相关资料。

    这里只做检索，不直接生成最终回答；最终回答仍由模型基于工具结果组织。
    """
    from app.services.knowledge_service import search_knowledge

    args = SearchKnowledgeBaseArgs(
        question=question,
        top_k=top_k,
        min_score=min_score,
    )
    return search_knowledge(
        question=args.question,
        top_k=args.top_k,
        min_score=args.min_score,
    )


def save_review_tasks(title: str, tasks: list[dict]) -> dict:
    """
    模拟保存复习任务。

    该函数只返回模拟保存结果，通过 pending_confirmation 演示写入确认边界。
    """
    args = SaveReviewTasksArgs(title=title, tasks=tasks)
    return {
        "tool_name": "save_review_tasks",
        "title": args.title,
        "saved_count": len(args.tasks),
        "tasks": args.tasks,
    }


def validate_study_tool_arguments(tool_name: str, arguments: dict) -> BaseModel:
    """
    只校验工具参数，不执行工具。

    写入类工具需要先校验参数，再进入人工确认流程；确认后真正执行前仍要再次校验。
    """
    if tool_name == "generate_tomorrow_plan":
        return TomorrowPlanArgs(**arguments)
    if tool_name == "generate_review_tasks":
        return ReviewTasksArgs(**arguments)
    if tool_name == "search_study_notes":
        return SearchStudyNotesArgs(**arguments)
    if tool_name == "search_knowledge_base":
        return SearchKnowledgeBaseArgs(**arguments)
    if tool_name == "save_review_tasks":
        return SaveReviewTasksArgs(**arguments)

    raise ValueError(f"未知工具：{tool_name}")


def execute_study_tool(tool_name: str, arguments: dict) -> dict:
    """
    根据模型提出的工具名和参数，执行对应的后端工具。

    模型只负责提出 tool_call，真正执行哪个函数由后端白名单决定。
    """
    if tool_name == "generate_tomorrow_plan":
        args = validate_study_tool_arguments(tool_name, arguments)
        return generate_tomorrow_plan(
            available_hours=args.available_hours,
            weak_points=args.weak_points,
        )
    if tool_name == "generate_review_tasks":
        args = validate_study_tool_arguments(tool_name, arguments)
        return generate_review_tasks(
            weak_points=args.weak_points,
            task_count=args.task_count,
        )
    if tool_name == "search_study_notes":
        args = validate_study_tool_arguments(tool_name, arguments)
        return search_study_notes(keyword=args.keyword)
    if tool_name == "search_knowledge_base":
        args = validate_study_tool_arguments(tool_name, arguments)
        return search_knowledge_base(
            question=args.question,
            top_k=args.top_k,
            min_score=args.min_score,
        )
    if tool_name == "save_review_tasks":
        args = validate_study_tool_arguments(tool_name, arguments)
        return save_review_tasks(title=args.title, tasks=args.tasks)

    raise ValueError(f"未知工具：{tool_name}")
