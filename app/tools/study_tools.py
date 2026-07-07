# -*- coding: utf-8 -*-

from pydantic import BaseModel, Field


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


def execute_study_tool(tool_name: str, arguments: dict) -> dict:
    """
    根据模型提出的工具名和参数，执行对应的后端工具。

    模型只负责提出 tool_call，真正执行哪个函数由后端白名单决定。
    """
    if tool_name == "generate_tomorrow_plan":
        args = TomorrowPlanArgs(**arguments)
        return generate_tomorrow_plan(
            available_hours=args.available_hours,
            weak_points=args.weak_points,
        )
    if tool_name == "generate_review_tasks":
        args = ReviewTasksArgs(**arguments)
        return generate_review_tasks(
            weak_points=args.weak_points,
            task_count=args.task_count,
        )

    raise ValueError(f"未知工具：{tool_name}")
