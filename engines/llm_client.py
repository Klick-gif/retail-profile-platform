"""OpenAI-compatible chat-completions SSE transport with bounded token usage."""
import json
from datetime import datetime, timezone

import httpx


class LLMError(Exception):
    pass


def normalize_base_url(value):
    try:
        url = httpx.URL(value.strip())
    except httpx.InvalidURL:
        raise ValueError('请输入有效的 HTTP 或 HTTPS API 地址') from None
    if url.scheme not in {'http', 'https'} or not url.host:
        raise ValueError('请输入有效的 HTTP 或 HTTPS API 地址')
    address = str(url)
    if url.userinfo or '?' in address or '#' in address:
        raise ValueError('API 地址不能包含凭据、查询参数或片段')
    return address.rstrip('/').removesuffix('/chat/completions').rstrip('/')


class LLMClient:
    def __init__(self, settings, store, transport=None):
        self.settings, self.store, self.transport = settings, store, transport
        try:
            self.base_url = normalize_base_url(settings.llm_base_url)
        except ValueError:
            self.base_url = ''

    def status(self):
        day = datetime.now(timezone.utc).date().isoformat()
        usage = self.store.read('state/llm_usage.json', {})
        return {'enabled': self.settings.llm_enabled, 'configured': bool(self.settings.llm_api_key),
                'mode': 'remote' if self.settings.llm_enabled and self.base_url and self.settings.llm_api_key else 'local',
                'base_url': self.base_url, 'model': self.settings.llm_model,
                'daily_token_budget': self.settings.llm_daily_token_budget,
                'reserved_tokens_today': usage.get(day, 0), 'usage_accounting': '按UTF-8字节上界与输出上限预留；中断仍计入预算',
                'max_output_tokens': self.settings.llm_max_tokens, 'timeout_seconds': self.settings.llm_timeout}

    def reserve(self, messages):
        estimate = sum(len(m['content'].encode('utf-8')) + 20 for m in messages) + self.settings.llm_max_tokens
        day = datetime.now(timezone.utc).date().isoformat()
        with self.store.lock:
            usage = self.store.read('state/llm_usage.json', {})
            if usage.get(day, 0) + estimate > self.settings.llm_daily_token_budget:
                raise LLMError('今日模型 Token 预算不足，请提高预算或改用本地分析')
            usage[day] = usage.get(day, 0) + estimate
            self.store.write('state/llm_usage.json', usage)
        return estimate

    async def stream(self, messages):
        if not self.base_url:
            raise LLMError('API 地址无效，请检查大模型配置')
        self.reserve(messages)
        payload = {'model': self.settings.llm_model, 'messages': messages, 'max_tokens': self.settings.llm_max_tokens,
                   'temperature': .4, 'stream': True, 'stream_options': {'include_usage': True}}
        try:
            async with httpx.AsyncClient(timeout=self.settings.llm_timeout, transport=self.transport) as client:
                async with client.stream('POST', self.base_url + '/chat/completions',
                                         headers={'Authorization': f'Bearer {self.settings.llm_api_key}'}, json=payload) as response:
                    if response.status_code != 200:
                        raise LLMError(f'模型服务返回 HTTP {response.status_code}，请检查密钥、模型和兼容接口配置')
                    completed = False
                    async for line in response.aiter_lines():
                        if not line.startswith('data:'):
                            continue
                        data = line[5:].strip()
                        if data == '[DONE]':
                            completed = True
                            break
                        try:
                            event = json.loads(data)
                            if event.get('error'):
                                raise LLMError('模型服务返回错误，请检查模型服务状态')
                            choices = event.get('choices', [])
                            if choices:
                                content = choices[0].get('delta', {}).get('content')
                                if content:
                                    if not isinstance(content, str):
                                        raise LLMError('模型流式响应格式无效')
                                    yield content
                                if choices[0].get('finish_reason'):
                                    completed = True
                        except (json.JSONDecodeError, AttributeError, IndexError, KeyError, TypeError) as exc:
                            raise LLMError('模型流式响应格式无效') from exc
                    if not completed:
                        raise LLMError('模型连接提前结束，回答可能不完整')
        except httpx.TimeoutException as exc:
            raise LLMError('模型调用超时，请稍后重试') from exc
        except httpx.HTTPError as exc:
            raise LLMError('无法连接模型服务，请检查网络和地址') from exc

