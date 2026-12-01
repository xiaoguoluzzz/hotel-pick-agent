"""统一大模型客户端：集中处理多厂商兼容、指数退避重试、上下文裁剪、流式解析与调用指标统计。"""
import json
import logging
import random
import threading
import time
from typing import Any, Callable, Optional

import httpx

from app.core.config import get_settings
from app.services.llm_config import LLMConfig, get_active_llm_config

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class LLMCallCancelled(Exception):
    """客户端断开或主动取消导致的大模型调用中止。"""


def estimate_tokens(text: str) -> int:
    """轻量估算 token 数：中文约 1.5 字/token，英文数字约 4 字符/token，用于观测兜底与窗口保护。"""
    if not text:
        return 0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    other = len(text) - cjk
    return max(1, int(round(cjk / 1.5 + other / 4.0)))


def _message_char_len(msg: dict[str, Any]) -> int:
    total = len(str(msg.get("content") or ""))
    if msg.get("tool_calls"):
        total += len(json.dumps(msg["tool_calls"], ensure_ascii=False))
    return total


def _char_budget_for_model(model: str) -> int:
    """按模型名估算输入字符预算（尤其保护 moonshot-v1-8k 等小窗口模型）。"""
    lower = (model or "").lower()
    if "8k" in lower:
        return 10000
    if "16k" in lower:
        return 22000
    if "32k" in lower:
        return 44000
    return 60000


def prepare_messages(messages: list[dict[str, Any]], model: str = "") -> list[dict[str, Any]]:
    """规范化消息结构并在超出模型窗口预算时安全裁剪早期历史（绝不拆散当前轮的 tool_calls 链）。"""
    normalized: list[dict[str, Any]] = []
    for raw in messages:
        msg = dict(raw)
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            # Kimi / 部分 Qwen 网关拒绝 assistant+tool_calls 时 content 为 None
            if msg.get("content") is None:
                msg["content"] = ""
        normalized.append(msg)

    budget = _char_budget_for_model(model)
    if sum(_message_char_len(m) for m in normalized) <= budget:
        return normalized

    # 识别前缀 system 消息与当前轮起点（最后一个非工具链起点的真实 user 消息之前均为历史对话）
    sys_end = 0
    while sys_end < len(normalized) and normalized[sys_end].get("role") == "system":
        sys_end += 1

    # 找到本轮起点：从后往前找第一个前面不是 assistant(tool_calls)/tool 的 user 消息
    turn_start = sys_end
    for idx in range(len(normalized) - 1, sys_end - 1, -1):
        if normalized[idx].get("role") == "user":
            prev_role = normalized[idx - 1].get("role") if idx > sys_end else "system"
            if prev_role in ("system", "assistant") and not (
                prev_role == "assistant" and normalized[idx - 1].get("tool_calls")
            ):
                turn_start = idx
                break

    prefix = normalized[:sys_end]
    history = normalized[sys_end:turn_start]
    tail = normalized[turn_start:]

    # 逐条丢弃最早的历史消息，直到满足预算；若丢完首个 user 后紧跟孤立 assistant，一并移除保持交替
    while history and (
        sum(_message_char_len(m) for m in prefix)
        + sum(_message_char_len(m) for m in history)
        + sum(_message_char_len(m) for m in tail)
        > budget
    ):
        history.pop(0)
        while history and history[0].get("role") == "assistant":
            history.pop(0)

    return prefix + history + tail


def _has_tool_history(messages: list[dict[str, Any]]) -> bool:
    return any(
        m.get("role") == "tool" or (m.get("role") == "assistant" and m.get("tool_calls"))
        for m in messages
    )


def _strip_tool_protocol_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """当目标网关不支持 tool_choice='none' 时，将历史工具消息折叠为普通文本以便无 tools 收尾。"""
    converted: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "assistant" and m.get("tool_calls"):
            calls_desc = ", ".join(
                (c.get("function") or {}).get("name", "tool") for c in (m.get("tool_calls") or [])
            )
            text = (m.get("content") or "").strip()
            merged = f"{text}\n[已调用工具: {calls_desc}]".strip() if calls_desc else text
            converted.append({"role": "assistant", "content": merged or "[已调用工具]"})
        elif role == "tool":
            converted.append({"role": "user", "content": f"[工具返回结果] {m.get('content', '')}"})
        else:
            converted.append(dict(m))
    return converted


def _retry_delay(
    attempt: int,
    base_delay: float,
    resp: Optional[httpx.Response] = None,
) -> float:
    if resp is not None:
        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                parsed = float(retry_after)
                if 0 < parsed <= 5.0:
                    return parsed
            except ValueError:
                pass
    if base_delay <= 0:
        return 0.0
    return min(4.0, base_delay * (2**attempt) + random.uniform(0.0, min(0.1, base_delay * 0.2)))


def _wait_or_cancel(delay: float, cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None:
        if cancel_event.wait(timeout=max(0.0, delay)):
            raise LLMCallCancelled("大模型调用在重试等待期间被取消")
    elif delay > 0:
        time.sleep(delay)


def _attach_meta(
    data: dict[str, Any],
    *,
    cfg: LLMConfig,
    prepared_messages: list[dict[str, Any]],
    latency_ms: int,
    retries: int,
) -> dict[str, Any]:
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    choice0 = (data.get("choices") or [{}])[0]
    msg = choice0.get("message") or {}
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    estimated = False
    if not isinstance(prompt_tokens, int):
        prompt_tokens = sum(estimate_tokens(json.dumps(m, ensure_ascii=False)) for m in prepared_messages)
        estimated = True
    if not isinstance(completion_tokens, int):
        out_text = str(msg.get("content") or "")
        if msg.get("tool_calls"):
            out_text += json.dumps(msg["tool_calls"], ensure_ascii=False)
        completion_tokens = estimate_tokens(out_text)
        estimated = True
    total_tokens = usage.get("total_tokens")
    if not isinstance(total_tokens, int):
        total_tokens = prompt_tokens + completion_tokens

    data["_meta"] = {
        "provider": cfg.provider,
        "model": str(data.get("model") or cfg.model),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "tokens_estimated": estimated,
        "latency_ms": latency_ms,
        "finish_reason": choice0.get("finish_reason"),
        "retries": retries,
    }
    return data


class LLMClient:
    """OpenAI 兼容接口统一客户端（同步支持普通 JSON 请求与 SSE 流式增量接收）。"""

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        cfg: Optional[LLMConfig] = None,
        mode_override: Optional[str] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        allow_tools: bool = True,
        temperature: float = 0.3,
        response_format: Optional[dict[str, Any]] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
        retry_base_delay: Optional[float] = None,
        stream: bool = False,
        on_delta: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> dict[str, Any]:
        resolved_cfg = cfg or get_active_llm_config(mode_override=mode_override)
        if resolved_cfg is None or not resolved_cfg.api_key:
            raise RuntimeError("未配置大模型 API Key")

        settings = get_settings()
        eff_timeout = timeout if timeout is not None else float(getattr(settings, "llm_timeout_seconds", 60.0))
        eff_retries = max_retries if max_retries is not None else int(getattr(settings, "llm_max_retries", 2))
        eff_base_delay = (
            retry_base_delay
            if retry_base_delay is not None
            else float(getattr(settings, "llm_retry_base_delay", 0.5))
        )

        prepared = prepare_messages(messages, resolved_cfg.model)
        payload: dict[str, Any] = {
            "model": resolved_cfg.model,
            "messages": prepared,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format

        if tools and allow_tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        elif tools and not allow_tools and _has_tool_history(prepared):
            # 历史中含有 tool 消息时按 OpenAI 规范保留 tools 定义并设 tool_choice="none"
            payload["tools"] = tools
            payload["tool_choice"] = "none"

        url = f"{resolved_cfg.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {resolved_cfg.api_key}"}

        last_exc: Optional[Exception] = None
        t_start = time.perf_counter()

        for attempt in range(max(0, eff_retries) + 1):
            if cancel_event is not None and cancel_event.is_set():
                raise LLMCallCancelled("客户端已断开，取消大模型请求")

            try:
                if stream:
                    data = self._do_stream_post(
                        url=url,
                        headers=headers,
                        payload=payload,
                        timeout=eff_timeout,
                        on_delta=on_delta,
                        cancel_event=cancel_event,
                    )
                else:
                    data = self._do_json_post(
                        url=url,
                        headers=headers,
                        payload=payload,
                        timeout=eff_timeout,
                    )
                latency_ms = max(1, int(round((time.perf_counter() - t_start) * 1000)))
                return _attach_meta(
                    data,
                    cfg=resolved_cfg,
                    prepared_messages=prepared,
                    latency_ms=latency_ms,
                    retries=attempt,
                )
            except LLMCallCancelled:
                raise
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                status = exc.response.status_code
                # 兼容部分国内网关在 tool_choice="none" 时报 400：降级折叠工具消息并移除 tools 重试一次
                if status == 400 and payload.get("tool_choice") == "none":
                    logger.info("网关不支持 tool_choice=none，折叠工具历史后无工具重试")
                    payload = {
                        k: v for k, v in payload.items() if k not in ("tools", "tool_choice")
                    }
                    payload["messages"] = _strip_tool_protocol_messages(prepared)
                    continue
                if status in RETRYABLE_STATUS_CODES and attempt < eff_retries:
                    delay = _retry_delay(attempt, eff_base_delay, exc.response)
                    logger.warning(
                        "LLM HTTP %s，将在 %.2fs 后进行第 %d/%d 次重试",
                        status,
                        delay,
                        attempt + 1,
                        eff_retries,
                    )
                    _wait_or_cancel(delay, cancel_event)
                    continue
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < eff_retries:
                    delay = _retry_delay(attempt, eff_base_delay)
                    logger.warning(
                        "LLM 网络/超时异常（%s），将在 %.2fs 后进行第 %d/%d 次重试",
                        exc.__class__.__name__,
                        delay,
                        attempt + 1,
                        eff_retries,
                    )
                    _wait_or_cancel(delay, cancel_event)
                    continue
                raise

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _do_json_post(
        *,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _do_stream_post(
        *,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout: float,
        on_delta: Optional[Callable[[str], None]],
        cancel_event: Optional[threading.Event],
    ) -> dict[str, Any]:
        stream_payload = {**payload, "stream": True}
        content_parts: list[str] = []
        tool_calls_by_idx: dict[int, dict[str, Any]] = {}
        finish_reason: Optional[str] = None
        resp_model: Optional[str] = None
        usage: Optional[dict[str, Any]] = None

        with httpx.Client(timeout=timeout) as client:
            with client.stream("POST", url, headers=headers, json=stream_payload) as resp:
                resp.raise_for_status()
                for raw_line in resp.iter_lines():
                    if cancel_event is not None and cancel_event.is_set():
                        raise LLMCallCancelled("客户端已断开，中止流式读取")
                    line = (raw_line or "").strip()
                    if not line or not line.startswith("data:"):
                        continue
                    body = line[5:].strip()
                    if body == "[DONE]":
                        break
                    try:
                        chunk = json.loads(body)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("model"):
                        resp_model = chunk["model"]
                    if isinstance(chunk.get("usage"), dict):
                        usage = chunk["usage"]
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    c0 = choices[0]
                    if c0.get("finish_reason"):
                        finish_reason = c0["finish_reason"]
                    delta = c0.get("delta") or {}
                    piece = delta.get("content")
                    if piece:
                        content_parts.append(piece)
                        if on_delta:
                            on_delta(piece)
                    for tc in delta.get("tool_calls") or []:
                        idx = int(tc.get("index", 0))
                        entry = tool_calls_by_idx.setdefault(
                            idx,
                            {
                                "id": tc.get("id") or f"call_{idx}",
                                "type": "function",
                                "function": {"name": "", "arguments": ""},
                            },
                        )
                        if tc.get("id"):
                            entry["id"] = tc["id"]
                        fn_delta = tc.get("function") or {}
                        if fn_delta.get("name"):
                            entry["function"]["name"] += fn_delta["name"]
                        if fn_delta.get("arguments"):
                            entry["function"]["arguments"] += fn_delta["arguments"]

        message: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(content_parts),
        }
        if tool_calls_by_idx:
            message["tool_calls"] = [tool_calls_by_idx[k] for k in sorted(tool_calls_by_idx)]

        out: dict[str, Any] = {
            "choices": [{"message": message, "finish_reason": finish_reason or "stop"}],
        }
        if resp_model:
            out["model"] = resp_model
        if usage:
            out["usage"] = usage
        return out


default_llm_client = LLMClient()
