"""和风天气 QWeather API + 中国城市名解析。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import aiohttp

DEFAULT_CITY = '北京'
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)
DATA_SOURCE = '和风天气'
DATA_SOURCE_URL = 'https://www.qweather.com'

_PLUGIN_DIR = Path(__file__).resolve().parent
_HINT_PATH = _PLUGIN_DIR / 'cities_hint.json'
_CONFIG_PATH = _PLUGIN_DIR / 'config.json'

_PROVINCE_SUFFIX = re.compile(r'(省|市|自治区|壮族自治区|回族自治区|维吾尔自治区)$')

# 和风天气图标码 → 展示用 emoji（Markdown）
_ICON_EMOJI: dict[str, str] = {
    '100': '☀️', '150': '🌙',
    '101': '🌤️', '102': '⛅', '103': '🌥️', '104': '☁️',
    '300': '🌦️', '301': '🌧️', '302': '⛈️', '303': '⛈️', '304': '⛈️',
    '305': '🌧️', '306': '🌧️', '307': '🌧️', '308': '🌧️', '309': '🌦️',
    '310': '🌧️', '311': '🌧️', '312': '🌧️', '313': '🌧️', '314': '🌦️',
    '315': '🌧️', '316': '🌧️', '317': '🌧️', '318': '🌧️', '350': '🌧️',
    '351': '🌧️', '399': '🌧️',
    '400': '🌨️', '401': '🌨️', '402': '❄️', '403': '❄️', '404': '🌨️',
    '405': '🌨️', '406': '🌨️', '407': '🌨️', '408': '🌨️', '409': '🌨️',
    '410': '🌨️', '456': '🌨️', '457': '🌨️', '499': '🌨️',
    '500': '🌫️', '501': '🌫️', '502': '😷', '503': '🌫️', '504': '🌫️',
    '507': '🌪️', '508': '🌪️', '509': '🌫️', '510': '🌫️', '511': '🌫️',
    '512': '🌫️', '513': '🌫️', '514': '🌫️', '515': '🌫️',
}


@dataclass
class HourForecast:
    time: str
    precipitation_mm: float | None = None
    precipitation_probability: float | None = None
    weather_code: int | None = None
    weather_text: str = ''
    temperature: float | None = None


@dataclass
class LifeIndex:
    type_id: str
    name: str
    level: str = ''
    category: str = ''
    text: str = ''


@dataclass
class AstronomyInfo:
    sunrise: str = ''
    sunset: str = ''
    moonrise: str = ''
    moonset: str = ''
    moon_phase: str = ''
    moon_illumination: str = ''


@dataclass
class WeatherInfo:
    city_query: str
    button_city: str
    display_name: str
    location_id: str
    adm1: str
    adm2: str
    latitude: float
    longitude: float
    timezone: str
    temperature: float | None
    feels_like: float | None
    humidity: float | None
    weather_code: int | None
    weather_text: str
    icon: str
    wind_speed: float | None
    wind_direction: float | None
    wind_scale: str
    visibility: float | None
    pressure: float | None
    cloud_cover: float | None
    precipitation: float | None
    dew_point: float | None
    observed_at: str
    observed_at_show: str = ''
    wind_text: str = ''
    tem_day: str = ''
    tem_night: str = ''
    daily_text_day: str = ''
    daily_text_night: str = ''
    air_aqi: str = ''
    air_category: str = ''
    air_primary: str = ''
    air_pm25: str = ''
    air_pm10: str = ''
    air_no2: str = ''
    air_so2: str = ''
    air_co: str = ''
    air_o3: str = ''
    uv_index: str = ''
    life_indices: list[LifeIndex] = field(default_factory=list)
    astronomy: AstronomyInfo | None = None
    next_hour: HourForecast | None = None
    next_hours: list[HourForecast] = field(default_factory=list)
    forecast_summary: str = '暂无短时预报'
    data_source: str = DATA_SOURCE
    data_source_url: str = DATA_SOURCE_URL


def _load_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _load_config() -> dict:
    cfg = _load_json(_CONFIG_PATH)
    return {
        'api_key': str(cfg.get('api_key') or cfg.get('key') or '').strip(),
        'api_host': str(cfg.get('api_host') or '').strip().rstrip('/'),
        'default_city': str(cfg.get('default_city') or DEFAULT_CITY).strip() or DEFAULT_CITY,
        'hours_enabled': bool(cfg.get('hours_enabled', True)),
        'air_enabled': bool(cfg.get('air_enabled', True)),
        'indices_enabled': bool(cfg.get('indices_enabled', True)),
        'astronomy_enabled': bool(cfg.get('astronomy_enabled', True)),
    }


def _load_hints() -> tuple[dict[str, str], dict[str, str]]:
    data = _load_json(_HINT_PATH)
    provinces = data.get('provinces') if isinstance(data.get('provinces'), dict) else {}
    ambiguous = data.get('ambiguous') if isinstance(data.get('ambiguous'), dict) else {}
    return (
        {str(k).strip(): str(v).strip() for k, v in provinces.items() if str(k).strip()},
        {str(k).strip(): str(v).strip() for k, v in ambiguous.items() if str(k).strip()},
    )


def _norm_province(name: str) -> str:
    return _PROVINCE_SUFFIX.sub('', (name or '').strip())


def resolve_city_query(raw: str) -> tuple[str, str | None]:
    text = (raw or '').strip()
    if not text:
        return DEFAULT_CITY, None

    provinces_map, ambiguous = _load_hints()

    for prov in sorted(provinces_map.keys(), key=len, reverse=True):
        if text.startswith(prov) and len(text) > len(prov):
            city_part = text[len(prov):].strip()
            if city_part:
                return city_part, _norm_province(prov)

    for sep in (' ', '·', '-', '，', ','):
        if sep in text:
            parts = [p.strip() for p in text.split(sep) if p.strip()]
            if len(parts) == 2:
                a, b = parts[0], parts[1]
                if a in provinces_map or _norm_province(a) in provinces_map or a.endswith('省'):
                    return b, _norm_province(a)
                if b in provinces_map or _norm_province(b) in provinces_map or b.endswith('省'):
                    return a, _norm_province(b)

    if text in provinces_map:
        return provinces_map[text], _norm_province(text)

    norm = _norm_province(text)
    if norm in provinces_map:
        return provinces_map[norm], norm

    if text in ambiguous:
        return text, ambiguous[text]

    return text, None


def weather_icon_emoji(icon: str | int | None, weather_text: str = '') -> str:
    code = str(icon or '').strip()
    if code in _ICON_EMOJI:
        return _ICON_EMOJI[code]
    wt = weather_text or ''
    if any(x in wt for x in ('雨', '雷')):
        return '🌧️'
    if any(x in wt for x in ('雪', '冰')):
        return '🌨️'
    if any(x in wt for x in ('云', '阴')):
        return '☁️'
    if any(x in wt for x in ('雾', '霾')):
        return '🌫️'
    if '晴' in wt:
        return '☀️'
    return '🌡️'


def weather_label(code: int | None, text: str = '') -> tuple[str, str]:
    label = (text or '').strip() or '未知'
    return label, weather_icon_emoji(str(int(code)) if code is not None else '', label)


def wind_direction_text(degree: float | None, wind_text: str = '') -> str:
    if wind_text:
        return wind_text
    if degree is None:
        return '未知'
    dirs = ['北', '东北', '东', '东南', '南', '西南', '西', '西北']
    idx = int((float(degree) + 22.5) // 45) % 8
    return f'{dirs[idx]}风'


def visibility_text(raw: str | float | None) -> str:
    if raw is None:
        return '未知'
    try:
        km = float(str(raw).replace('km', '').strip())
    except ValueError:
        return str(raw)
    if km >= 20:
        level = '极好'
    elif km >= 10:
        level = '良好'
    elif km >= 5:
        level = '一般'
    elif km >= 2:
        level = '较差'
    else:
        level = '很差'
    return f'{km:.1f} km（{level}）'


def format_obs_time(raw: str) -> str:
    text = (raw or '').strip()
    if not text:
        return '刚刚'
    try:
        if 'T' in text:
            dt = datetime.fromisoformat(text.replace('Z', '+00:00'))
            return dt.strftime('%m-%d %H:%M')
    except ValueError:
        pass
    return text[:16]


def format_clock_time(raw: str) -> str:
    """天文时间 ISO → HH:MM。"""
    text = (raw or '').strip()
    if not text:
        return '--'
    if 'T' in text:
        part = text.split('T', 1)[1]
        return part[:5] if len(part) >= 5 else part
    return text[:5]


def _today_yyyymmdd() -> str:
    return datetime.now().strftime('%Y%m%d')


def _life_index_from_api(item: dict) -> LifeIndex | None:
    if not isinstance(item, dict):
        return None
    name = str(item.get('name') or '').strip()
    if not name:
        return None
    return LifeIndex(
        type_id=str(item.get('type') or ''),
        name=name,
        level=str(item.get('level') or ''),
        category=str(item.get('category') or ''),
        text=str(item.get('text') or '').strip(),
    )


async def _fetch_life_indices(
    session: aiohttp.ClientSession,
    host: str,
    api_key: str,
    location_id: str,
) -> list[LifeIndex]:
    # 运动/洗车/穿衣/感冒/紫外线/舒适度/旅游
    data = await _qw_get(
        session, host, 'v7/indices/1d', api_key,
        {
            'location': location_id,
            'type': '1,2,3,4,5,8,9',
            'lang': 'zh',
        },
    )
    daily = data.get('daily') or []
    if not isinstance(daily, list):
        return []
    out: list[LifeIndex] = []
    for item in daily:
        li = _life_index_from_api(item)
        if li:
            out.append(li)
    return out


async def _fetch_astronomy(
    session: aiohttp.ClientSession,
    host: str,
    api_key: str,
    location_id: str,
) -> AstronomyInfo:
    date = _today_yyyymmdd()
    info = AstronomyInfo()
    sun = await _qw_get(
        session, host, 'v7/astronomy/sun', api_key,
        {'location': location_id, 'date': date},
    )
    info.sunrise = format_clock_time(str(sun.get('sunrise') or ''))
    info.sunset = format_clock_time(str(sun.get('sunset') or ''))

    moon = await _qw_get(
        session, host, 'v7/astronomy/moon', api_key,
        {'location': location_id, 'date': date},
    )
    info.moonrise = format_clock_time(str(moon.get('moonrise') or ''))
    info.moonset = format_clock_time(str(moon.get('moonset') or ''))
    phases = moon.get('moonPhase') or []
    if isinstance(phases, list) and phases:
        # 取当前时刻附近月相（列表中部条目通常最接近白天）
        pick = phases[len(phases) // 2] if isinstance(phases[len(phases) // 2], dict) else phases[0]
        if isinstance(pick, dict):
            info.moon_phase = str(pick.get('name') or '')
            illum = pick.get('illumination')
            info.moon_illumination = str(illum) if illum is not None else ''
    return info


def clothing_advice(temp: float | None, weather_text: str = '', wind: float | None = None) -> str:
    if temp is None:
        return '请根据体感适时增减衣物。'
    t = float(temp)
    if t < 0:
        advice = '严寒，羽绒服 + 保暖内搭 + 围巾手套'
    elif t < 8:
        advice = '寒冷，棉服或厚外套'
    elif t < 15:
        advice = '偏凉，夹克或风衣'
    elif t < 20:
        advice = '微凉，长袖或薄外套'
    elif t < 26:
        advice = '舒适，短袖或薄长袖'
    elif t < 32:
        advice = '偏热，透气短袖，注意防晒'
    else:
        advice = '炎热，防暑降温，少暴晒'

    extras: list[str] = []
    wt = weather_text or ''
    if any(x in wt for x in ('雨', '雷')):
        extras.append('记得带伞')
    if any(x in wt for x in ('雪', '冰')):
        extras.append('注意防滑')
    if wind is not None and float(wind) >= 30:
        extras.append('风力较大')
    if extras:
        advice = f'{advice}，{"，".join(extras)}'
    return advice


def _parse_num(raw: str | float | int | None) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip().replace('%', '').replace('级', '').strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _hour_from_qweather(item: dict) -> HourForecast:
    time_str = str(item.get('fxTime') or '')
    return HourForecast(
        time=time_str,
        precipitation_mm=_parse_num(item.get('precip')),
        precipitation_probability=_parse_num(item.get('pop')),
        weather_text=str(item.get('text') or ''),
        temperature=_parse_num(item.get('temp')),
    )


def build_forecast_summary(hours: list[HourForecast], weather_text: str = '') -> str:
    if not hours:
        return '未来数小时天气较平稳'

    def _t(s: str) -> str:
        if 'T' in s:
            return s.split('T', 1)[1][:5]
        return s[-5:] if len(s) >= 5 else s

    parts: list[str] = []
    for i, h in enumerate(hours[:3]):
        label = h.weather_text or weather_text or '未知'
        prob = int(h.precipitation_probability or 0)
        temp = f'{h.temperature:.0f}°' if h.temperature is not None else ''
        seg = f'{_t(h.time)} {label}'
        if temp:
            seg += f' {temp}'
        if prob:
            seg += f' 降水{prob}%'
        parts.append(seg)
    return ' · '.join(parts)


def _qweather_error(data: dict) -> None:
    code = str(data.get('code') or '')
    if code == '200':
        return
    msg = data.get('message') or data.get('msg') or f'和风天气错误码 {code}'
    raise ValueError(str(msg))


async def _qw_get(
    session: aiohttp.ClientSession,
    host: str,
    path: str,
    api_key: str,
    params: dict[str, str],
) -> dict:
    url = f'{host.rstrip("/")}/{path.lstrip("/")}'
    headers = {'X-QW-Api-Key': api_key}
    async with session.get(url, params=params, headers=headers) as resp:
        text = await resp.text()
        if resp.status != 200:
            raise RuntimeError(f'和风天气 HTTP {resp.status}（{path}）')
        data = json.loads(text)
        if not isinstance(data, dict):
            raise RuntimeError('和风天气数据格式异常')
        _qweather_error(data)
        return data


def _pick_location(locations: list[dict], province: str | None) -> dict | None:
    if not locations:
        return None
    if not province:
        return locations[0]
    prov = _norm_province(province)
    for loc in locations:
        adm1 = _norm_province(str(loc.get('adm1') or ''))
        adm2 = str(loc.get('adm2') or '')
        if prov in adm1 or prov in adm2 or adm1.startswith(prov) or adm2.startswith(prov):
            return loc
    return locations[0]


async def _geo_lookup(
    session: aiohttp.ClientSession,
    host: str,
    api_key: str,
    city_name: str,
    province: str | None,
) -> dict:
    """城市搜索，带 adm 过滤与无 adm 回退，避免误报找不到。"""
    attempts: list[tuple[str, str | None]] = []
    if province:
        attempts.append((city_name, province))
        attempts.append((city_name, None))
    else:
        attempts.append((city_name, None))

    seen: set[tuple[str, str | None]] = set()
    for name, prov in attempts:
        key = (name, prov)
        if key in seen:
            continue
        seen.add(key)
        params: dict[str, str] = {
            'location': name,
            'range': 'cn',
            'number': '10',
            'lang': 'zh',
        }
        if prov:
            params['adm'] = prov
        data = await _qw_get(session, host, 'geo/v2/city/lookup', api_key, params)
        locations = data.get('location') or []
        if not isinstance(locations, list):
            continue
        picked = _pick_location([x for x in locations if isinstance(x, dict)], prov or province)
        if picked:
            return picked

    raise ValueError(
        f'找不到「{city_name}」的天气数据。\n'
        '请尝试：`天气 河南安阳`（重名城市加省份）'
    )


def _build_display_name(name: str, adm1: str, adm2: str) -> str:
    if adm2 and adm2 not in name:
        return f'{name} · {adm2}'
    if adm1 and adm1 not in name:
        return f'{name} · {adm1}'
    return name


async def fetch_weather(session: aiohttp.ClientSession, city: str) -> WeatherInfo:
    cfg = _load_config()
    api_key = cfg['api_key']
    api_host = cfg['api_host']
    if not api_key or not api_host:
        raise ValueError(
            '未配置和风天气，请在 plugins/weather/config.json 填写 api_key 与 api_host。\n'
            '详见 plugins/weather/USAGE.md'
        )

    raw_query = (city or cfg['default_city']).strip() or cfg['default_city']
    city_name, province = resolve_city_query(raw_query)
    loc = await _geo_lookup(session, api_host, api_key, city_name, province)

    location_id = str(loc.get('id') or '')
    if not location_id:
        raise ValueError(f'未获取到城市 ID：{city_name}')

    name = str(loc.get('name') or city_name)
    adm1 = str(loc.get('adm1') or '')
    adm2 = str(loc.get('adm2') or '')
    display = _build_display_name(name, adm1, adm2)
    lat = _parse_num(loc.get('lat')) or 0.0
    lon = _parse_num(loc.get('lon')) or 0.0
    tz = str(loc.get('tz') or 'Asia/Shanghai')

    now_data = await _qw_get(
        session, api_host, 'v7/weather/now', api_key,
        {'location': location_id, 'lang': 'zh'},
    )
    now = now_data.get('now') or {}
    if not isinstance(now, dict):
        raise RuntimeError('实况天气数据为空')

    hours: list[HourForecast] = []
    if cfg['hours_enabled']:
        try:
            hour_data = await _qw_get(
                session, api_host, 'v7/weather/24h', api_key,
                {'location': location_id, 'lang': 'zh'},
            )
            raw_hours = hour_data.get('hourly') or []
            if isinstance(raw_hours, list):
                hours = [_hour_from_qweather(h) for h in raw_hours[:4] if isinstance(h, dict)]
        except Exception:
            pass

    tem_day = tem_night = daily_text_day = daily_text_night = ''
    try:
        daily_data = await _qw_get(
            session, api_host, 'v7/weather/3d', api_key,
            {'location': location_id, 'lang': 'zh'},
        )
        daily = daily_data.get('daily') or []
        if isinstance(daily, list) and daily and isinstance(daily[0], dict):
            d0 = daily[0]
            tem_day = str(d0.get('tempMax') or '')
            tem_night = str(d0.get('tempMin') or '')
            daily_text_day = str(d0.get('textDay') or '')
            daily_text_night = str(d0.get('textNight') or '')
    except Exception:
        pass

    air_aqi = air_category = air_primary = ''
    air_pm25 = air_pm10 = air_no2 = air_so2 = air_co = air_o3 = ''
    if cfg['air_enabled']:
        try:
            air_data = await _qw_get(
                session, api_host, 'v7/air/now', api_key,
                {'location': location_id, 'lang': 'zh'},
            )
            air_now = air_data.get('now') or {}
            if isinstance(air_now, dict):
                air_aqi = str(air_now.get('aqi') or '')
                air_category = str(air_now.get('category') or '')
                air_primary = str(air_now.get('primary') or '')
                air_pm25 = str(air_now.get('pm2p5') or air_now.get('pm2.5') or '')
                air_pm10 = str(air_now.get('pm10') or '')
                air_no2 = str(air_now.get('no2') or '')
                air_so2 = str(air_now.get('so2') or '')
                air_co = str(air_now.get('co') or '')
                air_o3 = str(air_now.get('o3') or '')
        except Exception:
            pass

    life_indices: list[LifeIndex] = []
    if cfg.get('indices_enabled'):
        try:
            life_indices = await _fetch_life_indices(session, api_host, api_key, location_id)
        except Exception:
            pass

    astronomy: AstronomyInfo | None = None
    if cfg.get('astronomy_enabled'):
        try:
            astronomy = await _fetch_astronomy(session, api_host, api_key, location_id)
        except Exception:
            pass

    wea = str(now.get('text') or '')
    icon = str(now.get('icon') or '999')
    wind_dir = str(now.get('windDir') or '')
    wind_scale = str(now.get('windScale') or '')
    obs_raw = str(now.get('obsTime') or '')

    return WeatherInfo(
        city_query=raw_query,
        button_city=raw_query,
        display_name=display,
        location_id=location_id,
        adm1=adm1,
        adm2=adm2,
        latitude=lat,
        longitude=lon,
        timezone=tz,
        temperature=_parse_num(now.get('temp')),
        feels_like=_parse_num(now.get('feelsLike')),
        humidity=_parse_num(now.get('humidity')),
        weather_code=_parse_num(now.get('icon')),
        weather_text=wea,
        icon=icon,
        wind_speed=_parse_num(now.get('windSpeed')),
        wind_direction=_parse_num(now.get('wind360')),
        wind_scale=wind_scale,
        wind_text=wind_dir,
        visibility=_parse_num(now.get('vis')),
        pressure=_parse_num(now.get('pressure')),
        cloud_cover=_parse_num(now.get('cloud')),
        precipitation=_parse_num(now.get('precip')),
        dew_point=_parse_num(now.get('dew')),
        observed_at=obs_raw,
        observed_at_show=format_obs_time(obs_raw),
        tem_day=tem_day,
        tem_night=tem_night,
        daily_text_day=daily_text_day,
        daily_text_night=daily_text_night,
        air_aqi=air_aqi,
        air_category=air_category,
        air_primary=air_primary,
        air_pm25=air_pm25,
        air_pm10=air_pm10,
        air_no2=air_no2,
        air_so2=air_so2,
        air_co=air_co,
        air_o3=air_o3,
        life_indices=life_indices,
        astronomy=astronomy,
        next_hour=hours[0] if hours else None,
        next_hours=hours,
        forecast_summary=build_forecast_summary(hours, wea),
        data_source=DATA_SOURCE,
        data_source_url=DATA_SOURCE_URL,
    )
