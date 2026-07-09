# -*- coding: utf-8 -*-

from dataclasses import dataclass


@dataclass
class ProviderAdapter:
    """
    供应商适配器。
    不同供应商对 tool_choice、streaming、headers 的支持不一样，
    这个类负责把这些差异封装起来，对外屏蔽。
    """
    tool_choice_auto: str | None  # 有的供应商用 "auto"，有的不支持就填 None
    requires_stream_false: bool   # 有的供应商使用 tool_calls 时需要显式 stream=false
    extra_headers: dict[str, str]  # 有的供应商需要特殊 header


# 预定义的供应商配置
ADAPTERS: dict[str, ProviderAdapter] = {
    "deepseek": ProviderAdapter(
        tool_choice_auto="auto",
        requires_stream_false=False,
        extra_headers={},
    ),
    "openai": ProviderAdapter(
        tool_choice_auto="auto",
        requires_stream_false=False,
        extra_headers={},
    ),
    "moonshot": ProviderAdapter(
        tool_choice_auto="auto",
        requires_stream_false=True,
        extra_headers={},
    ),
}


def get_adapter(provider: str | None) -> ProviderAdapter:
    """
    根据供应商名称获取对应的 adapter。

    找不到时默认返回 openai 的配置，
    因为大多数供应商都是模仿 OpenAI 接口的。
    """
    provider_key = (provider or "openai").strip().lower()
    return ADAPTERS.get(provider_key, ADAPTERS["openai"])
