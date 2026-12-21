"""
LLM 客户端 —— 全项目唯一调用模型的地方。

统一在这里做：缺 Key 检查、超时、token 统计、成本核算。
DeepSeek 走 OpenAI-compatible 接口；模型名/base_url/价格都从 config 读，不硬编码在逻辑里
（模型名与价格以官方最新文档为准，价格可在 config 覆盖）。

沙箱没装 openai / 没配真 Key 时，模块仍可导入，只在真正 ask() 时抛错——
这样路由/排期/校验的单测和 /health 探活不受影响。
"""
from __future__ import annotations

from dataclasses import dataclass

from .. import config


class MissingAPIKeyError(RuntimeError):
    pass


@dataclass
class LLMResult:
    content: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    model: str

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def cost_estimate(self, price_in: float = 0.0, price_out: float = 0.0) -> float:
        """成本估算，单价单位：元/千 token。默认 0=未配置，需按官方最新价格填。"""
        return self.prompt_tokens / 1000 * price_in + self.completion_tokens / 1000 * price_out


class LLMClient:
    def __init__(self):
        if not config.api_key_configured():
            # 不在构造时抛，允许导入；ask() 时才拦
            self._client = None
        else:
            try:
                from openai import OpenAI
            except ImportError as exc:  # 装了依赖才走这里
                raise RuntimeError(
                    "已配置 API Key 但未安装 openai 包，请先 pip install -r requirements.txt"
                ) from exc
            self._client = OpenAI(
                api_key=config.DEEPSEEK_API_KEY,
                base_url=config.DEEPSEEK_BASE_URL,
                timeout=config.TIMEOUT_SEC,
            )

    def ask(self, system: str, user: str) -> LLMResult:
        """单次模型调用。缺 Key / 缺依赖时明确报错，不静默降级。"""
        if self._client is None:
            raise MissingAPIKeyError(
                "未配置有效的 DEEPSEEK_API_KEY（或仍是占位符）。"
                "请复制 .env.example 为 .env 并填入真实 Key"
            )
        import time

        t0 = time.time()
        resp = self._client.chat.completions.create(
            model=config.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        latency_ms = int((time.time() - t0) * 1000)
        usage = resp.usage
        content = resp.choices[0].message.content or ""
        return LLMResult(
            content=content,
            prompt_tokens=getattr(usage, "prompt_tokens", 0),
            completion_tokens=getattr(usage, "completion_tokens", 0),
            latency_ms=latency_ms,
            model=config.DEEPSEEK_MODEL,
        )
