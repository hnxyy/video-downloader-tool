"""
B站视频解析与下载模块
处理 B站 的反爬机制（412 错误）
"""

import re
import json
import time
import random
import requests
from typing import Optional
from urllib.parse import urlparse, parse_qs


class BilibiliParser:
    """B站视频解析器"""
    
    API_BASE = "https://api.bilibili.com"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": "https://www.bilibili.com",
            "Origin": "https://www.bilibili.com",
        })
        self.timeout = (10, 30)
        self.max_retries = 3
    
    def parse(self, url: str) -> "VideoInfo":
        """解析 B站 视频信息"""
        from core.engine import VideoInfo, Platform
        
        bvid = self._extract_bvid(url)
        if not bvid:
            raise ValueError("无法从链接中提取 BV 号")
        
        # 获取视频基本信息
        video_info = self._get_video_info(bvid)
        
        # 获取视频下载地址
        cid = video_info.get("cid", 0)
        download_urls = self._get_download_urls(bvid, cid)
        
        # 构建格式列表
        formats = []
        for quality in download_urls.get("accept_quality", []):
            desc = download_urls.get("accept_description", [])
            idx = download_urls.get("accept_quality", []).index(quality)
            desc_text = desc[idx] if idx < len(desc) else f"{quality}P"
            
            formats.append({
                "format_id": str(quality),
                "ext": "mp4",
                "resolution": f"{quality}p",
                "height": quality,
                "filesize": None,
                "label": f"{desc_text} ({quality}p)",
                "has_audio": True,
            })
        
        if not formats:
            formats.append({
                "format_id": "best",
                "ext": "mp4",
                "resolution": "最佳",
                "height": 0,
                "label": "最佳质量 (自动选择)",
                "has_audio": True,
            })
        
        return VideoInfo(
            title=video_info.get("title", "未知标题"),
            author=video_info.get("owner", {}).get("name", "未知作者"),
            duration=video_info.get("duration", 0),
            platform=Platform.BILIBILI,
            url=url,
            formats=formats,
            thumbnail=video_info.get("pic", ""),
            description=video_info.get("desc", "")[:200],
            raw_data=video_info,
            video_id=bvid,
        )
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载 B站 视频"""
        bvid = self._extract_bvid(url)
        video_info = self._get_video_info(bvid)
        cid = video_info.get("cid", 0)
        
        # 获取下载地址
        download_urls = self._get_download_urls(bvid, cid)
        
        # 选择最佳质量
        if format_id == "best":
            durl = download_urls.get("durl", [])
            if durl:
                video_url = durl[0].get("url", "")
            else:
                raise ValueError("无法获取下载地址")
        else:
            # 使用指定质量
            durl = download_urls.get("durl", [])
            if durl:
                video_url = durl[0].get("url", "")
            else:
                raise ValueError("无法获取下载地址")
        
        # 下载文件
        title = video_info.get("title", f"bilibili_{bvid}")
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
    
    def _extract_bvid(self, url: str) -> Optional[str]:
        """从 URL 中提取 BV 号"""
        # 标准 BV 号格式
        match = re.search(r'BV[0-9A-Za-z]{10}', url)
        if match:
            return match.group(0)
        
        # 短链接可能需要解析
        if "b23.tv" in url:
            try:
                resp = self.session.head(url, allow_redirects=True, timeout=self.timeout)
                return self._extract_bvid(resp.url)
            except:
                pass
        
        return None
    
    def _get_video_info(self, bvid: str) -> dict:
        """获取视频基本信息"""
        url = f"{self.API_BASE}/x/web-interface/view"
        params = {"bvid": bvid}
        
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                data = resp.json()
                
                if data.get("code") == 0:
                    return data.get("data", {})
                elif data.get("code") == -412:
                    # 被拦截，等待后重试
                    time.sleep(2 ** attempt + random.random())
                    continue
                else:
                    raise ValueError(f"API 错误: {data.get('message', '未知错误')}")
                    
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取视频信息失败")
    
    def _get_download_urls(self, bvid: str, cid: int) -> dict:
        """获取视频下载地址"""
        url = f"{self.API_BASE}/x/player/playurl"
        params = {
            "bvid": bvid,
            "cid": cid,
            "qn": 80,  # 默认 1080P
            "fnval": 0,
            "fourk": 1,
        }
        
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                data = resp.json()
                
                if data.get("code") == 0:
                    return data.get("data", {})
                elif data.get("code") == -412:
                    time.sleep(2 ** attempt + random.random())
                    continue
                else:
                    raise ValueError(f"API 错误: {data.get('message', '未知错误')}")
                    
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取下载地址失败")
    
    def _download_file(self, url: str, filepath: str,
                       progress_callback=None, log_callback=None,
                       chunk_size: int = 64 * 1024):
        """下载文件"""
        headers = {
            "Referer": "https://www.bilibili.com",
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
