"""
今日头条视频解析与下载模块
"""

import re
import json
import time
import random
import requests
from typing import Optional
from urllib.parse import urlparse, parse_qs


class ToutiaoParser:
    """今日头条解析器"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.toutiao.com",
        })
        self.timeout = (10, 30)
        self.max_retries = 3
    
    def parse(self, url: str) -> "VideoInfo":
        """解析今日头条视频信息"""
        from core.engine import VideoInfo, Platform
        
        video_id = self._extract_video_id(url)
        if not video_id:
            raise ValueError("无法从链接中提取视频ID")
        
        # 获取视频信息
        video_info = self._fetch_video_info(url, video_id)
        
        # 构建格式列表
        formats = []
        video_list = video_info.get("video_list", {})
        
        for quality, video_data in video_list.items():
            if isinstance(video_data, dict):
                definition = video_data.get("definition", quality)
                height = self._quality_to_height(definition)
                formats.append({
                    "format_id": quality,
                    "ext": "mp4",
                    "resolution": f"{height}p",
                    "height": height,
                    "filesize": None,
                    "label": f"{definition} ({height}p)",
                    "has_audio": True,
                })
        
        if not formats:
            formats.append({
                "format_id": "best",
                "ext": "mp4",
                "resolution": "最佳",
                "height": 0,
                "label": "最佳质量",
                "has_audio": True,
            })
        
        return VideoInfo(
            title=video_info.get("title", "今日头条视频"),
            author=video_info.get("source", "今日头条用户"),
            duration=video_info.get("video_duration", 0),
            platform=Platform.TOUTIAO,
            url=url,
            formats=formats,
            thumbnail=video_info.get("poster_url", ""),
            description=video_info.get("abstract", "")[:200],
            raw_data=video_info,
            video_id=video_id,
        )
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载今日头条视频"""
        video_id = self._extract_video_id(url)
        video_info = self._fetch_video_info(url, video_id)
        
        # 获取视频下载地址
        video_list = video_info.get("video_list", {})
        if not video_list:
            raise ValueError("未找到视频地址")
        
        # 选择最佳质量
        if format_id == "best":
            # 选择最高质量
            best_quality = None
            best_height = 0
            for quality, video_data in video_list.items():
                if isinstance(video_data, dict):
                    definition = video_data.get("definition", quality)
                    height = self._quality_to_height(definition)
                    if height > best_height:
                        best_height = height
                        best_quality = video_data
            
            if best_quality:
                video_url = best_quality.get("main_url", best_quality.get("backup_url_1", ""))
            else:
                video_url = list(video_list.values())[0].get("main_url", "")
        else:
            # 使用指定质量
            video_data = video_list.get(format_id, {})
            video_url = video_data.get("main_url", video_data.get("backup_url_1", ""))
        
        if not video_url:
            raise ValueError("无法获取视频地址")
        
        # 解码 base64 url
        import base64
        try:
            video_url = base64.b64decode(video_url).decode("utf-8")
        except:
            pass
        
        # 下载
        title = video_info.get("title", f"toutiao_{video_id}")
        safe_title = re.sub(r'[\\/*?:"<>|\n\r\t#@]', "_", title).strip("_. ")[:60]
        filename = f"{safe_title}.mp4"
        filepath = f"{save_path}/{filename}"
        
        self._download_file(video_url, filepath, progress_callback, log_callback)
        
        return {
            "filepath": filepath,
            "filename": filename,
            "title": title,
            "ext": "mp4",
        }
    
    def _extract_video_id(self, url: str) -> Optional[str]:
        """从 URL 中提取视频ID"""
        # /video/xxx
        match = re.search(r'/video/(\d+)', url)
        if match:
            return match.group(1)
        
        # group/xxx
        match = re.search(r'/group/(\d+)', url)
        if match:
            return match.group(1)
        
        return None
    
    def _fetch_video_info(self, url: str, video_id: str) -> dict:
        """获取视频信息"""
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                html = resp.text
                
                # 尝试从 HTML 中提取 SSR 数据
                ssr_match = re.search(r'<script>window\._SSR_HYDRATED_DATA\s*=\s*({.+?})</script>', html)
                if ssr_match:
                    try:
                        data = json.loads(ssr_match.group(1))
                        # 查找视频数据
                        if "Video" in data:
                            video_data = data["Video"]
                            if video_data.get("video_list"):
                                return video_data
                        for key in data.keys():
                            if "video" in key.lower():
                                video_data = data[key]
                                if isinstance(video_data, dict) and video_data.get("video_list"):
                                    return video_data
                    except json.JSONDecodeError:
                        pass
                
                # 尝试提取其他模式
                data_match = re.search(r'INITIAL_STATE\s*=\s*({.+?});', html)
                if data_match:
                    try:
                        data = json.loads(data_match.group(1))
                        if isinstance(data, dict) and data.get("video_list"):
                            return data
                    except:
                        pass
                
                # 尝试从页面中提取视频URL (兜底方案)
                video_url_match = re.search(r'"(https?://[^"]*\.mp4[^"]*)"', html)
                if video_url_match:
                    video_url = video_url_match.group(1).replace('\\u002F', '/').replace('\\/', '/')
                    return {
                        "title": f"今日头条视频_{video_id}",
                        "video_id": video_id,
                        "video_list": {
                            "best": {
                                "definition": "best",
                                "main_url": video_url,
                            }
                        },
                    }
                
                # 如果都失败了，抛出错误
                raise ValueError("无法从页面提取视频信息")
                
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取视频信息失败")
    
    def _quality_to_height(self, definition: str) -> int:
        """将质量标识转换为高度"""
        quality_map = {
            "360p": 360,
            "480p": 480,
            "540p": 540,
            "720p": 720,
            "1080p": 1080,
        }
        return quality_map.get(definition.lower(), 720)
    
    def _download_file(self, url: str, filepath: str,
                       progress_callback=None, log_callback=None,
                       chunk_size: int = 64 * 1024):
        """下载文件"""
        headers = {
            "Referer": "https://www.toutiao.com",
            "User-Agent": self.session.headers.get("User-Agent"),
        }
        
        for attempt in range(self.max_retries):
            try:
                resp = requests.get(url, headers=headers, stream=True,
                                   timeout=self.timeout, allow_redirects=True)
                resp.raise_for_status()
                
                total_size = int(resp.headers.get('content-length', 0))
                downloaded = 0
                
                with open(filepath, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=chunk_size):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0 and progress_callback:
                                percent = (downloaded / total_size) * 100
                                progress_callback(percent, f"下载中 {percent:.1f}%")
                
                if log_callback:
                    log_callback(f"下载完成: {filepath}", "SUCCESS")
                return
                
            except Exception as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"下载失败: {e}")
                time.sleep(1 * (2 ** attempt))
