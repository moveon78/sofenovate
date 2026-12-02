import httpx

from knowledge.clients.spark import XfyunSparkClient
from knowledge.clients.spark_router import XfyunSparkRouter
from knowledge.config import XfyunSettings
from knowledge.errors import KnowledgeConfigurationError


# One shared connection pool preserves the existing agent interface while all
# provider credentials remain environment-only.
ai_settings = XfyunSettings.from_env()


def build_ai_http_timeout(settings: XfyunSettings) -> httpx.Timeout:
    return httpx.Timeout(
        settings.spark_read_timeout,
        connect=settings.spark_connect_timeout,
        read=settings.spark_read_timeout,
        write=settings.spark_connect_timeout,
        pool=settings.spark_pool_timeout,
    )


ai_http_client = httpx.AsyncClient(timeout=build_ai_http_timeout(ai_settings))
ai_router = XfyunSparkRouter(ai_settings, ai_http_client)


def resolve_ai_model(
    settings: XfyunSettings, requested_model: str | None = None
) -> str:
    model = (requested_model or settings.default_spark_model).strip()
    if model not in {"deepseek", "lite", "spark-x-flash", "spark-x"}:
        raise KnowledgeConfigurationError(f"Unknown AI model: {model}")
    if not settings.is_model_configured(model):
        raise KnowledgeConfigurationError(f"AI model {model} is not configured.")
    return model


def get_ai_client(requested_model: str | None = None) -> XfyunSparkClient:
    if requested_model is None:
        # The web application must remain bootable while credentials are being
        # configured. The selected client raises a clear configuration error
        # at request time through _require_configuration(). Explicit
        # model requests still use the router so unavailable advanced models
        # are rejected for callers such as the hybrid routing policy.
        default_model = ai_settings.default_spark_model
        return ai_router.clients[default_model]
    return ai_router.for_model(resolve_ai_model(ai_settings, requested_model))


ai_client = get_ai_client()

# Compatibility alias for imports that still refer to the old provider class.
SparkAI = XfyunSparkClient
