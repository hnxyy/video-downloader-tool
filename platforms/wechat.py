"""
微信公众号视频解析与下载模块
"""

import re
import json
import time
import requests
from typing import Optional
from urllib.parse import urlparse


class WechatParser:
    """微信公众号视频解析器"""
    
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
            "Referer": "https://mp.weixin.qq.com",
        })
        self.timeout = (10, 30)
        self.max_retries = 3
    
    def parse(self, url: str) -> "VideoInfo":
        """解析公众号视频信息"""
        from core.engine import VideoInfo, Platform
        
        # 获取文章页面
        article_data = self._fetch_article(url)
        
        # 提取视频信息
        video_info = article_data.get("video", {})
        
        formats = []
        if video_info:
            formats.append({
                "format_id": "wechat_video",
                "ext": "mp4",
                "resolution": "原始",
                "height": video_info.get("height", 0),
                "filesize": None,
                "label": "公众号视频 (原始画质)",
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
            title=article_data.get("title", "公众号视频"),
            author=article_data.get("author", "公众号"),
            duration=video_info.get("duration", 0) if video_info else 0,
            platform=Platform.WECHAT,
            url=url,
            formats=formats,
            thumbnail=video_info.get("cover", "") if video_info else None,
            description=article_data.get("description", "")[:200],
            raw_data=article_data,
            video_id="",
        )
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载公众号视频"""
        article_data = self._fetch_article(url)
        video_info = article_data.get("video", {})
        
        if not video_info:
            raise ValueError("未找到视频")
        
        video_url = video_info.get("url", "")
        if not video_url:
            raise ValueError("无法获取视频地址")
        
        title = article_data.get("title", "公众号视频")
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
    
    def _fetch_article(self, url: str) -> dict:
        """获取公众号文章数据"""
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                html = resp.text
                
                # 提取标题
                title_match = re.search(r'var msg_title = [\'"](.+?)[\'"];', html)
                title = title_match.group(1) if title_match else "公众号视频"
                
                # 提取视频信息
                video_match = re.search(r'var video_info = ({.+?});', html)
                video_data = {}
                if video_match:
                    try:
                        video_data = json.loads(video_match.group(1))
                    except:
                        pass
                
                # 尝试提取视频 URL
                vid_match = re.search(r'vid=([a-zA-Z0-9_-]+)', html)
                if vid_match and not video_data.get("url"):
                    vid = vid_match.group(1)
                    # 构建视频 URL
                    video_url = f"https://mp.weixin.qq.com/mp/videoplayer?action=get_mpvideo_url&vid={vid}"
                    video_data["url"] = video_url
                
                return {
                    "title": title,
                    "author": "公众号",
                    "video": video_data,
                    "description": "",
                }
                
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取文章失败")
    
    def _download_file(self, url: str, filepath: str,
                       progress_callback=None, log_callback=None,
                       chunk_size: int = 64 * 1024):
        """下载文件"""
        headers = {
            "Referer": "https://mp.weixin.qq.com",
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
