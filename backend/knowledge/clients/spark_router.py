from __future__ import annotations

import httpx

from ..config import XfyunSettings
from ..errors import KnowledgeConfigurationError
from .spark import XfyunSparkClient
from .deepseek import DeepSeekClient


class XfyunSparkRouter:
    """Resolve immutable AI clients so concurrent documents cannot swap models."""

    def __init__(self, settings: XfyunSettings, http: httpx.AsyncClient):
        self.settings = settings
        self.clients = {
            "deepseek": DeepSeekClient(
                settings,
                http,
                queue_timeout=settings.spark_queue_timeout,
            ),
            "lite": XfyunSparkClient(
                settings,
                http,
                model_id="lite",
                queue_timeout=settings.spark_queue_timeout,
            ),
            "spark-x-flash": XfyunSparkClient(
                settings,
                http,
                model_id="spark-x-flash",
                queue_timeout=settings.spark_queue_timeout,
            ),
            "spark-x": XfyunSparkClient(
                settings,
                http,
                model_id="spark-x",
                queue_timeout=settings.spark_queue_timeout,
            ),
        }

    def for_model(self, model: str) -> XfyunSparkClient:
        client = self.clients.get(model)
        if not client or not self.settings.is_model_configured(model):
            raise KnowledgeConfigurationError(
                f"AI model {model or 'unknown'} is not configured."
            )
        return client
