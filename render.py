"""天气 Markdown 文案与天气卡片图渲染。"""

from __future__ import annotations

import io
import math
from typing import Any

from plugins.weather.font_loader import load_font
from plugins.weather.service import (
    DATA_SOURCE,
    AstronomyInfo,
    LifeIndex,
    WeatherInfo,
    clothing_advice,
    format_obs_time,
    visibility_text,
    weather_icon_emoji,
    weather_label,
    wind_direction_text,
)

_CARD_W = 720
_CARD_H = 1520


def build_buttons(city: str | None = None, *, with_image: bool = False) -> list[list[dict[str, Any]]]:
    target = (city or '北京').strip() or '北京'
    rows: list[list[dict[str, Any]]] = [
        [
            {'text': '帮助', 'data': 'weather:help', 'type': 1, 'style': 4},
            {'text': '刷新', 'data': f'weather:city:{target}', 'type': 1, 'style': 0},
        ],
        [
            {'text': '北京', 'data': 'weather:city:北京', 'type': 1, 'style': 0},
            {'text': '上海', 'data': 'weather:city:上海', 'type': 1, 'style': 0},
            {'text': '今日天气', 'data': '今日天气', 'type': 2, 'enter': True, 'style': 3},
        ],
    ]
    if not with_image:
        rows[0].append({'text': '图片', 'data': f'weather:img:{target}', 'type': 1, 'style': 2})
        rows.append([
            {'text': '生成图片', 'data': f'天气图片 {target}', 'type': 2, 'enter': True, 'style': 2},
        ])
    else:
        rows[0].append({'text': '文字', 'data': f'weather:city:{target}', 'type': 1, 'style': 2})
    return rows


def format_help_markdown() -> str:
    return '\n'.join([
        '## 天气查询',
        '──────────────',
        '**文字** `天气` `天气 上海` `天气 河南安阳`',
        '**图片** `天气图片 杭州`',
        '**帮助** `天气帮助`',
        '',
        '含实况、生活指数、空气质量、日出日落与月相。',
        f'数据来源：{DATA_SOURCE}',
    ])


def _fmt_temp(v: float | None) -> str:
    return f'{v:.0f}°C' if v is not None else '--'


def _fmt_pct(v: float | None) -> str:
    return f'{v:.0f}%' if v is not None else '--'


def _has_air(info: WeatherInfo) -> bool:
    return bool(info.air_aqi or info.air_pm25 or info.air_pm10)


def _weather_title(info: WeatherInfo) -> str:
    raw = (info.display_name or '').strip()
    name = raw.split('·')[0].strip() if raw else ''
    return f'{name or raw or "天气"}天气'


def _format_air_plain(info: WeatherInfo) -> list[str]:
    if not _has_air(info):
        return []
    lines = ['', '空气质量']
    if info.air_aqi:
        line = f'AQI {info.air_aqi} {info.air_category}'
        if info.air_primary:
            line += f'（首要 {info.air_primary}）'
        lines.append(line)
    parts: list[str] = []
    if info.air_pm25:
        parts.append(f'PM2.5 {info.air_pm25}')
    if info.air_pm10:
        parts.append(f'PM10 {info.air_pm10}')
    if info.air_o3:
        parts.append(f'O₃ {info.air_o3}')
    if info.air_no2:
        parts.append(f'NO₂ {info.air_no2}')
    if info.air_so2:
        parts.append(f'SO₂ {info.air_so2}')
    if info.air_co:
        parts.append(f'CO {info.air_co}')
    if parts:
        lines.append(' · '.join(parts))
    return lines


def _format_indices_plain(info: WeatherInfo) -> list[str]:
    if not info.life_indices:
        return []
    lines = ['', '生活指数']
    for idx in info.life_indices:
        head = idx.name
        if idx.category:
            head += f' {idx.category}'
        if idx.text:
            lines.append(f'{head}：{idx.text}')
        else:
            lines.append(head)
    return lines


def _format_astronomy_plain(info: WeatherInfo) -> list[str]:
    astro = info.astronomy
    if not astro:
        return []
    parts: list[str] = []
    if astro.sunrise or astro.sunset:
        parts.append(f'日出 {astro.sunrise or "--"} · 日落 {astro.sunset or "--"}')
    if astro.moonrise or astro.moonset:
        parts.append(f'月出 {astro.moonrise or "--"} · 月落 {astro.moonset or "--"}')
    if astro.moon_phase:
        moon = astro.moon_phase
        if astro.moon_illumination:
            moon += f'（照明 {astro.moon_illumination}%）'
        parts.append(f'月相 {moon}')
    if not parts:
        return []
    return ['', '天文', ' · '.join(parts)]


def format_weather_plain(info: WeatherInfo) -> str:
    condition, _ = weather_label(info.weather_code, info.weather_text)
    temp = _fmt_temp(info.temperature)
    feels = _fmt_temp(info.feels_like)
    humidity = _fmt_pct(info.humidity)
    wind_speed = f'{info.wind_speed:.0f} km/h' if info.wind_speed is not None else '--'
    wind_dir = wind_direction_text(info.wind_direction, info.wind_text)
    wind_scale = info.wind_scale or '--'
    pressure = f'{info.pressure:.0f} hPa' if info.pressure is not None else '--'
    precip = f'{info.precipitation:.1f} mm' if info.precipitation is not None else '0 mm'
    cloud = _fmt_pct(info.cloud_cover)
    vis = visibility_text(info.visibility)
    advice = clothing_advice(info.temperature, info.weather_text, info.wind_speed)
    obs = info.observed_at_show or format_obs_time(info.observed_at)

    lines = [
        info.display_name,
        f'{condition} {temp} 体感 {feels}',
    ]

    if info.tem_day or info.tem_night:
        day_part = f'白天 {info.daily_text_day or condition}' if info.daily_text_day else ''
        night_part = f'夜间 {info.daily_text_night}' if info.daily_text_night else ''
        lines.append(f'今日 {info.tem_day or "-"}° ~ {info.tem_night or "-"}°')
        if day_part or night_part:
            lines.append(f'{day_part}  {night_part}'.strip())

    lines.extend([
        '',
        '实况',
        f'湿度 {humidity} · 云量 {cloud} · 降水 {precip}',
        f'风向 {wind_dir} · 风力 {wind_scale}级 · 风速 {wind_speed}',
        f'能见度 {vis} · 气压 {pressure}',
    ])

    lines.extend(_format_air_plain(info))
    lines.extend(_format_astronomy_plain(info))
    lines.extend(_format_indices_plain(info))

    lines.extend([
        '',
        '短时预报',
        info.forecast_summary,
        '',
        f'穿衣：{advice}',
        '',
        f'更新 {obs} · 数据来源 {DATA_SOURCE}',
    ])
    return '\n'.join(lines)


def _format_air_markdown(info: WeatherInfo) -> list[str]:
    if not _has_air(info):
        return []
    lines = ['', '**空气质量**']
    if info.air_aqi:
        line = f'- AQI **{info.air_aqi}** {info.air_category}'
        if info.air_primary:
            line += f'（首要 {info.air_primary}）'
        lines.append(line)
    parts: list[str] = []
    if info.air_pm25:
        parts.append(f'PM2.5 {info.air_pm25}')
    if info.air_pm10:
        parts.append(f'PM10 {info.air_pm10}')
    if info.air_o3:
        parts.append(f'O₃ {info.air_o3}')
    if info.air_no2:
        parts.append(f'NO₂ {info.air_no2}')
    if info.air_so2:
        parts.append(f'SO₂ {info.air_so2}')
    if info.air_co:
        parts.append(f'CO {info.air_co}')
    if parts:
        lines.append(f'- {" · ".join(parts)}')
    return lines


def _format_indices_markdown(info: WeatherInfo) -> list[str]:
    if not info.life_indices:
        return []
    lines = ['', '**生活指数**']
    for idx in info.life_indices:
        head = idx.name
        if idx.category:
            head += f' **{idx.category}**'
        if idx.text:
            lines.append(f'- {head}：{idx.text}')
        else:
            lines.append(f'- {head}')
    return lines


def _format_astronomy_markdown(info: WeatherInfo) -> list[str]:
    astro = info.astronomy
    if not astro:
        return []
    parts: list[str] = []
    if astro.sunrise or astro.sunset:
        parts.append(f'日出 {astro.sunrise or "--"} · 日落 {astro.sunset or "--"}')
    if astro.moonrise or astro.moonset:
        parts.append(f'月出 {astro.moonrise or "--"} · 月落 {astro.moonset or "--"}')
    if astro.moon_phase:
        moon = astro.moon_phase
        if astro.moon_illumination:
            moon += f'（照明 {astro.moon_illumination}%）'
        parts.append(f'月相 {moon}')
    if not parts:
        return []
    return ['', '**天文**', f'- {" · ".join(parts)}']


def format_weather_markdown(info: WeatherInfo) -> str:
    title = _weather_title(info)
    body = format_weather_plain(info)
    return f'### {title}\n\n```\n{body}\n```'


def _load_font(size: int, bold: bool = False):
    return load_font(size, bold=bold)


def _wrap_text(text: str, font, max_width: float) -> list[str]:
    lines: list[str] = []
    line = ''
    for ch in text:
        test = line + ch
        if font.getlength(test) <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = ch
    if line:
        lines.append(line)
    return lines or ['']


def _draw_panel(draw, box: tuple[int, int, int, int], fill=(255, 255, 255, 230), radius: int = 18) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def _draw_weather_icon(draw, cx: int, cy: int, icon: str, weather_text: str, scale: float = 1.0) -> None:
    code = str(icon or '')
    wt = weather_text or ''
    r = int(52 * scale)
    lw = max(3, int(4 * scale))
    if code in ('100', '150') or '晴' in wt:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 210, 80, 255))
        for i in range(8):
            ang = i * math.pi / 4
            draw.line(
                (cx + math.cos(ang) * (r + 10), cy + math.sin(ang) * (r + 10),
                 cx + math.cos(ang) * (r + 26), cy + math.sin(ang) * (r + 26)),
                fill=(255, 230, 120, 220), width=lw,
            )
        return
    if code.startswith('3') or '雨' in wt or '雷' in wt:
        draw.ellipse((cx - int(62 * scale), cy - int(22 * scale), cx + int(12 * scale), cy + int(34 * scale)),
                     fill=(220, 230, 245, 250))
        draw.ellipse((cx - int(24 * scale), cy - int(44 * scale), cx + int(48 * scale), cy + int(20 * scale)),
                     fill=(245, 248, 255, 255))
        for ox in (-28, 0, 26):
            draw.line((cx + ox, cy + int(36 * scale), cx + ox - 5, cy + int(60 * scale)),
                      fill=(120, 170, 240, 255), width=lw)
        return
    if code.startswith('4') or '雪' in wt:
        draw.ellipse((cx - int(56 * scale), cy - int(36 * scale), cx + int(56 * scale), cy + int(44 * scale)),
                     fill=(245, 250, 255, 255))
        for ang in range(0, 360, 60):
            rad = math.radians(ang)
            draw.line(
                (cx, cy, cx + math.cos(rad) * int(32 * scale), cy + math.sin(rad) * int(32 * scale)),
                fill=(180, 210, 255, 255), width=lw,
            )
        return
    draw.ellipse((cx - int(58 * scale), cy - int(24 * scale), cx + int(10 * scale), cy + int(38 * scale)),
                 fill=(255, 255, 255, 245))
    draw.ellipse((cx - int(20 * scale), cy - int(46 * scale), cx + int(50 * scale), cy + int(18 * scale)),
                 fill=(250, 252, 255, 255))


def _draw_section_title(draw, x: int, y: int, title: str, font) -> None:
    draw.text((x, y), title, font=font, fill=(50, 65, 95, 255))


def _draw_text_block(
    draw,
    x: int,
    y: int,
    text: str,
    font,
    max_width: float,
    line_h: int,
    max_lines: int,
    bottom: int,
) -> int:
    ty = y
    for line in _wrap_text(text, font, max_width):
        if ty + line_h > bottom:
            break
        draw.text((x, ty), line, font=font, fill=(70, 85, 110, 255))
        ty += line_h
        if ty - y >= max_lines * line_h:
            break
    return ty


def _draw_indices_grid(
    draw,
    x0: int,
    y0: int,
    w: int,
    h: int,
    indices: list[LifeIndex],
    font_title,
    font_body,
    font_small,
) -> None:
    if not indices:
        return
    _draw_panel(draw, (x0, y0, x0 + w, y0 + h), fill=(245, 248, 255, 255), radius=16)
    _draw_section_title(draw, x0 + 16, y0 + 12, '生活指数', font_title)
    gap = 10
    cols = 2
    rows = (len(indices) + cols - 1) // cols
    cell_w = (w - gap * (cols + 1)) // cols
    cell_h = max(72, (h - 52 - gap * (rows + 1)) // max(rows, 1))
    for i, idx in enumerate(indices[:6]):
        col, row = i % cols, i // cols
        bx = x0 + gap + col * (cell_w + gap)
        by = y0 + 48 + row * (cell_h + gap)
        _draw_panel(draw, (bx, by, bx + cell_w, by + cell_h), fill=(255, 255, 255, 255), radius=12)
        label = idx.name
        if idx.category:
            label += f' · {idx.category}'
        draw.text((bx + 10, by + 8), label[:14], font=font_body, fill=(40, 55, 80, 255))
        tip = (idx.text or '').strip()
        if tip:
            for j, line in enumerate(_wrap_text(tip, font_small, cell_w - 20)[:2]):
                draw.text((bx + 10, by + 36 + j * 22), line, font=font_small, fill=(100, 115, 140, 255))


def _draw_air_panel(
    draw,
    x0: int,
    y0: int,
    w: int,
    h: int,
    info: WeatherInfo,
    font_title,
    font_body,
) -> None:
    _draw_panel(draw, (x0, y0, x0 + w, y0 + h), fill=(245, 248, 255, 255), radius=16)
    _draw_section_title(draw, x0 + 16, y0 + 12, '空气质量', font_title)
    head = f'AQI {info.air_aqi or "--"} {info.air_category}'
    if info.air_primary:
        head += f' · 首要 {info.air_primary}'
    draw.text((x0 + 16, y0 + 48), head[:42], font=font_body, fill=(40, 55, 80, 255))
    pols: list[str] = []
    if info.air_pm25:
        pols.append(f'PM2.5 {info.air_pm25}')
    if info.air_pm10:
        pols.append(f'PM10 {info.air_pm10}')
    if info.air_o3:
        pols.append(f'O₃ {info.air_o3}')
    if info.air_no2:
        pols.append(f'NO₂ {info.air_no2}')
    if info.air_so2:
        pols.append(f'SO₂ {info.air_so2}')
    if info.air_co:
        pols.append(f'CO {info.air_co}')
    if pols:
        line1 = ' · '.join(pols[:3])
        line2 = ' · '.join(pols[3:]) if len(pols) > 3 else ''
        draw.text((x0 + 16, y0 + 84), line1[:38], font=font_body, fill=(70, 85, 110, 255))
        if line2:
            draw.text((x0 + 16, y0 + 112), line2[:38], font=font_body, fill=(70, 85, 110, 255))


def _draw_astronomy_panel(
    draw,
    x0: int,
    y0: int,
    w: int,
    h: int,
    astro: AstronomyInfo,
    font_title,
    font_body,
) -> None:
    _draw_panel(draw, (x0, y0, x0 + w, y0 + h), fill=(245, 248, 255, 255), radius=16)
    _draw_section_title(draw, x0 + 16, y0 + 12, '天文', font_title)
    sun = f'日出 {astro.sunrise or "--"}  日落 {astro.sunset or "--"}'
    moon = f'月出 {astro.moonrise or "--"}  月落 {astro.moonset or "--"}'
    phase = astro.moon_phase or '--'
    if astro.moon_illumination:
        phase += f'（照明 {astro.moon_illumination}%）'
    draw.text((x0 + 16, y0 + 48), sun[:40], font=font_body, fill=(40, 55, 80, 255))
    draw.text((x0 + 16, y0 + 80), moon[:40], font=font_body, fill=(70, 85, 110, 255))
    draw.text((x0 + 16, y0 + 112), f'月相 {phase}'[:40], font=font_body, fill=(70, 85, 110, 255))


def render_weather_card(info: WeatherInfo) -> bytes:
    from PIL import Image, ImageDraw

    w, h = _CARD_W, _CARD_H
    pad = 24
    inner_x = pad + 16
    inner_right = w - pad - 16
    content_w = inner_right - inner_x
    footer_h = 48

    bg_top = (72, 118, 198)
    bg_bot = (38, 62, 110)
    img = Image.new('RGB', (w, h), bg_top)
    px = img.load()
    for y_px in range(h):
        t = y_px / max(h - 1, 1)
        for x_px in range(w):
            px[x_px, y_px] = (
                int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t),
                int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t),
                int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t),
            )

    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, 'RGBA')
    _draw_panel(draw, (pad, 16, w - pad, h - 16), fill=(255, 255, 255, 240), radius=22)

    font_title = _load_font(40, bold=True)
    font_h1 = _load_font(88, bold=True)
    font_sub = _load_font(30)
    font_body = _load_font(26)
    font_small = _load_font(22)

    condition, _ = weather_label(info.weather_code, info.weather_text)
    temp = f'{info.temperature:.0f}' if info.temperature is not None else '--'
    feels = f'{info.feels_like:.0f}' if info.feels_like is not None else '--'

    y = 36
    draw.text((inner_x, y), info.display_name, font=font_title, fill=(35, 45, 70, 255))
    _draw_weather_icon(draw, inner_right - 68, y + 40, info.icon, info.weather_text)

    y += 52
    draw.text((inner_x, y), condition, font=font_sub, fill=(90, 105, 135, 255))
    y += 44
    draw.text((inner_x, y), f'{temp}°C', font=font_h1, fill=(30, 45, 80, 255))
    y += 100
    draw.text(
        (inner_x, y),
        f'体感 {feels}°C   湿度 {_fmt_pct(info.humidity)}   今日 {info.tem_day or "-"}~{info.tem_night or "-"}°',
        font=font_body,
        fill=(70, 85, 110, 255),
    )

    wind_dir = wind_direction_text(info.wind_direction, info.wind_text)
    wind_spd = f'{info.wind_speed:.0f} km/h' if info.wind_speed is not None else '--'
    vis = visibility_text(info.visibility).split('（')[0]
    pressure = f'{info.pressure:.0f} hPa' if info.pressure is not None else '--'
    precip = f'{info.precipitation:.1f} mm' if info.precipitation is not None else '0 mm'

    grid_y = y + 40
    gap = 12
    ch = 104
    cw = (content_w - gap) // 2
    metrics = [
        ('风向风力', f'{wind_dir} {info.wind_scale or "-"}级'),
        ('风速', wind_spd),
        ('能见度', vis),
        ('气压', pressure),
        ('降水', precip),
        ('云量', _fmt_pct(info.cloud_cover)),
    ]
    for i, (label, value) in enumerate(metrics):
        col, row = i % 2, i // 2
        bx0 = inner_x + col * (cw + gap)
        by0 = grid_y + row * (ch + gap)
        _draw_panel(draw, (bx0, by0, bx0 + cw, by0 + ch), fill=(245, 248, 255, 255), radius=14)
        draw.text((bx0 + 14, by0 + 12), label, font=font_small, fill=(120, 130, 150, 255))
        draw.text((bx0 + 14, by0 + 44), value[:16], font=font_body, fill=(40, 55, 80, 255))

    sec_y = grid_y + 3 * (ch + gap) + 8
    bottom_limit = h - pad - footer_h
    line_h = 28

    # 短时预报
    forecast_h = 118
    _draw_panel(draw, (inner_x, sec_y, inner_right, sec_y + forecast_h), fill=(245, 248, 255, 255), radius=16)
    _draw_section_title(draw, inner_x + 16, sec_y + 12, '短时预报', font_sub)
    _draw_text_block(
        draw, inner_x + 16, sec_y + 50, info.forecast_summary,
        font_body, content_w - 32, line_h, 2, sec_y + forecast_h - 8,
    )
    sec_y += forecast_h + 10

    # 生活指数
    if info.life_indices:
        idx_h = 200 if len(info.life_indices) > 4 else 168
        _draw_indices_grid(
            draw, inner_x, sec_y, content_w, idx_h,
            info.life_indices, font_sub, font_body, font_small,
        )
        sec_y += idx_h + 10

    # 空气质量
    if _has_air(info):
        air_h = 132 if (info.air_pm25 or info.air_pm10) else 96
        _draw_air_panel(draw, inner_x, sec_y, content_w, air_h, info, font_sub, font_body)
        sec_y += air_h + 10

    # 天文
    if info.astronomy and (info.astronomy.sunrise or info.astronomy.moon_phase):
        astro_h = 148
        _draw_astronomy_panel(draw, inner_x, sec_y, content_w, astro_h, info.astronomy, font_sub, font_body)
        sec_y += astro_h + 10

    # 穿衣建议（填满剩余空间）
    advice_h = max(100, bottom_limit - sec_y)
    advice = clothing_advice(info.temperature, info.weather_text, info.wind_speed)
    _draw_panel(draw, (inner_x, sec_y, inner_right, sec_y + advice_h), fill=(245, 248, 255, 255), radius=16)
    _draw_section_title(draw, inner_x + 16, sec_y + 12, '穿衣建议', font_sub)
    _draw_text_block(
        draw, inner_x + 16, sec_y + 50, advice,
        font_body, content_w - 32, line_h, 3, sec_y + advice_h - 8,
    )

    obs = info.observed_at_show or format_obs_time(info.observed_at)
    footer = f'更新 {obs}  ·  数据来源 {DATA_SOURCE}'
    draw.text((inner_x, h - pad - 32), footer, font=font_small, fill=(130, 145, 170, 255))

    composed = Image.alpha_composite(img.convert('RGBA'), overlay)
    buf = io.BytesIO()
    composed.convert('RGB').save(buf, format='PNG', optimize=True)
    return buf.getvalue()
