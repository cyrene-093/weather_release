"""天气卡片中文字体加载（多路径扫描 + fontconfig 回退）。"""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

log = logging.getLogger('plugins.weather')

_PLUGIN_DIR = Path(__file__).resolve().parent
_CUSTOM_FONT_DIR = _PLUGIN_DIR / 'font_files'

_FONT_PATHS = [
    str(_CUSTOM_FONT_DIR / 'wqy-microhei.ttc'),
    str(_CUSTOM_FONT_DIR / 'NotoSansSC-Regular.otf'),
    str(_CUSTOM_FONT_DIR / 'SourceHanSansSC-Regular.otf'),
    '/usr/share/fonts/truetype/msyh.ttc',
    '/usr/share/fonts/truetype/msyh/msyh.ttc',
    'C:/Windows/Fonts/msyh.ttc',
    'C:/Windows/Fonts/msyh.ttf',
    'C:/Windows/Fonts/simhei.ttf',
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    '/usr/share/fonts/wenquanyi/wqy-microhei/wqy-microhei.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansSC-Regular.otf',
    '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf',
    '/System/Library/Fonts/PingFang.ttc',
    '/System/Library/Fonts/STHeiti Light.ttc',
]

_FONT_BOLD_PATHS = [
    str(_CUSTOM_FONT_DIR / 'wqy-microhei.ttc'),
    str(_CUSTOM_FONT_DIR / 'NotoSansSC-Bold.otf'),
    '/usr/share/fonts/truetype/msyhbd.ttc',
    '/usr/share/fonts/truetype/msyh/msyhbd.ttc',
    'C:/Windows/Fonts/msyhbd.ttc',
    'C:/Windows/Fonts/msyhbd.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
    '/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc',
]

_CJK_NAME_HINTS = (
    'cjk', 'wqy', 'msyh', 'yahei', 'simhei', 'simsun', 'pingfang',
    'sourcehan', 'source-han', 'notosanssc', 'notoserifsc', 'sarasa',
    'harmonyos', 'alibaba', 'fallback', 'uming', 'ukai', 'zenhei', 'hei',
)

_font_regular: str | None = None
_font_bold: str | None = None
_font_cache: dict[tuple[int, bool], object] = {}


def _scan_font_dirs() -> str:
    dirs = [
        _CUSTOM_FONT_DIR,
        Path('/usr/share/fonts/truetype'),
        Path('/usr/share/fonts/opentype'),
        Path('/usr/local/share/fonts'),
        Path.home() / '.fonts',
        Path.home() / '.local/share/fonts',
    ]
    for base in dirs:
        if not base.is_dir():
            continue
        is_custom = base == _CUSTOM_FONT_DIR
        try:
            for root, _dirs, files in os.walk(base):
                if not is_custom and root.count(os.sep) - str(base).count(os.sep) > 4:
                    continue
                for name in sorted(files):
                    low = name.lower()
                    if not low.endswith(('.ttf', '.ttc', '.otf')):
                        continue
                    if is_custom or any(h in low for h in _CJK_NAME_HINTS):
                        return str(Path(root) / name)
        except OSError:
            continue
    return ''


def _fc_match() -> str:
    for pattern in ('sans-serif:lang=zh-cn', 'sans-serif:lang=zh', 'Noto Sans CJK SC'):
        try:
            out = subprocess.check_output(
                ['fc-match', '-f', '%{file}', pattern],
                text=True,
                timeout=2,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out and os.path.isfile(out):
                return out
        except (FileNotFoundError, subprocess.SubprocessError, OSError):
            continue
    return ''


def _resolve_font_files() -> tuple[str, str]:
    global _font_regular, _font_bold
    if _font_regular is not None:
        return _font_regular, _font_bold or _font_regular

    regular = next((p for p in _FONT_PATHS if os.path.isfile(p)), '')
    if not regular:
        regular = _fc_match()
    if not regular:
        regular = _scan_font_dirs()

    bold = next((p for p in _FONT_BOLD_PATHS if os.path.isfile(p)), '')
    if not bold and regular:
        parent = Path(regular).parent
        base = Path(regular).name.lower()
        try:
            for cand in sorted(parent.iterdir()):
                cl = cand.name.lower()
                if cl == base:
                    continue
                if cl.endswith(('.ttf', '.ttc', '.otf')) and ('bold' in cl or 'bd' in cl or 'heavy' in cl):
                    bold = str(cand)
                    break
        except OSError:
            pass
    if not bold:
        bold = regular

    _font_regular = regular
    _font_bold = bold
    if regular:
        log.debug('天气卡片字体: %s', regular)
    else:
        log.warning(
            '未找到中文字体，天气图片可能出现方框。请将 wqy-microhei.ttc 放入 %s',
            _CUSTOM_FONT_DIR,
        )
    return _font_regular or '', _font_bold or ''


def load_font(size: int, bold: bool = False):
    from PIL import ImageFont

    regular, bold_path = _resolve_font_files()
    path = bold_path if bold else regular
    if not path:
        raise RuntimeError(
            f'未找到中文字体。请将 wqy-microhei.ttc 复制到 {_CUSTOM_FONT_DIR}'
        )

    key = (size, bold)
    cached = _font_cache.get(key)
    if cached is not None:
        return cached

    for index in (0, 1, 2):
        try:
            font = ImageFont.truetype(path, size=size, index=index)
            _font_cache[key] = font
            return font
        except OSError:
            continue

    font = ImageFont.truetype(path, size=size)
    _font_cache[key] = font
    return font
