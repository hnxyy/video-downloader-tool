"""
YouTube视频解析与下载模块
基于 yt-dlp 的封装
"""

import re
import os
from typing import Optional


class YouTubeParser:
    """YouTube解析器 - 基于 yt-dlp"""
    
    def __init__(self):
        self.timeout = (10, 30)
        self.max_retries = 3
        
        # 检查 yt_dlp 是否可用
        try:
            import yt_dlp
            self.ytdlp_available = True
        except ImportError:
            self.ytdlp_available = False
    
    def parse(self, url: str) -> "VideoInfo":
        """解析 YouTube 视频信息"""
        from core.engine import VideoInfo, Platform
        
        if not self.ytdlp_available:
            raise ValueError("yt-dlp 未安装，无法解析 YouTube")
        
        import yt_dlp
        
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "noplaylist": True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            
            if not info:
                raise ValueError("无法解析视频")
            
            # 提取格式
            formats = []
            for f in info.get("formats", []):
                if f.get("vcodec") != "none":
                    height = f.get("height", 0)
                    has_audio = f.get("acodec") != "none"
                    filesize = f.get("filesize") or f.get("filesize_approx")
                    
                    label = f"{height}p"
                    if has_audio:
                        label += " (含音频)"
                    else:
                        label += " (仅视频)"
                    
                    formats.append({
                        "format_id": f.get("format_id", ""),
                        "ext": f.get("ext", "mp4"),
                        "resolution": f"{height}p",
                        "height": height,
                        "filesize": filesize,
                        "label": label,
                        "has_audio": has_audio,
                    })
            
            # 去重排序
            seen = set()
            unique_formats = []
            for f in sorted(formats, key=lambda x: x["height"], reverse=True):
                key = (f["height"], f["has_audio"])
                if key not in seen:
                    seen.add(key)
                    unique_formats.append(f)
            
            if not unique_formats:
                unique_formats.append({
                    "format_id": "best",
                    "ext": "mp4",
                    "resolution": "最佳",
                    "height": 0,
                    "label": "最佳质量",
                    "has_audio": True,
                })
            
            return VideoInfo(
                title=info.get("title", "YouTube视频"),
                author=info.get("uploader", info.get("channel", "YouTube用户")),
                duration=info.get("duration"),
                platform=Platform.YOUTUBE,
                url=url,
                formats=unique_formats[:15],
                thumbnail=info.get("thumbnail"),
                description=(info.get("description") or "")[:200],
                raw_data=info,
                video_id=info.get("id", ""),
            )
            
        except Exception as e:
            raise ValueError(f"解析失败: {str(e)}")
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载 YouTube 视频"""
        if not self.ytdlp_available:
            raise ValueError("yt-dlp 未安装，无法下载")
        
        import yt_dlp
        
        output_template = os.path.join(save_path, "%(title)s.%(ext)s")
        
        ydl_opts = {
            "format": format_id,
            "outtmpl": output_template,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "merge_output_format": "mp4",
        }
        
        # 查找 ffmpeg
        import shutil
        ffmpeg_path = shutil.which("ffmpeg")
        if ffmpeg_path:
            ydl_opts["ffmpeg_location"] = os.path.dirname(ffmpeg_path)
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
            
            if info:
                title = info.get("title", "youtube_video")
                ext = info.get("ext", "mp4")
                filename = f"{title}.{ext}"
                filepath = os.path.join(save_path, filename)
                
                if log_callback:
                    log_callback(f"下载完成: {filepath}", "SUCCESS")
                
                return {
                    "filepath": filepath,
                    "filename": filename,
                    "title": title,
                    "ext": ext,
                }
            
            raise ValueError("下载失败")
            
        except Exception as e:
            raise ValueError(f"下载失败: {str(e)}")
