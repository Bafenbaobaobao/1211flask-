# -*- coding: utf-8 -*-
"""LLM 上游调用的公共客户端。

后端进程有时会继承一个已经失效的会话代理（HTTP_PROXY/HTTPS_PROXY 指向已关闭的端口），
此时 httpx 会抛 ConnectError，业务接口变成 502「模型服务调用失败」。
这里先按环境配置请求，遇到连接/代理错误时忽略环境代理直连重试一次，
既保留需要代理的网络环境，也不会被坏代理拖死。
"""
import httpx


async def post_chat_completion(url: str, headers: dict, body: dict, timeout: float) -> dict:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            return resp.json()
    except (httpx.ConnectError, httpx.ProxyError):
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            return resp.json()
