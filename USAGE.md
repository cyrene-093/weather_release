# 天气查询 · 使用者配置指南

面向 **机器人管理员**：如何填 API、启用插件。

## 1. 获取和风天气 API

1. 打开 [和风天气开发者平台](https://dev.qweather.com/)
2. 注册并登录
3. **控制台 → 项目管理 → 创建项目**
4. **添加凭据 → API KEY**（比 JWT 更简单）
5. 复制 **API Key** 与同项目下的 **API Host**（形如 `https://xxxx.qweatherapi.com`）

## 2. 填写配置

将 `config.json.example` 复制为 `config.json`：

```bash
cp config.json.example config.json
```

编辑 `config.json`：

```json
{
  "api_key": "你的API Key",
  "api_host": "https://你的专属域名.qweatherapi.com",
  "default_city": "北京",
  "hours_enabled": true,
  "air_enabled": true,
  "indices_enabled": true,
  "astronomy_enabled": true
}
```

| 字段 | 说明 |
| --- | --- |
| `api_key` | 控制台凭据中的 API KEY |
| `api_host` | 与 Key 同一项目的 API Host，**必填** |
| `default_city` | `#今日天气` 默认城市 |
| `hours_enabled` | 是否拉取 24 小时预报 |
| `air_enabled` | 是否拉取空气质量 |
| `indices_enabled` | 是否拉取生活指数 |
| `astronomy_enabled` | 是否拉取日出日落、月相 |

保存后 **重载 weather 插件** 或重启机器人。

## 3. 指令

| 指令 | 说明 |
| --- | --- |
| `#今日天气` | 默认城市文字天气 |
| `#天气 上海` | 指定城市 |
| `#天气 河南安阳` | 重名城市带省份 |
| `#查天气 杭州` | 同上（别名） |
| `#天气图片 杭州` | 天气卡片图 |
| `#天气帮助` | 帮助 |

## 4. 常见问题

**未配置和风天气** → 检查是否已从 example 复制并填写 `config.json`。

**401 认证失败** → Key 错误或 Host 与 Key 不属于同一项目。

**找不到城市** → 使用 `#天气 河南安阳` 格式。

**图片乱码 / 中文变方框** → 见下方 [第 5 节：图片中文乱码](#5-图片中文乱码)。

## 5. 图片中文乱码

天气卡片由 Pillow 绘制 PNG，需要**中文字体**。文字天气不受影响，仅 `#天气图片` 可能出现方框或乱码。

### Windows

插件会依次尝试 `C:\Windows\Fonts\msyh.ttc`（微软雅黑）、`simhei.ttf`（黑体）等系统字体。若仍乱码，按下面做：

**方法 1（推荐）：复制字体到插件目录**

1. 打开资源管理器，进入 `C:\Windows\Fonts`
2. 找到 **微软雅黑**（`msyh.ttc`）或 **黑体**（`simhei.ttf`）
3. 复制到插件目录下的 `font_files` 文件夹，例如：

   ```
   plugins\weather\font_files\msyh.ttc
   ```

4. 重启机器人或重载 `weather` 插件，再发 `#天气图片 北京` 测试

**方法 2：使用开源字体（无版权顾虑时）**

1. 下载 [文泉驿微米黑 wqy-microhei.ttc](https://github.com/anthonyfok/fonts-wqy-microhei/raw/master/wqy-microhei.ttc)（或 Noto Sans SC）
2. 放入 `plugins\weather\font_files\wqy-microhei.ttc`
3. 重启后测试

**方法 3：精简版 / 英文 Windows / Windows Server**

系统可能未带中文字体，**必须**用方法 2 把 `wqy-microhei.ttc` 放进 `font_files\`。

**若以 Windows 服务运行机器人**

确保运行服务的账户能读取 `C:\Windows\Fonts`；仍失败时改用方法 1 或 2，不依赖系统字体路径。

**快速自检**

在 PowerShell 执行：

```powershell
Test-Path C:\Windows\Fonts\msyh.ttc
```

返回 `False` 说明系统无微软雅黑，请用方法 2。

### Linux

```bash
sudo apt install fonts-wqy-microhei
```

或将 `wqy-microhei.ttc` 放入 `font_files/`（见该目录 README）。

### macOS

一般自动使用 PingFang；若异常，将 `NotoSansSC-Regular.otf` 放入 `font_files/`。
