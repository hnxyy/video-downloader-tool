@echo off
chcp 65001 >nul
echo ==========================================
echo   视频下载工具 - Windows 打包脚本
echo ==========================================
echo.

:: 切换到脚本所在目录
cd /d "%~dp0"
echo [INFO] 工作目录: %CD%
echo.

:: 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python
    pause
    exit /b 1
)

echo [1/5] 检查依赖...
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo [*] 安装 PyInstaller...
    pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
)

python -c "import yt_dlp" >nul 2>&1
if errorlevel 1 (
    echo [*] 安装 yt_dlp...
    pip install yt-dlp -i https://pypi.tuna.tsinghua.edu.cn/simple
)

python -c "import requests" >nul 2>&1
if errorlevel 1 (
    echo [*] 安装 requests...
    pip install requests -i https://pypi.tuna.tsinghua.edu.cn/simple
)

echo [2/5] 清理旧文件...
if exist "dist" rmdir /S /Q "dist"
if exist "build" rmdir /S /Q "build"

echo [3/5] 开始打包...
pyinstaller video_downloader.spec --clean

if errorlevel 1 (
    echo.
    echo [错误] 打包失败！
    pause
    exit /b 1
)

echo [4/5] 创建 downloads 目录...
if not exist "dist\downloads" mkdir "dist\downloads"

echo [5/5] 复制必要文件...
if exist "README.md" copy "README.md" "dist\" >nul
if exist "技术文档.md" copy "技术文档.md" "dist\" >nul

echo.
echo ==========================================
echo   打包完成！
echo ==========================================
echo 输出目录: %CD%\dist
echo 可执行文件: %CD%\dist\VideoDownloader.exe
echo.
pause
