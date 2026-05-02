# 多平台视频下载工具

支持平台：小红书、B站、今日头条、抖音、微信公众号

## 安装依赖

```bash
pip install yt-dlp requests
```

或使用 requirements.txt:
```bash
pip install -r requirements.txt
```

## 运行 GUI

```bash
python main.py
```

注意：GUI 需要图形环境（Windows/macOS/Linux 桌面环境）。
服务器/无头环境请使用命令行模式（见下方）。

## 命令行模式

```python
from core.engine import DownloadEngine

engine = DownloadEngine(save_path="./downloads")

# 解析视频
info = engine.parse_video("https://www.bilibili.com/video/BV1Li421274T")
print(f"标题: {info.title}")
print(f"格式: {[f['label'] for f in info.formats]}")

# 下载视频
engine.download(info.url, format_id="best")
```

## 功能

- ✅ 多平台视频解析（小红书、B站、今日头条、抖音、微信公众号）
- ✅ 格式选择（多种清晰度）
- ✅ 自定义保存路径
- ✅ 下载进度显示
- ✅ 实时日志输出
- ✅ 错误处理和重试机制
- ✅ 抖音无水印下载
- ✅ 小红书图文下载（ZIP 打包）

## 平台支持详情

| 平台 | 解析 | 下载 | 备注 |
|------|------|------|------|
| 抖音 | ✅ | ✅ | 无水印，支持短链接 |
| B站 | ✅ | ✅ | 支持多清晰度选择 |
| 小红书 | ✅ | ✅ | 支持视频和图文 |
| 今日头条 | ✅ | ✅ | 支持视频下载 |
| 微信公众号 | ✅ | ✅ | 支持文章内视频 |

## 项目结构

```
video-downloader-tool/
├── main.py              # 主入口
├── core/
│   └── engine.py        # 核心下载引擎
├── gui/
│   └── main_window.py   # tkinter GUI
├── platforms/
│   ├── douyin.py        # 抖音适配器
│   ├── bilibili.py      # B站适配器
│   ├── xiaohongshu.py   # 小红书适配器
│   ├── toutiao.py       # 今日头条适配器
│   └── wechat.py        # 微信公众号适配器
└── utils/
    └── helpers.py       # 工具函数
```

## 注意事项

1. 部分平台（如 B站）可能需要登录 Cookie 才能获取高清视频
2. 小红书有反爬机制，可能需要更新适配器
3. 抖音分享链接需要先解析重定向
4. 下载速度取决于网络环境和平台限制
