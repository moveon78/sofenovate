from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


@dataclass(frozen=True)
class XfyunSettings:
    """Environment-only AI-provider and Xfyun service configuration.

    Credentials intentionally have no public serializer. Call ``public_status``
    when configuration health needs to be exposed through an API.
    """

    chatdoc_app_id: str
    chatdoc_secret: str
    chatdoc_base_url: str
    spark_api_password: str
    spark_base_url: str
    spark_model: str
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    ai_provider: str = ""
    spark_lite_api_password: str = ""
    spark_lite_base_url: str = "https://spark-api-open.xf-yun.com/v1"
    spark_flash_api_password: str = ""
    spark_flash_base_url: str = "https://spark-api-open.xf-yun.com/agent/v1"
    spark_flash_enabled: bool = False
    spark_default_model: str = ""
    spark_connect_timeout: float = 10.0
    spark_read_timeout: float = 90.0
    spark_pool_timeout: float = 30.0
    spark_queue_timeout: float = 45.0

    @classmethod
    def from_env(cls) -> "XfyunSettings":
        load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

        def timeout_value(name: str, default: float) -> float:
            try:
                return max(1.0, float(os.getenv(name, str(default))))
            except (TypeError, ValueError):
                return default

        x2_password = (
            os.getenv("XFYUN_SPARK_X2_API_PASSWORD", "").strip()
            or os.getenv("XFYUN_SPARK_API_PASSWORD", "").strip()
        )
        explicit_flash_password = os.getenv(
            "XFYUN_SPARK_X2_FLASH_API_PASSWORD", ""
        ).strip()
        flash_opt_in = os.getenv(
            "XFYUN_SPARK_X2_FLASH_ENABLED", ""
        ).strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            chatdoc_app_id=os.getenv("XFYUN_CHATDOC_APP_ID", "").strip(),
            chatdoc_secret=os.getenv("XFYUN_CHATDOC_SECRET", "").strip(),
            chatdoc_base_url=os.getenv(
                "XFYUN_CHATDOC_BASE_URL", "https://chatdoc.xfyun.cn"
            ).rstrip("/"),
            spark_api_password=x2_password,
            spark_base_url=os.getenv(
                "XFYUN_SPARK_X2_BASE_URL",
                os.getenv(
                    "XFYUN_SPARK_BASE_URL", "https://spark-api-open.xf-yun.com/x2"
                ),
            ).rstrip("/"),
            spark_model=os.getenv("XFYUN_SPARK_MODEL", "lite").strip() or "lite",
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
            deepseek_base_url=os.getenv(
                "DEEPSEEK_BASE_URL", "https://api.deepseek.com"
            ).rstrip("/"),
            deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash",
            ai_provider=os.getenv("AI_PROVIDER", "").strip().lower(),
            spark_lite_api_password=os.getenv(
                "XFYUN_SPARK_LITE_API_PASSWORD", ""
            ).strip(),
            spark_lite_base_url=os.getenv(
                "XFYUN_SPARK_LITE_BASE_URL", "https://spark-api-open.xf-yun.com/v1"
            ).rstrip("/"),
            spark_flash_api_password=(
                explicit_flash_password or (x2_password if flash_opt_in else "")
            ),
            spark_flash_base_url=os.getenv(
                "XFYUN_SPARK_X2_FLASH_BASE_URL",
                "https://spark-api-open.xf-yun.com/agent/v1",
            ).rstrip("/"),
            spark_flash_enabled=bool(explicit_flash_password or flash_opt_in),
            spark_default_model=os.getenv("XFYUN_SPARK_DEFAULT_MODEL", "").strip(),
            spark_connect_timeout=timeout_value("XFYUN_SPARK_CONNECT_TIMEOUT", 10.0),
            spark_read_timeout=timeout_value("XFYUN_SPARK_READ_TIMEOUT", 90.0),
            spark_pool_timeout=timeout_value("XFYUN_SPARK_POOL_TIMEOUT", 30.0),
            spark_queue_timeout=timeout_value("XFYUN_SPARK_QUEUE_TIMEOUT", 45.0),
        )

    def _default_xfyun_model(self) -> str:
        requested = self.spark_default_model
        if requested in {"lite", "spark-x-flash", "spark-x"} and self.is_model_configured(requested):
            return requested
        if self.spark_lite_api_password:
            return "lite"
        return "spark-x"

    @property
    def default_spark_model(self) -> str:
        """Legacy property used by existing routes; may resolve to DeepSeek."""
        if self.deepseek_api_key and self.ai_provider != "xfyun":
            return "deepseek"
        return self._default_xfyun_model()

    @property
    def default_ai_model(self) -> str:
        return self.default_spark_model

    def is_model_configured(self, model: str) -> bool:
        if model == "deepseek":
            return bool(self.deepseek_api_key)
        if model == "hybrid":
            return bool(self.spark_lite_api_password and self.spark_flash_api_password)
        if model == "lite":
            return bool(self.spark_lite_api_password)
        if model == "spark-x":
            return bool(self.spark_api_password)
        if model == "spark-x-flash":
            return bool(self.spark_flash_api_password)
        return False

    def public_status(self) -> dict[str, Any]:
        default_model = self.default_spark_model
        return {
            "chatdoc_configured": bool(self.chatdoc_app_id and self.chatdoc_secret),
            "spark_configured": bool(
                self.spark_api_password
                or self.spark_flash_api_password
                or self.spark_lite_api_password
            ),
            "deepseek_configured": bool(self.deepseek_api_key),
            "ai_provider": "deepseek" if default_model == "deepseek" else "xfyun",
            "spark_model": default_model,
            "default_spark_model": default_model,
            "default_ai_model": default_model,
            "spark_models": [
                {
                    "id": "deepseek",
                    "label": "DeepSeek",
                    "configured": bool(self.deepseek_api_key),
                    "recommended": default_model == "deepseek",
                    "description": "DeepSeek API，用于多智能体生成、结构化输出与流式辅导",
                    "max_input_tokens": 128000,
                    "max_output_tokens": 65536,
                    "supports_system_role": True,
                    "supports_json_mode": True,
                    "supports_function_tools": False,
                },
                {
                    "id": "hybrid",
                    "label": "智能混合",
                    "configured": bool(
                        self.spark_lite_api_password and self.spark_flash_api_password
                    ),
                    "recommended": (
                        default_model != "deepseek"
                        and bool(self.spark_lite_api_password and self.spark_flash_api_password)
                    ),
                    "description": "Lite 处理轻量任务，X2-Flash 接管事实与复杂结构任务",
                },
                {
                    "id": "spark-x-flash",
                    "label": "Spark X2-Flash",
                    "configured": bool(self.spark_flash_api_password),
                    "recommended": False,
                    "max_input_tokens": 262144,
                    "max_output_tokens": 262144,
                    "supports_system_role": True,
                    "supports_json_mode": True,
                    "supports_function_tools": True,
                },
                {
                    "id": "lite",
                    "label": "Spark Lite",
                    "configured": bool(self.spark_lite_api_password),
                    "recommended": False,
                    "max_input_tokens": 8192,
                    "max_output_tokens": 4096,
                    "supports_system_role": False,
                    "supports_json_mode": True,
                    "supports_function_tools": False,
                },
                {
                    "id": "spark-x",
                    "label": "Spark X2",
                    "configured": bool(self.spark_api_password),
                    "recommended": False,
                    "max_input_tokens": 128000,
                    "max_output_tokens": 128000,
                    "supports_system_role": True,
                    "supports_json_mode": True,
                    "supports_function_tools": True,
                },
            ],
        }
