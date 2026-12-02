from __future__ import annotations

import asyncio
import logging
import json
import math
import re
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from ..config import XfyunSettings
from ..errors import (
    KnowledgeConfigurationError,
    XfyunAPIError,
    XfyunAuthorizationError,
    XfyunQuotaError,
    XfyunTransientError,
)
from ..schemas import CompletionResult, StructuredResult, TokenUsage


def map_spark_error(
    status_code: int,
    payload: dict[str, Any] | None,
    provider_name: str = "Xfyun Spark",
) -> XfyunAPIError:
    payload = payload or {}
    error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
    code = payload.get("code") or error.get("code") or status_code
    message = str(payload.get("message") or error.get("message") or "").lower()
    try:
        numeric_code = int(code)
    except (TypeError, ValueError):
        numeric_code = None

    if status_code in {401, 403}:
        return XfyunAuthorizationError(
            f"{provider_name} authorization failed; check model capability and API key.",
            code=code,
        )
    if provider_name != "Xfyun Spark":
        if status_code == 402:
            return XfyunQuotaError(
                f"{provider_name} account quota or balance is unavailable.", code=code
            )
        if status_code == 429 or status_code >= 500:
            return XfyunTransientError(
                f"{provider_name} is temporarily unavailable; retry later.", code=code
            )
        return XfyunAPIError(f"{provider_name} request failed (code={code}).", code=code)
    if numeric_code in {10007, 11202, 11203}:
        return XfyunTransientError(
            "讯飞 Lite 当前请求较多，系统将自动重试。", code=code
        )
    if numeric_code in {10013, 10014, 10019}:
        return XfyunAPIError(
            "输入或回答未通过讯飞内容安全检查，请调整表述后重试。", code=code
        )
    if numeric_code == 10907:
        return XfyunAPIError(
            "输入内容超过讯飞 Lite 的 8K 上下文限制，请缩短资料后重试。", code=code
        )
    if numeric_code == 11200:
        return XfyunAuthorizationError(
            "讯飞模型能力未开通或当前密钥无权调用。", code=code
        )
    if numeric_code == 11201 or any(
        marker in message for marker in ("quota", "balance", "余额", "配额", "次数不足")
    ):
        return XfyunQuotaError("Xfyun Spark quota is unavailable.", code=code)
    if status_code == 429 or status_code >= 500:
        return XfyunTransientError(
            "Xfyun Spark is temporarily unavailable; retry later.", code=code
        )
    return XfyunAPIError(f"Xfyun Spark request failed (code={code}).", code=code)


def account_usage(payload, provider, model):
    usage = TokenUsage.from_xfyun(payload.get("usage"))
    logging.getLogger("uvicorn.error").info(
        "model_call provider=%s model=%s prompt_tokens=%d completion_tokens=%d",
        provider, model, usage.prompt_tokens, usage.completion_tokens)
    return usage


class XfyunSparkClient:
    """OpenAI-compatible Spark adapter with structured and legacy agent APIs."""

    provider_name = "Xfyun Spark"

    def __init__(
        self,
        settings: XfyunSettings,
        http: httpx.AsyncClient,
        *,
        model_id: str | None = None,
        retry_delays: Sequence[float] = (0.6, 1.8, 4.0),
        queue_timeout: float = 45.0,
    ):
        self.settings = settings
        self.http = http
        self.retry_delays = tuple(retry_delays)
        self.queue_timeout = max(1.0, float(queue_timeout))
        self.model_id = model_id or settings.spark_model
        self.request_model = self.model_id
        if self.model_id == "lite":
            self.api_password = settings.spark_lite_api_password
            self.base_url = settings.spark_lite_base_url
            self.max_output_tokens = 4096
            # The provider advertises 8K input. Keep a small estimation margin
            # because its tokenizer is not published and Chinese/JSON vary.
            self.max_input_tokens = 7800
            self.supports_function_tools = False
            self.supports_system_role = False
            self._request_slots = asyncio.Semaphore(1)
        elif self.model_id == "spark-x-flash":
            self.request_model = "spark-x"
            self.api_password = settings.spark_flash_api_password
            self.base_url = settings.spark_flash_base_url
            self.max_output_tokens = 262144
            self.max_input_tokens = 262144
            self.supports_function_tools = True
            self.supports_system_role = True
            self._request_slots = asyncio.Semaphore(8)
        else:
            self.model_id = "spark-x"
            self.request_model = "spark-x"
            self.api_password = settings.spark_api_password
            self.base_url = settings.spark_base_url
            self.max_output_tokens = 128000
            self.max_input_tokens = 128000
            self.supports_function_tools = True
            self.supports_system_role = True
            self._request_slots = asyncio.Semaphore(8)

    def _require_configuration(self) -> None:
        if not self.api_password:
            raise KnowledgeConfigurationError(
                f"{self.provider_name} model {self.model_id} is not configured."
            )

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_password}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _decode_payload(response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise XfyunAPIError("Xfyun Spark returned malformed JSON.") from exc
        if not isinstance(payload, dict):
            raise XfyunAPIError("Xfyun Spark returned an invalid response shape.")
        return payload

    @staticmethod
    def _parse_structured_value(value: Any) -> dict[str, Any] | None:
        if isinstance(value, dict):
            return value
        if not isinstance(value, str) or not value.strip():
            return None
        text = value.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            if start < 0:
                return None
            try:
                parsed, _ = json.JSONDecoder().raw_decode(text[start:])
            except json.JSONDecodeError:
                return None
        return parsed if isinstance(parsed, dict) else None

    @staticmethod
    def estimate_text_tokens(text: str) -> int:
        """Conservative token estimate for mixed Chinese, English and JSON."""
        value = str(text or "")
        chinese = len(re.findall(r"[\u3400-\u9fff]", value))
        ascii_chunks = re.findall(r"[A-Za-z0-9_]+|[^\x00-\x7f\u3400-\u9fff]", value)
        ascii_cost = sum(max(1, math.ceil(len(chunk) / 4)) for chunk in ascii_chunks)
        return chinese + ascii_cost

    @classmethod
    def estimate_messages_tokens(cls, messages: list[dict[str, Any]]) -> int:
        return sum(
            6 + cls.estimate_text_tokens(str(message.get("content") or ""))
            for message in messages
        )

    @staticmethod
    def _compact_text(text: str, target_chars: int) -> str:
        marker = "\n\n…[内容已压缩以适配 Spark Lite 8K 上下文]…\n\n"
        value = str(text or "")
        if len(value) <= target_chars:
            return value
        available = max(32, target_chars - len(marker))
        head = max(16, int(available * 0.58))
        tail = max(16, available - head)
        return f"{value[:head]}{marker}{value[-tail:]}"

    def _prepare_messages(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, str]]:
        prepared: list[dict[str, str]] = []
        system_parts: list[str] = []
        for raw in messages or []:
            if not isinstance(raw, dict):
                continue
            role = str(raw.get("role") or "user").strip().lower()
            content = raw.get("content")
            if isinstance(content, (dict, list)):
                content = json.dumps(content, ensure_ascii=False)
            content = str(content or "").strip()
            if not content:
                continue
            if role == "system" and not self.supports_system_role:
                system_parts.append(content)
                continue
            if role not in {"system", "user", "assistant", "tool"}:
                role = "user"
            prepared.append({"role": role, "content": content})

        if system_parts:
            instruction = "\n\n".join(system_parts)
            first_user = next(
                (index for index, item in enumerate(prepared) if item["role"] == "user"),
                None,
            )
            prefix = f"【必须遵守的任务指令】\n{instruction}\n\n【用户请求】\n"
            if first_user is None:
                prepared.insert(0, {"role": "user", "content": prefix.rstrip()})
            else:
                prepared[first_user]["content"] = prefix + prepared[first_user]["content"]

        if not prepared:
            prepared = [{"role": "user", "content": "请根据任务要求作答。"}]

        for _ in range(12):
            total = self.estimate_messages_tokens(prepared)
            if total <= self.max_input_tokens:
                break
            candidates = [
                (index, self.estimate_text_tokens(item["content"]))
                for index, item in enumerate(prepared)
                if len(item["content"]) > 96
            ]
            if not candidates:
                break
            index, text_tokens = max(candidates, key=lambda item: item[1])
            excess = total - self.max_input_tokens
            keep_ratio = max(0.08, (text_tokens - excess - 24) / max(1, text_tokens))
            target_chars = max(96, int(len(prepared[index]["content"]) * keep_ratio))
            compacted = self._compact_text(prepared[index]["content"], target_chars)
            if compacted == prepared[index]["content"]:
                break
            prepared[index]["content"] = compacted
        return prepared

    @staticmethod
    def _structured_data(message: dict[str, Any], tool_name: str) -> dict[str, Any] | None:
        for call in message.get("tool_calls") or []:
            function = call.get("function") if isinstance(call, dict) else None
            if isinstance(function, dict) and function.get("name") == tool_name:
                data = XfyunSparkClient._parse_structured_value(function.get("arguments"))
                if data is not None:
                    return data
        return XfyunSparkClient._parse_structured_value(message.get("content"))

    @classmethod
    def _matches_schema(cls, value: Any, schema: dict[str, Any]) -> bool:
        return not cls._schema_errors(value, schema)

    @classmethod
    def _schema_errors(
        cls, value: Any, schema: dict[str, Any], path: str = "根对象"
    ) -> list[str]:
        """Return compact, model-readable validation errors for Lite repair."""
        expected = schema.get("type")
        type_checks = {
            "object": lambda item: isinstance(item, dict),
            "array": lambda item: isinstance(item, list),
            "string": lambda item: isinstance(item, str),
            "number": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool),
            "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
            "boolean": lambda item: isinstance(item, bool),
            "null": lambda item: item is None,
        }
        if expected in type_checks and not type_checks[expected](value):
            return [f"{path} 类型应为 {expected}"]
        if "enum" in schema and value not in schema["enum"]:
            return [f"{path} 必须是 {schema['enum']} 之一"]
        errors: list[str] = []
        if isinstance(value, dict):
            errors.extend(
                f"{path} 缺少必填字段 {key}"
                for key in schema.get("required") or []
                if key not in value
            )
            properties = schema.get("properties") or {}
            for key, child in properties.items():
                if key in value:
                    errors.extend(
                        cls._schema_errors(value[key], child, f"{path}.{key}")
                    )
        if isinstance(value, list):
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    errors.extend(
                        cls._schema_errors(item, item_schema, f"{path}[{index}]")
                    )
            if "minItems" in schema and len(value) < int(schema["minItems"]):
                errors.append(f"{path} 至少需要 {schema['minItems']} 项，实际 {len(value)} 项")
            if "maxItems" in schema and len(value) > int(schema["maxItems"]):
                errors.append(f"{path} 最多允许 {schema['maxItems']} 项，实际 {len(value)} 项")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in schema and value < schema["minimum"]:
                errors.append(f"{path} 不得小于 {schema['minimum']}")
            if "maximum" in schema and value > schema["maximum"]:
                errors.append(f"{path} 不得大于 {schema['maximum']}")
        return errors

    @classmethod
    def _schema_instance_template(cls, schema: dict[str, Any]) -> Any:
        schema_type = schema.get("type")
        if schema_type == "object":
            properties = schema.get("properties") or {}
            keys = list(schema.get("required") or properties.keys())
            return {
                key: cls._schema_instance_template(properties.get(key) or {})
                for key in keys
            }
        if schema_type == "array":
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                count = max(1, int(schema.get("minItems", 1) or 1))
                return [cls._schema_instance_template(item_schema) for _ in range(count)]
            return []
        if schema_type == "integer":
            return 0
        if schema_type == "number":
            return 0.0
        if schema_type == "boolean":
            return False
        return ""

    async def _acquire_slot(self) -> None:
        try:
            await asyncio.wait_for(self._request_slots.acquire(), timeout=self.queue_timeout)
        except TimeoutError as exc:
            raise XfyunTransientError(
                "讯飞 Lite 请求队列等待超时，请稍后重试。"
            ) from exc

    async def _retry_delay(self, attempt: int) -> None:
        delay = self.retry_delays[attempt]
        if delay > 0:
            await asyncio.sleep(delay)

    async def _request(
        self,
        body: dict[str, Any],
        *,
        validator=None,
    ) -> dict[str, Any]:
        self._require_configuration()
        await self._acquire_slot()
        try:
            for attempt in range(len(self.retry_delays) + 1):
                try:
                    response = await self.http.post(
                        self.endpoint, headers=self.headers, json=body
                    )
                    try:
                        payload = self._decode_payload(response)
                    except XfyunAPIError as exc:
                        if response.status_code >= 400:
                            raise map_spark_error(response.status_code, None, self.provider_name) from exc
                        raise XfyunTransientError(
                            "Xfyun Spark returned unreadable JSON."
                        ) from exc
                    if response.status_code >= 400 or payload.get("code") not in (None, 0):
                        raise map_spark_error(response.status_code, payload, self.provider_name)
                    if validator is not None:
                        validator(payload)
                    return payload
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    failure: XfyunAPIError = XfyunTransientError(
                        "讯飞 Lite 响应超时或网络暂时不可用。"
                    )
                    failure.__cause__ = exc
                except XfyunTransientError as exc:
                    failure = exc
                except XfyunAPIError as exc:
                    if not isinstance(exc, XfyunTransientError):
                        raise
                    failure = exc
                if attempt >= len(self.retry_delays):
                    raise failure
                await self._retry_delay(attempt)
        finally:
            self._request_slots.release()
        raise XfyunTransientError("讯飞 Lite 暂时不可用，请稍后重试。")

    async def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        thinking: str = "disabled",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: dict[str, str] | None = None,
    ) -> CompletionResult:
        body = {
            "model": self.request_model,
            "messages": self._prepare_messages(messages),
            "stream": False,
            "temperature": min(2.0, max(0.0, float(temperature))),
            "max_tokens": min(max(1, int(max_tokens)), self.max_output_tokens),
        }
        if self.model_id != "lite":
            body["thinking"] = {"type": "disabled" if self.model_id == "deepseek" and thinking == "auto" else thinking}
        if response_format:
            body["response_format"] = response_format

        def validate(payload: dict[str, Any]) -> None:
            try:
                content = payload["choices"][0]["message"].get("content")
            except (KeyError, IndexError, TypeError) as exc:
                raise XfyunTransientError(
                    "Xfyun Spark returned no completion message."
                ) from exc
            if not str(content or "").strip():
                raise XfyunTransientError("Xfyun Spark returned an empty completion.")

        payload = await self._request(body, validator=validate)
        try:
            message = payload["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise XfyunAPIError("Xfyun Spark returned no completion message.") from exc
        return CompletionResult(
            content=str(message.get("content") or ""),
            usage=account_usage(payload,self.provider_name,self.request_model),
            sid=payload.get("sid") or payload.get("id"),
        )

    async def structured(
        self,
        *,
        messages: list[dict[str, Any]],
        tool_name: str,
        schema: dict[str, Any],
        thinking: str = "disabled",
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> StructuredResult:
        if not self.supports_function_tools:
            instance_template = self._schema_instance_template(schema)
            output_constraint = (
                "\n\n【输出约束】只输出最终 JSON 数据对象，不要解释，"
                "不要输出 type/properties/required 等 schema 定义，也不要使用 Markdown。"
                "严格沿用下面的 JSON 数据骨架，保持字段与类型不变，"
                "并把空值替换为依据任务得到的真实内容：\nJSON 数据骨架："
                + json.dumps(instance_template, ensure_ascii=False)
            )

            def build_lite_messages(correction: str = "") -> list[dict[str, Any]]:
                constrained = [dict(message) for message in messages]
                last_user = next(
                    (
                        index
                        for index in range(len(constrained) - 1, -1, -1)
                        if constrained[index].get("role") == "user"
                    ),
                    None,
                )
                constraint = output_constraint + correction
                if last_user is None:
                    constrained.append(
                        {"role": "user", "content": constraint.strip()}
                    )
                else:
                    constrained[last_user]["content"] = (
                        str(constrained[last_user].get("content") or "")
                        + constraint
                    )
                return constrained

            lite_messages = build_lite_messages()
            errors: list[str] = []
            for repair_attempt in range(2):
                completion = await self.complete(
                    lite_messages,
                    thinking=thinking,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                )
                data = self._parse_structured_value(completion.content)
                errors = (
                    ["根对象不是可解析的 JSON 对象"]
                    if data is None
                    else self._schema_errors(data, schema)
                )
                if data is not None and not errors:
                    return StructuredResult(
                        data=data,
                        usage=completion.usage,
                        sid=completion.sid,
                    )
                if repair_attempt == 0:
                    lite_messages = build_lite_messages(
                        "\n\n【校验修复】上一次输出未通过校验，不要模仿或复述错误输出。"
                        "请重新根据原任务填写上面的数据骨架，并修正以下问题：\n- "
                        + "\n- ".join(errors[:12])
                    )
            raise XfyunTransientError(
                "Xfyun Spark returned invalid structured output."
                + (f" ({'; '.join(errors[:3])})" if errors else "")
            )

        body: dict[str, Any] = {
            "model": self.request_model,
            "messages": messages,
            "stream": False,
            "temperature": min(2.0, max(0.0, float(temperature))),
            "max_tokens": min(max(1, int(max_tokens)), self.max_output_tokens),
        }
        body.update(
            {
                "thinking": {"type": thinking},
                "tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "description": "提交经过校验的结构化分析结果",
                            "parameters": schema,
                        },
                    }
                ],
                "tool_choice": {"type": "function", "name": tool_name},
            }
        )
        body["messages"] = self._prepare_messages(body["messages"])
        extracted: dict[str, Any] | None = None

        def validate(payload: dict[str, Any]) -> None:
            nonlocal extracted
            try:
                message = payload["choices"][0]["message"]
            except (TypeError, KeyError, IndexError) as exc:
                raise XfyunTransientError(
                    "Xfyun Spark returned invalid structured output."
                ) from exc
            extracted = self._structured_data(message, tool_name)
            if extracted is None or not self._matches_schema(extracted, schema):
                if self.model_id == "lite" and not any(
                    "上一次输出" in str(item.get("content") or "")
                    for item in body["messages"]
                ):
                    body["messages"][-1]["content"] += (
                        "\n\n上一次输出不是符合 schema 的数据实例。请修正缺失字段或类型，"
                        "这次只返回最终 JSON 数据对象。"
                    )
                raise XfyunTransientError(
                    "Xfyun Spark returned invalid structured output."
                )

        payload = await self._request(body, validator=validate)
        try:
            message = payload["choices"][0]["message"]
        except (TypeError, KeyError, IndexError) as exc:
            raise XfyunTransientError("Xfyun Spark returned invalid structured output.") from exc
        data = extracted or self._structured_data(message, tool_name)
        if data is None:
            raise XfyunTransientError("Xfyun Spark returned invalid structured output.")
        return StructuredResult(
            data=data,
            usage=account_usage(payload,self.provider_name,self.request_model),
            sid=payload.get("sid") or payload.get("id"),
        )

    async def chat(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.7,
        model: str | None = None,
        **kwargs: Any,
    ) -> str:
        del model
        result = await self.complete(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            thinking=str(kwargs.get("thinking", "disabled")),
            temperature=temperature,
            max_tokens=int(kwargs.get("max_tokens", 4096)),
            response_format=(
                {"type": "json_object"} if kwargs.get("json_mode") else None
            ),
        )
        return result.content

    async def chat_stream(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.7,
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        del model
        self._require_configuration()
        body = {
            "model": self.request_model,
            "messages": self._prepare_messages([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ]),
            "stream": True,
            "temperature": min(2.0, max(0.0, float(temperature))),
            "max_tokens": min(
                max(1, int(kwargs.get("max_tokens", 4096))), self.max_output_tokens
            ),
        }
        if self.model_id != "lite":
            mode = str(kwargs.get("thinking", "disabled"))
            body["thinking"] = {"type": "disabled" if self.model_id == "deepseek" and mode == "auto" else mode}
        await self._acquire_slot()
        try:
            for attempt in range(len(self.retry_delays) + 1):
                yielded_content = False
                done = False
                try:
                    async with self.http.stream(
                        "POST", self.endpoint, headers=self.headers, json=body
                    ) as response:
                        if response.status_code >= 400:
                            await response.aread()
                            try:
                                payload = self._decode_payload(response)
                            except XfyunAPIError:
                                payload = None
                            raise map_spark_error(response.status_code, payload, self.provider_name)
                        async for raw_line in response.aiter_lines():
                            line = raw_line.strip()
                            if not line or line.startswith(":"):
                                continue
                            if line.startswith(("event:", "id:", "retry:")):
                                continue
                            if line.startswith("data:"):
                                line = line[5:].strip()
                            elif not line.startswith("{"):
                                continue
                            if line == "[DONE]":
                                done = True
                                break
                            try:
                                payload = json.loads(line)
                            except json.JSONDecodeError as exc:
                                raise XfyunTransientError(
                                    "Xfyun Spark returned malformed SSE data."
                                ) from exc
                            if payload.get("code") not in (None, 0):
                                raise map_spark_error(response.status_code, payload, self.provider_name)
                            choices = payload.get("choices") or []
                            delta = choices[0].get("delta", {}) if choices else {}
                            content = delta.get("content")
                            if content:
                                yielded_content = True
                                yield str(content)
                    if not done:
                        raise XfyunTransientError(
                            "Xfyun Spark stream was interrupted before completion."
                        )
                    if not yielded_content:
                        raise XfyunTransientError(
                            "Xfyun Spark stream completed without answer content."
                        )
                    return
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    failure: XfyunAPIError = XfyunTransientError(
                        "讯飞 Lite 流式响应超时或网络中断。"
                    )
                    failure.__cause__ = exc
                except XfyunTransientError as exc:
                    failure = exc
                except XfyunAPIError:
                    raise
                if yielded_content or attempt >= len(self.retry_delays):
                    raise failure
                await self._retry_delay(attempt)
        finally:
            self._request_slots.release()
