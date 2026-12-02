from __future__ import annotations

import asyncio
from collections.abc import Sequence

import httpx

from ..config import XfyunSettings
from ..errors import KnowledgeConfigurationError
from .spark import XfyunSparkClient


class DeepSeekClient(XfyunSparkClient):
    """DeepSeek Chat Completions adapter sharing the app's validated client contract."""

    provider_name = "DeepSeek"

    def __init__(
        self,
        settings: XfyunSettings,
        http: httpx.AsyncClient,
        *,
        retry_delays: Sequence[float] = (0.6, 1.8, 4.0),
        queue_timeout: float = 45.0,
    ):
        # Reuse the shared request/stream/schema-validation implementation, then
        # replace every provider-specific value before the first request.
        super().__init__(
            settings,
            http,
            model_id="spark-x",
            retry_delays=retry_delays,
            queue_timeout=queue_timeout,
        )
        self.model_id = "deepseek"
        self.request_model = settings.deepseek_model
        self.api_password = settings.deepseek_api_key
        self.base_url = settings.deepseek_base_url
        self.max_input_tokens = 128000
        self.max_output_tokens = 65536
        self.supports_function_tools = False
        self.supports_system_role = True
        self._request_slots = asyncio.Semaphore(8)

    def _require_configuration(self) -> None:
        if not self.api_password:
            raise KnowledgeConfigurationError(
                "DeepSeek API key is not configured. Set DEEPSEEK_API_KEY in backend/.env."
            )
