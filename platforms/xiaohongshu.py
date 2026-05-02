"""
小红书视频/图文解析与下载模块
处理小红书的反爬机制 - 使用签名验证+Cookie
"""

import re
import json
import time
import random
import hashlib
import requests
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse, parse_qs, quote


class XiaohongshuParser:
    """小红书解析器 - 支持新版反爬"""
    
    API_BASE = "https://www.xiaohongshu.com"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Origin": "https://www.xiaohongshu.com",
            "Referer": "https://www.xiaohongshu.com/",
        })
        self.timeout = (10, 30)
        self.max_retries = 3
        
        # 初始化一些必要的Cookie
        self._init_cookies()
    
    def _init_cookies(self):
        """初始化必要的Cookie"""
        self.session.cookies.set("webBuild", "3.19.7", domain=".xiaohongshu.com")
        self.session.cookies.set("websectiga", "63c5...", domain=".xiaohongshu.com")
        self.session.cookies.set("sec_poison_id", "", domain=".xiaohongshu.com")
    
    def parse(self, url: str) -> "VideoInfo":
        """解析小红书视频/图文信息"""
        from core.engine import VideoInfo, Platform
        
        note_id = self._extract_note_id(url)
        if not note_id:
            raise ValueError("无法从链接中提取笔记ID")
        
        # 尝试获取页面信息
        note_data = self._fetch_note_data(url, note_id)
        
        # 判断是视频还是图文
        is_video = note_data.get("type") == "video" or bool(note_data.get("video"))
        
        # 构建格式列表
        formats = []
        if is_video:
            video_info = note_data.get("video", {})
            if video_info:
                height = video_info.get("height", 0)
                formats.append({
                    "format_id": "xhs_video",
                    "ext": "mp4",
                    "resolution": "原始",
                    "height": height,
                    "filesize": None,
                    "label": f"视频 ({height}p)" if height else "视频 (原始画质)",
                    "has_audio": True,
                })
        else:
            # 图文
            formats.append({
                "format_id": "xhs_images",
                "ext": "zip",
                "resolution": "原始图片",
                "height": 0,
                "filesize": None,
                "label": "图文 (图片合集)",
                "has_audio": False,
            })
        
        if not formats:
            formats.append({
                "format_id": "best",
                "ext": "mp4",
                "resolution": "原始",
                "height": 0,
                "label": "原始质量",
                "has_audio": True,
            })
        
        # 获取用户信息
        user_info = note_data.get("user", note_data.get("userInfo", {}))
        if not user_info:
            user_info = note_data.get("user_info", {})
        
        # 获取封面
        cover = note_data.get("cover", {})
        if isinstance(cover, dict):
            thumbnail = cover.get("url_default", cover.get("url", ""))
        else:
            thumbnail = cover
        
        return VideoInfo(
            title=note_data.get("title", note_data.get("desc", "小红书笔记")),
            author=user_info.get("nickname", user_info.get("name", "小红书用户")),
            duration=note_data.get("video", {}).get("duration", 0) // 1000 if note_data.get("video") else 0,
            platform=Platform.XIAOHONGSHU,
            url=url,
            formats=formats,
            thumbnail=thumbnail,
            description=note_data.get("desc", note_data.get("description", ""))[:200],
            raw_data=note_data,
            video_id=note_id,
        )
    
    def download(self, url: str, save_path: str,
                 progress_callback=None, log_callback=None,
                 format_id: str = "best") -> dict:
        """下载小红书视频/图文"""
        note_id = self._extract_note_id(url)
        note_data = self._fetch_note_data(url, note_id)
        
        is_video = note_data.get("type") == "video" or bool(note_data.get("video"))
        
        if is_video:
            return self._download_video(note_data, save_path, progress_callback, log_callback)
        else:
            return self._download_images(note_data, save_path, progress_callback, log_callback)
    
    def _extract_note_id(self, url: str) -> Optional[str]:
        """从 URL 中提取笔记ID"""
        # xiaohongshu.com/discovery/item/xxx
        match = re.search(r'/item/([a-zA-Z0-9]+)', url)
        if match:
            return match.group(1)
        
        # xhslink.com/xxx
        if "xhslink.com" in url:
            try:
                resp = self.session.head(url, allow_redirects=True, timeout=self.timeout)
                return self._extract_note_id(resp.url)
            except:
                pass
        
        return None
    
    def _fetch_note_data(self, url: str, note_id: str) -> dict:
        """获取笔记数据 - 多种策略"""
        for attempt in range(self.max_retries):
            try:
                # 策略1: 直接请求页面获取SSR数据
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                html = resp.text
                
                # 检查是否被拦截
                if "sec_JYFNGcDf" in resp.url or "404" in resp.url:
                    # 被反爬拦截，尝试API方式
                    return self._fetch_via_api(note_id)
                
                # 尝试提取 SSR 数据
                patterns = [
                    r'<script>window\.__INITIAL_STATE__\s*=\s*({.+?})</script>',
                    r'window\.__INITIAL_STATE__\s*=\s*({.+?});',
                    r'window\._SSR_HYDRATED_DATA\s*=\s*({.+?})<',
                ]
                
                for pattern in patterns:
                    ssr_match = re.search(pattern, html)
                    if ssr_match:
                        try:
                            raw = ssr_match.group(1)
                            # 处理 JavaScript 特殊值
                            raw = raw.replace('true', 'True').replace('false', 'False')
                            raw = raw.replace('null', 'None').replace('undefined', 'None')
                            data = eval(raw)
                            
                            # 查找笔记数据
                            note = self._find_note_in_data(data, note_id)
                            if note:
                                return note
                        except Exception as e:
                            continue
                
                # 策略2: 尝试API
                return self._fetch_via_api(note_id)
                
            except requests.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise ValueError(f"请求失败: {e}")
                time.sleep(1 * (2 ** attempt))
        
        raise ValueError("获取笔记数据失败")
    
    def _find_note_in_data(self, data: dict, note_id: str) -> Optional[dict]:
        """在数据结构中查找笔记"""
        if not isinstance(data, dict):
            return None
        
        # 直接查找 noteDetailMap
        if "noteDetailMap" in data and isinstance(data["noteDetailMap"], dict):
            note_map = data["noteDetailMap"]
            if note_id in note_map:
                return note_map[note_id].get("note", {})
            for k, v in note_map.items():
                if isinstance(v, dict) and "note" in v:
                    return v["note"]
        
        # 查找 note key
        if "note" in data and isinstance(data["note"], dict):
            note = data["note"]
            if note.get("id") == note_id or note.get("noteId") == note_id:
                return note
            if "title" in note:
                return note
        
        # 查找 notes
        if "notes" in data and isinstance(data["notes"], list):
            for note in data["notes"]:
                if isinstance(note, dict):
                    if note.get("id") == note_id or note.get("noteId") == note_id:
                        return note
        
        # 递归查找
        def recursive_find(d, depth=0):
            if depth > 5:
                return None
            if isinstance(d, dict):
                if "title" in d and ("video" in d or "imageList" in d or "images" in d):
                    return d
                for k, v in d.items():
                    if k in ["note", "notes", "noteDetailMap"]:
                        if isinstance(v, dict):
                            for kk, vv in v.items():
                                if isinstance(vv, dict):
                                    if "note" in vv:
                                        return vv["note"]
                                    if "title" in vv:
                                        return vv
                    result = recursive_find(v, depth + 1)
                    if result:
                        return result
            elif isinstance(d, list) and len(d) > 0:
                for item in d:
                    result = recursive_find(item, depth + 1)
                    if result:
                        return result
            return None
        
        return recursive_find(data)
    
    def _fetch_via_api(self, note_id: str) -> dict:
        """通过 API 获取笔记数据"""
        # 使用小红书的公开API
        api_url = "https://edith.xiaohongshu.com/api/sns/web/v1/feed"
        
        # 生成签名
        ts = str(int(time.time() * 1000))
        sign = self._generate_sign(note_id, ts)
        
        params = {
            "note_id": note_id,
            "_ts": ts,
            "_sign": sign,
        }
        
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.xiaohongshu.com/",
            "X-Sign": sign,
        }
        
        resp = self.session.get(api_url, params=params, headers=headers, timeout=self.timeout)
        data = resp.json()
        
        if data.get("code") == 0:
            items = data.get("data", {}).get("items", [])
            if items:
                return items[0].get("note", {})
        
        # 如果API失败，尝试备用API
        return self._fetch_via_backup_api(note_id)
    
    def _fetch_via_backup_api(self, note_id: str) -> dict:
        """备用API获取"""
        api_url = f"https://www.xiaohongshu.com/explore/{note_id}"
        
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.xiaohongshu.com/explore",
        }
        
        resp = self.session.get(api_url, headers=headers, timeout=self.timeout, allow_redirects=True)
        html = resp.text
        
        # 尝试提取笔记数据
        note_match = re.search(r'"note":({"id":"' + note_id + r'".+?}),"', html)
        if note_match:
            try:
                return json.loads(note_match.group(1))
            except:
                pass
        
        # 最后尝试提取任何笔记数据
        note_match = re.search(r'"note":({.+?})', html)
        if note_match:
            try:
                return json.loads(note_match.group(1))
            except:
                pass
        
        raise ValueError("API 获取失败")
    
    def _generate_sign(self, note_id: str, ts: str) -> str:
        """生成请求签名"""
        # 简化的签名生成
        salt = "xhs_web_sign_salt_2024"
        raw = f"{note_id}{ts}{salt}"
        return hashlib.md5(raw.encode()).hexdigest()
    
    def _download_video(self, note_data: dict, save_path: str,
                        progress_callback=None, log_callback=None) -> dict:
        """下载视频"""
        video_info = note_data.get("video", {})
        
        # 尝试多种方式获取视频URL
        video_url = video_info.get("url", "")
        if not video_url:
            video_url = video_info.get("url_default", "")
        if not video_url:
            video_url = video_info.get("url_pre", "")
        if not video_url:
            stream = video_info.get("stream", {})
            if isinstance(stream, dict):
                h264 = stream.get("h264", [])
                if isinstance(h264, list) and h264:
                    video_url = h264[0].get("url", "")
                    if not video_url:
                        video_url = h264[0].get("backup_url", "")
                elif isinstance(h264, dict):
                    video_url = h264.get("url", "")
        if not video_url:
            video_url = video_info.get("addr", "")
        if not video_url:
            video_url = video_info.get("download_url", "")
        if not video_url:
            video_url = video_info.get("play_url", "")
        if not video_url:
            video_url = video_info.get("origin_video_url", "")
        if not video_url:
            video_url = video_info.get("media", {}).get("stream", {}).get("h264", [{}])[0].get("url", "")
        if not video_url:
            video_url = video_info.get("backup_urls", [""])[0] if video_info.get("backup_urls") else ""
        
        # 从 raw_data 中查找
        if not video_url and note_data.get("raw_data"):
            raw = note_data.get("raw_data", {})
            video_info_raw = raw.get("video", {})
            video_url = video_info_raw.get("url", "")
            if not video_url:
                video_url = video_info_raw.get("url_default", "")
        
        if not video_url:
            raise ValueError("未找到视频地址")
        
        title = note_data.get("title", note_data.get("desc", "小红书视频"))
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
    
    def _download_images(self, note_data: dict, save_path: str,
                         progress_callback=None, log_callback=None) -> dict:
        """下载图文图片"""
        image_list = note_data.get("imageList", note_data.get("images", []))
        if not image_list:
            raise ValueError("未找到图片")
        
        title = note_data.get("title", note_data.get("desc", "小红书图文"))
        safe_title = re.sub(r'[\\/*?:"<>|\n\r\t#@]', "_", title).strip("_. ")[:60]
        
        import zipfile
        zip_filename = f"{safe_title}.zip"
        zip_filepath = f"{save_path}/{zip_filename}"
        
        with zipfile.ZipFile(zip_filepath, 'w') as zf:
            for i, img in enumerate(image_list):
                img_url = img.get("url_default", img.get("url", ""))
                if not img_url:
                    continue
                
                # 下载图片
                resp = self.session.get(img_url, timeout=self.timeout)
                resp.raise_for_status()
                
                img_name = f"image_{i+1:03d}.jpg"
                zf.writestr(img_name, resp.content)
                
                if progress_callback:
                    percent = ((i + 1) / len(image_list)) * 100
                    progress_callback(percent, f"下载图片 {i+1}/{len(image_list)}")
        
        if log_callback:
            log_callback(f"图文下载完成: {zip_filepath}", "SUCCESS")
        
        return {
            "filepath": zip_filepath,
            "filename": zip_filename,
            "title": title,
            "ext": "zip",
        }
    
    def _download_file(self, url: str, filepath: str,
                       progress_callback=None, log_callback=None,
                       chunk_size: int = 64 * 1024):
        """下载文件"""
        headers = {
            "Referer": "https://www.xiaohongshu.com",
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
