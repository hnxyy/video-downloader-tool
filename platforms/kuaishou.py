"""
快手视频解析与下载模块
"""

import re
import json
import time
import random
import requests
from typing import Optional
from urllib.parse import urlparse, parse_qs


class KuaishouParser:
    """快手解析器"""
    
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
            "Referer": "https://www.kuaishou.com",
        })
        self.timeout = (10, 30)
        self.max_retries = 3
    
    def parse(self, url: str) -> "VideoInfo":
        """解析快手视频信息"""
        from core.engine import VideoInfo, Platform
        
        video_id = self._extract_video_id(url)
        if not video_id:
            raise ValueError("无法从链接中提取视频ID")
        
        # 获取视频信息
        video_info = self._fetch_video_info(url, video_id)
        
        # 构建格式列表
        formats = []
        video_urls = video_info.get("video_urls", [])
        
        if video_urls:
            for i, vurl in enumerate(video_urls):
                formats.append({
                    "format_id": f"ks_{i}",
                    "ext": "mp4",
                    "resolution": "原始",
                    "height": 0,
                    "filesize": None,
                    "label": f"视频 {i+1} (原始画质)",
                    "has_audio": True,
                })
        else:
            formats.append({
                "format_id": "best",
                "ext": "mp4",
                "resolution": "原始",
                "height": 0,
                "label": "原始质量",
                "has_audio": True,
            })
        
        return VideoInfo(
            title=video_info.get("title", "快手视频"),
            author=video_info.get("author", "快手用户"),
            duration=video_info.get("duration", 0),
            platform=Platform.KUAISHOU,
            url=url,
            formats=formats,
            thumbnail=video_info.get("cover", ""),
            description=video_info.get("description", "")[:200],
            raw_data=video_info,
            video_id=video_id,
        )
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载快手视频"""
        video_id = self._extract_video_id(url)
        video_info = self._fetch_video_info(url, video_id)
        
        video_urls = video_info.get("video_urls", [])
        if not video_urls:
            raise ValueError("未找到视频地址")
        
        video_url = video_urls[0]
        
        title = video_info.get("title", f"kuaishou_{video_id}")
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
        # kuaishou.com/short-video/xxx
        match = re.search(r'/short-video/(\w+)', url)
        if match:
            return match.group(1)
        
        # kuaishou.com/video/xxx
        match = re.search(r'/video/(\w+)', url)
        if match:
            return match.group(1)
        
        # v.kuaishou.com/xxx 短链接
        if "v.kuaishou.com" in url:
            try:
                resp = self.session.head(url, allow_redirects=True, timeout=self.timeout)
                return self._extract_video_id(resp.url)
            except:
                pass
        
        return None
    
    def _fetch_video_info(self, url: str, video_id: str) -> dict:
        """获取视频信息"""
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                html = resp.text
                
                # 尝试提取 SSR 数据
                ssr_match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.+?});', html)
                if ssr_match:
                    try:
                        raw = ssr_match.group(1)
                        raw = raw.replace('true', 'True').replace('false', 'False')
                        raw = raw.replace('null', 'None').replace('undefined', 'None')
                        data = eval(raw)
                        
                        # 查找视频数据
                        if "video" in data:
                            video = data["video"]
                            play_url = video.get("playUrl", "")
                            if play_url:
                                return {
                                    "title": video.get("caption", "快手视频"),
                                    "author": video.get("user", {}).get("name", "快手用户"),
                                    "duration": video.get("duration", 0),
                                    "cover": video.get("poster", ""),
                                    "description": video.get("caption", ""),
                                    "video_urls": [play_url],
                                }
                    except:
                        pass
                
                # 尝试提取视频数据 (多种模式)
                video_patterns = [
                    r'"playUrl":"(https?://[^"]+)"',
                    r'"srcNoMark":"(https?://[^"]+)"',
                    r'"videoUrl":"(https?://[^"]+)"',
                    r'src="(https?://[^"]*\.mp4[^"]*)"',
                ]
                for pattern in video_patterns:
                    video_match = re.search(pattern, html)
                    if video_match:
                        video_url = video_match.group(1).replace('\\u002F', '/').replace('\\/', '/')
                        # 尝试提取标题
                        title_match = re.search(r'"caption":"([^"]+)"', html)
                        title = title_match.group(1) if title_match else "快手视频"
                        return {
                            "title": title,
                            "author": "快手用户",
                            "duration": 0,
                            "cover": "",
                            "description": "",
                            "video_urls": [video_url],
                        }
                
                # 尝试API
                api_result = self._fetch_via_api(video_id)
                if api_result.get("video_urls"):
                    return api_result
                
                # 如果都失败了，抛出错误
                raise ValueError("无法从页面提取视频信息")
                
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取视频信息失败")
    
    def _fetch_via_api(self, video_id: str) -> dict:
        """通过 API 获取视频数据"""
        api_url = f"https://www.kuaishou.com/short-video/{video_id}"
        
        resp = self.session.get(api_url, timeout=self.timeout)
        html = resp.text
        
        # 提取视频信息
        title_match = re.search(r'"caption":"([^"]+)"', html)
        url_match = re.search(r'"playUrl":"(https?://[^"]+)"', html)
        
        return {
            "title": title_match.group(1) if title_match else "快手视频",
            "author": "快手用户",
            "duration": 0,
            "cover": "",
            "description": "",
            "video_urls": [url_match.group(1)] if url_match else [],
        }
    
    def _download_file(self, url: str, filepath: str,
                       progress_callback=None, log_callback=None,
                       chunk_size: int = 64 * 1024):
        """下载文件"""
        headers = {
            "Referer": "https://www.kuaishou.com",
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
