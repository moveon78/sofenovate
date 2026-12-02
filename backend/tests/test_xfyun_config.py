from fastapi.testclient import TestClient

from knowledge.config import XfyunSettings
from agents.base import build_ai_http_timeout
from main import app


def test_settings_report_flags_without_exposing_secrets(monkeypatch):
    monkeypatch.setenv("XFYUN_CHATDOC_APP_ID", "app12345")
    monkeypatch.setenv("XFYUN_CHATDOC_SECRET", "secret-value")
    monkeypatch.setenv("XFYUN_SPARK_API_PASSWORD", "password-value")
    monkeypatch.setenv("XFYUN_SPARK_LITE_API_PASSWORD", "lite-password-value")
    monkeypatch.setenv("XFYUN_SPARK_X2_FLASH_API_PASSWORD", "flash-password-value")
    monkeypatch.delenv("XFYUN_SPARK_MODEL", raising=False)
    monkeypatch.delenv("XFYUN_SPARK_DEFAULT_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_BASE_URL", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)

    settings = XfyunSettings.from_env()
    status = settings.public_status()

    assert settings.spark_model == "lite"
    assert status["chatdoc_configured"] is True
    assert status["spark_configured"] is True
    assert status["deepseek_configured"] is False
    assert status["spark_model"] == "lite"
    assert status["default_spark_model"] == "lite"
    assert status["default_ai_model"] == "lite"
    assert status["spark_models"] == [
        {
            "id": "deepseek",
            "label": "DeepSeek",
            "configured": False,
            "recommended": False,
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
            "configured": True,
            "recommended": True,
            "description": "Lite 处理轻量任务，X2-Flash 接管事实与复杂结构任务",
        },
        {
            "id": "spark-x-flash",
            "label": "Spark X2-Flash",
            "configured": True,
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
            "configured": True,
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
            "configured": True,
            "recommended": False,
            "max_input_tokens": 128000,
            "max_output_tokens": 128000,
            "supports_system_role": True,
            "supports_json_mode": True,
            "supports_function_tools": True,
        },
    ]
    assert settings.is_model_configured("hybrid") is True
    assert settings.is_model_configured("spark-x-flash") is True
    assert settings.spark_flash_api_password == "flash-password-value"
    assert settings.spark_flash_enabled is True
    assert "secret-value" not in repr(status)
    assert "password-value" not in repr(status)
    assert "lite-password-value" not in repr(status)


def test_flash_does_not_implicitly_reuse_x2_password_without_opt_in(monkeypatch):
    monkeypatch.setenv("XFYUN_SPARK_API_PASSWORD", "x2-password")
    # Empty values deliberately shadow a developer's local .env so this test
    # proves the fallback behavior without depending on their credentials.
    monkeypatch.setenv("XFYUN_SPARK_X2_FLASH_API_PASSWORD", "")
    monkeypatch.setenv("XFYUN_SPARK_X2_FLASH_ENABLED", "false")

    settings = XfyunSettings.from_env()

    assert settings.spark_flash_api_password == ""
    assert settings.spark_flash_enabled is False
    assert settings.is_model_configured("spark-x-flash") is False
    assert settings.is_model_configured("hybrid") is False


def test_status_endpoint_never_returns_credentials(authenticated_client):
    response = authenticated_client.get("/api/integrations/xfyun/status")

    assert response.status_code == 200
    assert set(response.json()) == {
        "chatdoc_configured",
        "spark_configured",
        "deepseek_configured",
        "ai_provider",
        "spark_model",
        "default_spark_model",
        "default_ai_model",
        "spark_models",
    }


def test_deepseek_is_selected_when_key_is_configured_unless_spark_is_forced(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-key")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-flash")
    monkeypatch.setenv("AI_PROVIDER", "")
    monkeypatch.setenv("XFYUN_SPARK_LITE_API_PASSWORD", "lite-password")
    monkeypatch.delenv("XFYUN_SPARK_DEFAULT_MODEL", raising=False)

    settings = XfyunSettings.from_env()
    status = settings.public_status()

    assert settings.default_spark_model == "deepseek"
    assert settings.is_model_configured("deepseek") is True
    assert status["default_ai_model"] == "deepseek"
    assert status["ai_provider"] == "deepseek"
    assert status["deepseek_configured"] is True
    assert "test-deepseek-key" not in repr(status)

    monkeypatch.setenv("AI_PROVIDER", "xfyun")
    forced_spark = XfyunSettings.from_env()
    assert forced_spark.default_spark_model == "lite"


def test_lite_timeout_settings_are_bounded_and_environment_configurable(monkeypatch):
    monkeypatch.setenv("XFYUN_SPARK_CONNECT_TIMEOUT", "8")
    monkeypatch.setenv("XFYUN_SPARK_READ_TIMEOUT", "75")
    monkeypatch.setenv("XFYUN_SPARK_POOL_TIMEOUT", "20")
    monkeypatch.setenv("XFYUN_SPARK_QUEUE_TIMEOUT", "30")

    settings = XfyunSettings.from_env()
    timeout = build_ai_http_timeout(settings)

    assert timeout.connect == 8
    assert timeout.read == 75
    assert timeout.pool == 20
    assert settings.spark_queue_timeout == 30
