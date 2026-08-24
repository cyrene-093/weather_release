# 天气卡片字体目录

若系统无可用中文字体，将字体文件放入**本目录**（任选其一，文件名保持一致即可）：

| 文件名 | 说明 |
| --- | --- |
| `wqy-microhei.ttc` | 文泉驿微米黑（推荐，开源） |
| `NotoSansSC-Regular.otf` | Google Noto 简体中文 |
| `msyh.ttc` | 从 Windows 复制的微软雅黑 |
| `simhei.ttf` | 从 Windows 复制的黑体 |

## Windows

1. 打开 `C:\Windows\Fonts`
2. 复制 `msyh.ttc`（微软雅黑）或 `simhei.ttf`（黑体）到本目录
3. 重启机器人 / 重载 weather 插件

精简版 Windows、Windows Server 或未安装中文语言包时，请下载 [wqy-microhei.ttc](https://github.com/anthonyfok/fonts-wqy-microhei/raw/master/wqy-microhei.ttc) 放到本目录。

## Linux

```bash
sudo apt install fonts-wqy-microhei
```

或复制字体到本目录：`cp /usr/share/fonts/truetype/wqy/wqy-microhei.ttc .`

## macOS

通常无需配置；若图片中文异常，放入 `NotoSansSC-Regular.otf` 即可。
