# -*- coding: utf-8 -*-
"""TTS 服务：LLM 文本 → 阿里百炼 Qwen-TTS（Dylan 北京话等音色）→ 本地 wav 文件"""
import os
import uuid
from pathlib import Path

import httpx

TTS_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
TTS_DIR = Path(__file__).resolve().parent / "data" / "tts"


async def synthesize_speech(text: str, voice: str = "Dylan") -> str:
    """合成语音并落盘，返回 wav 文件绝对路径；失败抛异常由路由层转 502"""
    key = os.getenv("BAILIAN_API_KEY") or os.getenv("DASHSCOPE_API_KEY", "")
    if not key:
        raise RuntimeError("BAILIAN_API_KEY not configured in .env")
    if len(text) > 600:
        text = text[:600]

    body = {"model": "qwen3-tts-flash",
            "input": {"text": text, "voice": voice, "language_type": "Chinese"}}
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=90) as client:
        resp = await client.post(TTS_URL, headers=headers, json=body)
        resp.raise_for_status()
        audio_url = resp.json()["output"]["audio"]["url"]
        audio = await client.get(audio_url)
        audio.raise_for_status()

    TTS_DIR.mkdir(parents=True, exist_ok=True)
    fn = TTS_DIR / f"{uuid.uuid4().hex}.wav"
    fn.write_bytes(audio.content)
    return str(fn)


def cleanup_old(days: int = 2):
    """清理过期语音文件（URL 24h 有效，本地留 2 天足够）"""
    import time
    now = time.time()
    if not TTS_DIR.exists():
        return 0
    n = 0
    for f in TTS_DIR.glob("*.wav"):
        if now - f.stat().st_mtime > days * 86400:
            f.unlink(missing_ok=True)
            n += 1
    return n
