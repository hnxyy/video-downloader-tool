# 打包成 EXE 可执行文件

## 方法一：使用打包脚本（推荐）

### Windows 用户

1. 确保已安装 Python 3.8+
2. 双击运行 `build.bat`
3. 等待打包完成
4. 在 `dist/` 目录下找到 `VideoDownloader.exe`

### 手动打包

```bash
# 安装依赖
pip install pyinstaller yt-dlp requests

# 进入项目目录
cd video-downloader-tool

# 打包（单文件模式）
pyinstaller --onefile --windowed \
    --name "VideoDownloader" \
    --hidden-import yt_dlp \
    --hidden-import requests \
    --hidden-import platforms.douyin \
    --hidden-import platforms.bilibili \
    --hidden-import platforms.xiaohongshu \
    --hidden-import platforms.toutiao \
    --hidden-import platforms.kuaishou \
    --hidden-import platforms.youtube \
    main.py

# 或使用 spec 文件
pyinstaller video_downloader.spec
```

## 方法二：使用 Nuitka（更高性能）

```bash
# 安装 Nuitka
pip install nuitka

# 打包
python -m nuitka --standalone --onefile --windows-disable-console \
    --enable-plugin=tk-inter \
    --include-package=yt_dlp \
    --include-package=requests \
    main.py
```

## 打包后文件

```
dist/
├── VideoDownloader.exe    # 主程序
└── downloads/             # 默认下载目录
```

## 注意事项

1. **杀毒软件误报**：PyInstaller 打包的程序可能被误报为病毒，请添加信任
2. **文件大小**：单文件约 30-50MB（包含 Python 运行时）
3. **首次启动**：可能需要几秒钟解压资源
4. **依赖更新**：如果 yt-dlp 过期，需要重新打包或替换 `_internal` 目录下的文件

## 常见问题

### Q: 打包后程序无法运行？
A: 检查是否缺少 `downloads` 目录，程序需要写入权限

### Q: 如何更新 yt-dlp？
A: 重新运行打包命令，或手动替换 `_internal/yt_dlp` 目录

### Q: 图标如何自定义？
A: 准备 `icon.ico` 文件，打包时添加 `--icon=icon.ico` 参数
