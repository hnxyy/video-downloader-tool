"""
核心下载引擎 - 基于 yt_dlp Python API + 平台自定义解析器
"""

import os
import sys
import re
import json
import time
import shutil
import logging
import requests
import subprocess
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass, field
from pathlib import Path

# 尝试导入 yt_dlp，如果失败则使用 subprocess 回退
try:
    import yt_dlp
    YTDLP_AVAILABLE = True
except ImportError:
    YTDLP_AVAILABLE = False
    print("警告: yt_dlp 未安装，将使用 subprocess 模式")


@dataclass
class VideoInfo:
    """视频信息数据类"""
    title: str = "未知标题"
    author: str = "未知作者"
    duration: Optional[int] = None
    platform: str = "未知平台"
    url: str = ""
    formats: List[Dict[str, Any]] = field(default_factory=list)
    thumbnail: Optional[str] = None
    description: str = ""
    raw_data: Optional[Dict[str, Any]] = None
    video_id: str = ""
    
    @property
    def duration_string(self) -> str:
        if not self.duration:
            return "00:00"
        m, s = divmod(int(self.duration), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class Platform:
    """平台枚举"""
    XIAOHONGSHU = "小红书"
    BILIBILI = "B站"
    TOUTIAO = "今日头条"
    DOUYIN = "抖音"
    KUAISHOU = "快手"
    YOUTUBE = "YouTube"
    UNKNOWN = "未知"


class DownloadEngine:
    """下载引擎"""
    
    def __init__(self, save_path: str = None):
        # 如果未指定路径，使用可执行文件所在目录下的 downloads
        if save_path is None:
            save_path = self._get_default_save_path()
        self.save_path = save_path
        os.makedirs(save_path, exist_ok=True)
        
        # 回调函数
        self.on_progress: Optional[Callable[[float, str], None]] = None
        self.on_log: Optional[Callable[[str, str], None]] = None
        
        self._cancelled = False
        self._current_process = None
        
        # 初始化平台适配器
        self._init_platform_adapters()
    
    def _get_default_save_path(self) -> str:
        """获取默认保存路径（可执行文件所在目录/downloads）"""
        try:
            if getattr(sys, 'frozen', False):
                # 打包后的可执行文件
                exe_dir = os.path.dirname(sys.executable)
            else:
                # 开发环境
                exe_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            
            download_path = os.path.join(exe_dir, "downloads")
            os.makedirs(download_path, exist_ok=True)
            return download_path
        except Exception:
            return os.path.join(os.getcwd(), "downloads")
        
    def _init_platform_adapters(self):
        """初始化各平台适配器"""
        from platforms.xiaohongshu import XiaohongshuParser
        from platforms.bilibili import BilibiliParser
        from platforms.douyin import DouyinParser
        from platforms.toutiao import ToutiaoParser
        from platforms.kuaishou import KuaishouParser
        from platforms.youtube import YouTubeParser
        
        self.adapters = {
            Platform.XIAOHONGSHU: XiaohongshuParser(),
            Platform.BILIBILI: BilibiliParser(),
            Platform.DOUYIN: DouyinParser(),
            Platform.TOUTIAO: ToutiaoParser(),
            Platform.KUAISHOU: KuaishouParser(),
            Platform.YOUTUBE: YouTubeParser(),
        }
    
    def _progress(self, percent: float, message: str):
        """触发进度回调"""
        if self.on_progress:
            self.on_progress(percent, message)
    
    def _log(self, message: str, level: str = "INFO"):
        """触发日志回调"""
        if self.on_log:
            self.on_log(message, level)
        else:
            print(f"[{level}] {message}")
    
    def detect_platform(self, url: str) -> str:
        """检测平台类型"""
        url = url.lower()
        if "xiaohongshu.com" in url or "xhslink.com" in url:
            return Platform.XIAOHONGSHU
        elif "bilibili.com" in url or "b23.tv" in url:
            return Platform.BILIBILI
        elif "toutiao.com" in url:
            return Platform.TOUTIAO
        elif "douyin.com" in url or "iesdouyin.com" in url:
            return Platform.DOUYIN
        elif "kuaishou.com" in url or "v.kuaishou.com" in url:
            return Platform.KUAISHOU
        elif "youtube.com" in url or "youtu.be" in url:
            return Platform.YOUTUBE
        else:
            return Platform.UNKNOWN
    
    def parse_video(self, url: str) -> Optional[VideoInfo]:
        """解析视频信息"""
        platform = self.detect_platform(url)
        self._log(f"检测到平台: {platform}")
        
        if platform == Platform.UNKNOWN:
            self._log(f"无法识别的平台: {url}", "ERROR")
            return None
        
        # 使用平台适配器解析
        adapter = self.adapters.get(platform)
        if adapter:
            try:
                self._log(f"使用 {platform} 适配器解析...")
                result = adapter.parse(url)
                if result:
                    self._log(f"解析成功: {result.title}")
                    return result
            except Exception as e:
                self._log(f"适配器解析失败: {str(e)}", "WARNING")
        
        # 回退到 yt-dlp
        if YTDLP_AVAILABLE:
            return self._parse_with_ytdlp(url, platform)
        
        self._log("所有解析方式均失败", "ERROR")
        return None
    
    def _parse_with_ytdlp(self, url: str, platform: str) -> Optional[VideoInfo]:
        """使用 yt-dlp 解析"""
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": False,
                "noplaylist": True,
            }
            
            self._log(f"使用 yt-dlp 解析: {url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            
            if not info:
                return None
            
            formats = self._extract_formats(info)
            
            return VideoInfo(
                title=info.get("title", "未知标题"),
                author=info.get("uploader", info.get("channel", "未知作者")),
                duration=info.get("duration"),
                platform=platform,
                url=url,
                formats=formats,
                thumbnail=info.get("thumbnail"),
                description=(info.get("description") or "")[:200],
                raw_data=info,
                video_id=info.get("id", ""),
            )
            
        except Exception as e:
            self._log(f"yt-dlp 解析失败: {str(e)}", "ERROR")
            return None
    
    def _extract_formats(self, info: dict) -> List[Dict[str, Any]]:
        """从 yt-dlp info 中提取格式"""
        raw_formats = info.get("formats", [])
        if not raw_formats:
            return []
        
        seen = set()
        results = []
        
        for f in raw_formats:
            vcodec = f.get("vcodec", "none")
            height = f.get("height")
            ext = f.get("ext", "mp4")
            
            if vcodec == "none":
                continue
            
            has_audio = f.get("acodec") and f.get("acodec") != "none"
            filesize = f.get("filesize") or f.get("filesize_approx")
            
            size_label = ""
            if filesize:
                if filesize < 1024 * 1024:
                    size_label = f"{filesize / 1024:.0f}KB"
                elif filesize < 1024 * 1024 * 1024:
                    size_label = f"{filesize / (1024 * 1024):.1f}MB"
                else:
                    size_label = f"{filesize / (1024 * 1024 * 1024):.2f}GB"
            
            if has_audio:
                label = f"{height}p {ext.upper()}"
                if size_label:
                    label += f" ({size_label})"
                key = (height, ext, "av")
            else:
                label = f"{height}p {ext.upper()} (仅视频)"
                key = (height, ext, "v")
            
            if key in seen:
                continue
            seen.add(key)
            
            results.append({
                "format_id": f.get("format_id", ""),
                "ext": ext,
                "resolution": f"{f.get('width', '?')}x{height}" if height else "未知",
                "height": height or 0,
                "filesize": filesize,
                "label": label,
                "has_audio": has_audio,
            })
        
        results.sort(key=lambda x: x["height"], reverse=True)
        return results[:15]
    
    def download(self, url: str, format_id: str = "best", 
                 filename: Optional[str] = None) -> bool:
        """下载视频"""
        self._cancelled = False
        platform = self.detect_platform(url)
        
        try:
            self._progress(0, "准备下载...")
            self._log(f"开始下载: {url}")
            self._log(f"保存位置: {self.save_path}")
            
            # 优先使用平台适配器下载
            adapter = self.adapters.get(platform)
            if adapter and hasattr(adapter, 'download'):
                try:
                    result = adapter.download(url, self.save_path, 
                                              progress_callback=self._progress,
                                              log_callback=self._log)
                    if result:
                        self._progress(100, "下载完成!")
                        self._log(f"下载成功: {result.get('filepath', '')}", "SUCCESS")
                        return True
                except Exception as e:
                    self._log(f"适配器下载失败: {str(e)}", "WARNING")
            
            # 回退到 yt-dlp
            if YTDLP_AVAILABLE:
                # 使用 best 格式，因为自定义格式 ID 可能不被 yt-dlp 支持
                ytdlp_format = format_id if format_id in ["best", "worst"] else "best"
                return self._download_with_ytdlp(url, ytdlp_format)
            else:
                self._log("yt-dlp 不可用，无法下载", "ERROR")
                return False
                
        except Exception as e:
            self._log(f"下载异常: {str(e)}", "ERROR")
            return False
    
    def _download_with_ytdlp(self, url: str, format_id: str) -> bool:
        """使用 yt-dlp 下载"""
        try:
            output_template = os.path.join(self.save_path, "%(title)s.%(ext)s")
            
            ydl_opts = {
                "format": format_id,
                "outtmpl": output_template,
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "merge_output_format": "mp4",
            }
            
            # 查找 ffmpeg
            ffmpeg_path = self._find_ffmpeg()
            if ffmpeg_path:
                ydl_opts["ffmpeg_location"] = ffmpeg_path
            
            self._log(f"使用 yt-dlp 下载，格式: {format_id}")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
            
            if info:
                self._progress(100, "下载完成!")
                self._log("下载成功!", "SUCCESS")
                return True
            return False
            
        except Exception as e:
            self._log(f"yt-dlp 下载失败: {str(e)}", "ERROR")
            return False
    
    def _find_ffmpeg(self) -> Optional[str]:
        """查找 ffmpeg 路径"""
        if shutil.which("ffmpeg"):
            return os.path.dirname(shutil.which("ffmpeg"))
        return None
    
    def cancel(self):
        """取消下载"""
        self._cancelled = True
        if self._current_process:
            self._current_process.terminate()
        self._log("下载已取消", "WARNING")
    
    def get_save_path(self) -> str:
        """获取保存路径"""
        return self.save_path
    
    def set_save_path(self, path: str):
        """设置保存路径"""
        self.save_path = path
        os.makedirs(path, exist_ok=True)
        self._log(f"保存路径已设置为: {path}")
