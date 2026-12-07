from prometheus_client import Counter, Histogram

LLM_LATENCY = Histogram(
    "llm_request_seconds", "Agent run latency per model",
    ["model"], buckets=[0.5, 1, 2, 4, 8, 16, 32, 60],
)
LLM_TOKENS = Counter("llm_tokens_total", "Tokens used", ["model", "kind"])
LLM_COST = Counter("llm_cost_usd_total", "Estimated inference cost in USD", ["model"])
APP_ERRORS = Counter("app_errors_total", "Application errors by code", ["code"])


def record_usage(event, model: str, input_price: float, output_price: float) -> None:
    """Add token counts and cost from one ADK event. Prices are USD per million tokens."""
    usage = getattr(event, "usage_metadata", None)
    if usage is None or getattr(event, "partial", False):
        return
    prompt = getattr(usage, "prompt_token_count", 0) or 0
    output = getattr(usage, "candidates_token_count", 0) or 0
    LLM_TOKENS.labels(model, "input").inc(prompt)
    LLM_TOKENS.labels(model, "output").inc(output)
    LLM_COST.labels(model).inc((prompt * input_price + output * output_price) / 1_000_000)