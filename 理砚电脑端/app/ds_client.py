# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""DeepSeek 客户端：流式对话 + 连接测试 + 中文错误翻译。

为什么不用官方 SDK：官方 Python SDK 会拉进一堆依赖，而本项目只用到
一个 SSE 接口。用 requests 直接打 chat/completions 更轻，也更容易控制超时。
"""

from __future__ import annotations

import json
from typing import Dict, Iterator, List, Optional, Tuple

import requests

DEFAULT_TIMEOUT = 60          # 单次请求连接/读取超时（秒）
STREAM_READ_TIMEOUT = 120     # 流式响应整体读取超时


class DeepSeekError(Exception):
    """DeepSeek 调用的统一异常，message 已是中文。"""

    def __init__(self, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class DeepSeekClient:
    """极简 DeepSeek 客户端。"""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.deepseek.com/chat/completions",
        model: str = "deepseek-flash",
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "").strip() or "https://api.deepseek.com/chat/completions"
        self.model = model or "deepseek-flash"
        self.timeout = timeout

    # ---------------------------------------------------------------
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }

    def _payload(self, messages: List[Dict[str, str]], temperature: float,
                 stream: bool, max_tokens: Optional[int] = None) -> Dict[str, object]:
        body: Dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
            # 【不要删】deepseek-flash 的思考模式默认开启，而思考模式下
            # temperature / top_p / presence_penalty 会被静默忽略（不报错、也不生效）。
            # 本工具报告的"防雷同机制"正是靠 temperature=0.9 起作用的，
            # 若走思考模式，措辞会趋于雷同，且思考 token 计入输出、成本明显上升。
            # 因此这里必须显式置于非思考模式，与原 deepseek-chat（非思考）行为一致。
            "thinking": {"type": "disabled"},
        }
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        return body

    # ---------------------------------------------------------------
    def stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.9,
        max_tokens: Optional[int] = None,
    ) -> Iterator[str]:
        """流式生成，逐段 yield 文本增量（纯内容，不含 SSE 元数据）。"""
        if not self.api_key:
            raise DeepSeekError("尚未配置 API Key，请到「设置」中填写。")
        try:
            resp = requests.post(
                self.base_url,
                headers=self._headers(),
                json=self._payload(messages, temperature, stream=True, max_tokens=max_tokens),
                stream=True,
                timeout=(self.timeout, STREAM_READ_TIMEOUT),
            )
        except requests.exceptions.Timeout as exc:
            raise DeepSeekError("请求超时，请检查网络后重试。") from exc
        except requests.exceptions.ConnectionError as exc:
            raise DeepSeekError("网络连接失败，请确认能访问 api.deepseek.com。") from exc
        except requests.exceptions.RequestException as exc:
            raise DeepSeekError(f"请求异常：{exc}") from exc

        if resp.status_code != 200:
            raise DeepSeekError(_http_message(resp.status_code, _safe_text(resp)), resp.status_code)

        try:
            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                text = line.strip()
                if not text.startswith("data:"):
                    continue
                data = text[len("data:"):].strip()
                if data == "[DONE]":
                    break
                chunk = _parse_chunk(data)
                if chunk:
                    yield chunk
        except requests.exceptions.Timeout as exc:
            raise DeepSeekError("流式响应超时，请稍后重试。") from exc
        except requests.exceptions.RequestException as exc:
            raise DeepSeekError(f"读取响应出错：{exc}") from exc

    def test_connection(self) -> Tuple[bool, str]:
        """最小代价探活：非流式请求，max_tokens=1。返回 (是否成功, 中文说明)。"""
        if not self.api_key:
            return False, "尚未填写 API Key。"
        try:
            resp = requests.post(
                self.base_url,
                headers=self._headers(),
                json=self._payload(
                    [{"role": "user", "content": "ping"}],
                    temperature=0.0, stream=False, max_tokens=1,
                ),
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout:
            return False, "连接超时，请检查网络。"
        except requests.exceptions.ConnectionError:
            return False, "无法连接到服务器，请确认网络可访问 api.deepseek.com。"
        except requests.exceptions.RequestException as exc:
            return False, f"请求异常：{exc}"

        if resp.status_code == 200:
            return True, f"连接正常，模型 {self.model} 可用。"
        return False, _http_message(resp.status_code, _safe_text(resp))


# ----------------------------------------------------------------------
def _parse_chunk(data: str) -> str:
    """解析单条 SSE data 的 JSON，取出 delta.content。"""
    try:
        obj = json.loads(data)
    except ValueError:
        return ""
    choices = obj.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    content = delta.get("content")
    return content or ""


def _safe_text(resp: requests.Response) -> str:
    try:
        return resp.text[:400]
    except Exception:  # noqa: BLE001
        return ""


def _http_message(status: int, body: str) -> str:
    """按状态码给中文提示；若能取到服务端返回的错误摘要，附在后面便于排查。"""
    mapping = {
        400: "请求格式有误（400），请检查模型名与参数。",
        401: "API Key 无效或已失效（401），请到「设置」中检查后重试。",
        402: "账户余额不足（402），请先充值后再试。",
        403: "无权限访问该模型（403）。",
        404: "接口地址不存在（404），请检查 base_url。",
        429: "请求过于频繁（429），请稍后再试。",
        500: "服务器内部错误（500），请稍后重试。",
        502: "网关错误（502），请稍后重试。",
        503: "服务暂不可用（503），请稍后重试。",
    }
    base = mapping.get(status, f"请求失败（HTTP {status}）。")
    brief = " ".join((body or "").split())
    if brief:
        brief = brief[:160]
        return f"{base}（服务端：{brief}）"
    return base
