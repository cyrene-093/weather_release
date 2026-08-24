"""天气查询插件：Markdown、按钮与天气卡片图。"""

from __future__ import annotations

import asyncio
import logging
import time

import aiohttp
from core.message.event import INTERACTION_CREATE
from core.plugin.decorators import handler

from plugins.weather.render import (
    build_buttons,
    format_help_markdown,
    format_weather_markdown,
    render_weather_card,
)
from plugins.weather.reply import reply_markdown, reply_weather_image
from plugins.weather.service import DEFAULT_CITY, REQUEST_TIMEOUT, fetch_weather

__plugin_meta__ = {
    'name': '天气查询',
    'author': '飞行漂绒',
    'description': '和风天气 API，Markdown + 按钮 + 天气卡片图',
    'version': '3.3.0',
    'license': 'MIT',
    'github': 'https://github.com/你的用户名/weather',
}

log = logging.getLogger('plugins.weather')

_P = r'(?:#|＃)?'
_BUSY: dict[str, float] = {}
_BUSY_TTL = 3.0


def _event_key(event) -> str:
    uid = str(getattr(event, 'user_id', '') or '')
    eid = str(
        getattr(event, 'event_id', '')
        or getattr(event, 'message_id', '')
        or getattr(event, 'interaction_id', '')
        or ''
    )
    et = str(getattr(event, 'event_type', '') or '')
    content = str(getattr(event, 'content', '') or '')[:80]
    return f'{uid}|{eid}|{et}|{content}'


def _acquire_busy(key: str) -> bool:
    now = time.monotonic()
    expired = [k for k, t in _BUSY.items() if now - t > _BUSY_TTL]
    for k in expired:
        _BUSY.pop(k, None)
    if key in _BUSY:
        return False
    _BUSY[key] = now
    return True


def _release_busy(key: str) -> None:
    _BUSY.pop(key, None)


async def _reply_md(event, content: str, button_city: str | None = None, *, with_image: bool = False) -> None:
    await reply_markdown(
        event,
        content,
        buttons=build_buttons(button_city, with_image=with_image),
    )


async def _query_and_reply(event, city: str, *, with_image: bool = False) -> None:
    city = (city or '').strip() or DEFAULT_CITY
    if city in {'帮助', 'help', '?'}:
        await _reply_md(event, format_help_markdown(), DEFAULT_CITY)
        return

    busy_key = f'{_event_key(event)}|{city}|img={with_image}'
    if not _acquire_busy(busy_key):
        log.debug('跳过重复天气请求: %s', busy_key)
        return

    try:
        async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
            info = await fetch_weather(session, city)

        btn_city = info.button_city
        buttons = build_buttons(btn_city, with_image=with_image)

        if with_image:
            try:
                card = await asyncio.to_thread(render_weather_card, info)
            except Exception:
                log.exception('天气卡片渲染失败 city=%s', city)
                await _reply_md(
                    event,
                    '## 图片生成失败\n\n请确认服务器已安装 Pillow 与中文字体（如 wqy-microhei）。',
                    city,
                )
                return
            await reply_weather_image(event, card, buttons=buttons)
            return

        await _reply_md(event, format_weather_markdown(info), btn_city, with_image=False)
    except ValueError as exc:
        log.info('天气查询失败 city=%s: %s', city, exc)
        await _reply_md(event, f'## 未找到天气\n\n{exc}', city)
    except (asyncio.TimeoutError, TimeoutError):
        await _reply_md(event, '## 查询超时\n\n请稍后再试。', city)
    except aiohttp.ClientError as exc:
        log.warning('天气网络失败: %s', exc)
        await _reply_md(event, '## 网络异常\n\n暂时无法获取天气，请稍后重试。', city)
    except Exception as exc:
        log.exception('天气查询异常 city=%s', city)
        await _reply_md(event, f'## 查询失败\n\n{exc}', city)
    finally:
        _release_busy(busy_key)


@handler(rf'^{_P}天气帮助$', name='#天气帮助', desc='查看天气插件用法', priority=80, block=True)
async def weather_help(event, match):
    await _reply_md(event, format_help_markdown(), DEFAULT_CITY)


@handler(rf'^{_P}今日天气$', name='#今日天气', desc='查询默认城市今日天气', priority=80, block=True)
async def today_weather(event, match):
    await _query_and_reply(event, DEFAULT_CITY, with_image=False)


@handler(
    rf'^{_P}天气图片\s*(.*)$',
    name='#天气图片',
    desc='生成天气卡片图',
    priority=80,
    block=True,
)
async def weather_image(event, match):
    await _query_and_reply(event, match.group(1), with_image=True)


@handler(
    rf'^{_P}天气(?!图片|帮助)\s*(.*)$',
    name='#天气',
    desc='查询指定城市实时天气，如：#天气 上海',
    priority=80,
    block=True,
)
async def weather_by_city(event, match):
    await _query_and_reply(event, match.group(1), with_image=False)


@handler(
    rf'^{_P}查天气(?:\s+(.+))?$',
    name='#查天气',
    desc='天气查询别名',
    priority=80,
    block=True,
)
async def weather_alias(event, match):
    await _query_and_reply(event, match.group(1) or '', with_image=False)


@handler(
    r'^weather:help$',
    name='天气帮助按钮',
    desc='处理天气帮助按钮回调',
    event_types=[INTERACTION_CREATE],
    priority=90,
    block=True,
)
async def weather_help_button(event, match):
    event.set_callback_code(0)
    await _reply_md(event, format_help_markdown(), DEFAULT_CITY)


@handler(
    r'^weather:city:(.+)$',
    name='天气城市按钮',
    desc='处理城市快捷按钮回调',
    event_types=[INTERACTION_CREATE],
    priority=90,
    block=True,
)
async def weather_city_button(event, match):
    event.set_callback_code(0)
    event.set_ack_timeout(8)
    await _query_and_reply(event, match.group(1), with_image=False)


@handler(
    r'^weather:img:(.+)$',
    name='天气图片按钮',
    desc='按钮切换天气卡片图',
    event_types=[INTERACTION_CREATE],
    priority=90,
    block=True,
)
async def weather_image_button(event, match):
    event.set_callback_code(0)
    event.set_ack_timeout(12)
    await _query_and_reply(event, match.group(1), with_image=True)


@handler(
    r'^mc:weather:help$',
    name='菜单卡天气帮助按钮',
    desc='兼容 menu_card 旧按钮',
    event_types=[INTERACTION_CREATE],
    priority=90,
    block=True,
)
async def mc_weather_help_button(event, match):
    event.set_callback_code(0)
    await _reply_md(event, format_help_markdown(), DEFAULT_CITY)


@handler(
    r'^mc:weather:city:(.+)$',
    name='菜单卡天气城市按钮',
    desc='兼容 menu_card 旧按钮',
    event_types=[INTERACTION_CREATE],
    priority=90,
    block=True,
)
async def mc_weather_city_button(event, match):
    event.set_callback_code(0)
    event.set_ack_timeout(8)
    await _query_and_reply(event, match.group(1), with_image=False)
