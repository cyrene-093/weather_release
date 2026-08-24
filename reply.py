"""天气回复：Markdown / 图床图片卡片。"""

from __future__ import annotations

import io
import logging
import struct
from typing import Any

from core.application import get_app

log = logging.getLogger('plugins.weather')


def _at_user(event) -> str:
    uid = str(getattr(event, 'user_id', '') or '').strip()
    return f'<@{uid}>' if uid else ''


def _png_size(data: bytes) -> tuple[int, int]:
    if len(data) >= 24 and data[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', data[16:24])
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        return im.size
    except Exception:
        return (720, 1240)


async def _upload_image(event, image: bytes, filename: str = 'weather_card.png') -> str | None:
    app = get_app()
    mm = app.module_manager if app else None
    hosting = mm.get('image_hosting') if mm else None
    if not hosting:
        return None
    bot = app.get_bot(event.appid) if app else None
    token_mgr = getattr(bot, 'token_manager', None) if bot else None
    try:
        return await hosting.upload_any(image, filename, token_manager=token_mgr)
    except Exception:
        log.exception('天气图床上传失败')
        return None


async def reply_markdown(
    event,
    content: str,
    *,
    buttons: list[list[dict[str, Any]]] | None = None,
    mention: bool = True,
) -> None:
    head = _at_user(event) if mention else ''
    text = f'{head}\n{content}' if head else content
    await event.reply(
        text,
        buttons=buttons,
        msg_type=2,
        skip_suffix=True,
    )


async def reply_weather_image(
    event,
    image: bytes,
    *,
    caption: str = '',
    buttons: list[list[dict[str, Any]]] | None = None,
) -> None:
    """优先图床 Markdown 图片（可带按钮），失败则直发二进制图。"""
    url = await _upload_image(event, image, 'weather_card.png')
    if url:
        w, h = _png_size(image)
        head = _at_user(event)
        md = f'![天气卡片 #{w}px #{h}px]({url})'
        if caption:
            md = f'{caption}\n{md}'
        if head:
            md = f'{head}\n{md}'
        await event.reply(
            md,
            buttons=buttons,
            msg_type=2,
            skip_suffix=True,
            force_verify_image_resource=True,
        )
        return

    head = _at_user(event)
    cap = caption or ''
    if head:
        cap = f'{head}\n{cap}' if cap else head
    try:
        await event.reply_image(image, cap)
    except Exception:
        log.exception('天气图片直发失败')
        raise
