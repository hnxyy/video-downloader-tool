"""
平台适配器 - 处理各平台特殊逻辑
"""

import re
import json
import time
import random
import requests
from typing import Optional, Dict, Any
from urllib.parse import urlparse, parse_qs


class PlatformAdapter:
    """平台适配器基类"""
    
    def __init__(self):
        self.session = requests.Session()
        self._setup_headers()
        
    def _setup_headers(self):
        """设置通用请求头"""
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        })
        
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取视频ID"""
        raise NotImplementedError
        
    def get_api_url(self, video_id: str) -> str:
        """获取API地址"""
        raise NotImplementedError
        
    def parse_response(self, response: Dict) -> Dict[str, Any]:
        """解析响应数据"""
        raise NotImplementedError


class XiaohongshuAdapter(PlatformAdapter):
    """小红书适配器"""
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取小红书笔记ID"""
        # 匹配 /discovery/item/xxxx 或 /explore/xxxx
        patterns = [
            r"/discovery/item/([a-zA-Z0-9]+)",
            r"/explore/([a-zA-Z0-9]+)",
            r"note/([a-zA-Z0-9]+)",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
                
        # 尝试从query参数获取
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        if "xhs_note_id" in query:
            return query["xhs_note_id"][0]
            
        return None
        
    def get_api_url(self, video_id: str) -> str:
        """小红书没有公开API，需要特殊处理"""
        return f"https://www.xiaohongshu.com/discovery/item/{video_id}"
        
    def get_page_info(self, url: str) -> Optional[Dict[str, Any]]:
        """从小红书页面提取信息"""
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            html = response.text
            
            # 提取初始数据
            match = re.search(r'<script>window\.__INITIAL_STATE__\s*=\s*({.+?})</script>', html)
            if match:
                data = json.loads(match.group(1))
                
                # 提取笔记信息
                note_data = data.get("note", {})
                if not note_data:
                    # 尝试其他结构
                    for key in data.keys():
                        if "note" in key.lower():
                            note_data = data[key]
                            break
                            
                if note_data:
                    return {
                        "title": note_data.get("title", "小红书笔记"),
                        "author": note_data.get("user", {}).get("nickname", "未知作者"),
                        "desc": note_data.get("desc", ""),
                        "images": note_data.get("imageList", []),
                        "video": note_data.get("video", {}),
                        "type": "video" if note_data.get("video") else "image",
                    }
                    
            # 备用方案：提取meta标签
            title_match = re.search(r'<meta property="og:title" content="([^"]+)"', html)
            desc_match = re.search(r'<meta property="og:description" content="([^"]+)"', html)
            
            if title_match:
                return {
                    "title": title_match.group(1),
                    "author": "小红书用户",
                    "desc": desc_match.group(1) if desc_match else "",
                    "type": "unknown",
                }
                
            return None
            
        except Exception as e:
            print(f"小红书解析错误: {e}")
            return None


class BilibiliAdapter(PlatformAdapter):
    """B站适配器"""
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取B站BV号"""
        # 匹配 BV号
        match = re.search(r"BV[a-zA-Z0-9]+", url)
        if match:
            return match.group(0)
            
        # 匹配短链接 b23.tv
        if "b23.tv" in url:
            try:
                response = self.session.head(url, allow_redirects=True, timeout=10)
                final_url = response.url
                match = re.search(r"BV[a-zA-Z0-9]+", final_url)
                if match:
                    return match.group(0)
            except:
                pass
                
        return None
        
    def get_api_url(self, bvid: str) -> str:
        """B站API"""
        return f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
        
    def get_video_info(self, bvid: str) -> Optional[Dict[str, Any]]:
        """获取B站视频信息"""
        try:
            api_url = self.get_api_url(bvid)
            
            headers = {
                **self.session.headers,
                "Referer": f"https://www.bilibili.com/video/{bvid}",
            }
            
            response = self.session.get(api_url, headers=headers, timeout=15)
            data = response.json()
            
            if data.get("code") == 0:
                video_data = data["data"]
                return {
                    "title": video_data.get("title", "B站视频"),
                    "author": video_data.get("owner", {}).get("name", "未知UP主"),
                    "duration": video_data.get("duration", 0),
                    "bvid": bvid,
                    "cid": video_data.get("cid"),
                    "aid": video_data.get("aid"),
                    "desc": video_data.get("desc", ""),
                    "pic": video_data.get("pic"),
                }
            else:
                print(f"B站API错误: {data.get('message')}")
                return None
                
        except Exception as e:
            print(f"B站解析错误: {e}")
            return None


class ToutiaoAdapter(PlatformAdapter):
    """今日头条适配器"""
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取头条视频ID"""
        # 匹配 /video/xxxx
        match = re.search(r"/video/(\d+)", url)
        if match:
            return match.group(1)
            
        # 匹配 group_id
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        if "group_id" in query:
            return query["group_id"][0]
            
        return None
        
    def get_api_url(self, video_id: str) -> str:
        """头条API"""
        return f"https://www.365yg.com/a{video_id}"
        
    def get_video_info(self, url: str) -> Optional[Dict[str, Any]]:
        """获取头条视频信息"""
        try:
            response = self.session.get(url, timeout=15)
            html = response.text
            
            # 提取标题
            title_match = re.search(r'<title>([^<]+)</title>', html)
            title = title_match.group(1).strip() if title_match else "头条视频"
            
            # 移除 "-今日头条" 后缀
            title = title.replace("-今日头条", "").strip()
            
            # 尝试提取视频信息
            video_match = re.search(r'videoId:\s*["\']([^"\']+)["\']', html)
            video_id = video_match.group(1) if video_match else None
            
            return {
                "title": title,
                "author": "头条作者",
                "video_id": video_id,
                "url": url,
            }
            
        except Exception as e:
            print(f"头条解析错误: {e}")
            return None


class DouyinAdapter(PlatformAdapter):
    """抖音适配器"""
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取抖音视频ID"""
        # 匹配 /video/xxxx
        match = re.search(r"/video/(\d+)", url)
        if match:
            return match.group(1)
            
        # 匹配短链接
        if "v.douyin.com" in url:
            try:
                response = self.session.head(url, allow_redirects=True, timeout=10)
                final_url = response.url
                match = re.search(r"/video/(\d+)", final_url)
                if match:
                    return match.group(1)
            except:
                pass
                
        return None
        
    def get_api_url(self, video_id: str) -> str:
        """抖音API"""
        return f"https://www.iesdouyin.com/web/api/v2/aweme/iteminfo/?item_ids={video_id}"
        
    def get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """获取抖音视频信息"""
        try:
            api_url = self.get_api_url(video_id)
            
            headers = {
                **self.session.headers,
                "Referer": "https://www.douyin.com/",
            }
            
            response = self.session.get(api_url, headers=headers, timeout=15)
            data = response.json()
            
            items = data.get("item_list", [])
            if items:
                item = items[0]
                video_info = item.get("video", {})
                play_addr = video_info.get("play_addr", {})
                
                return {
                    "title": item.get("desc", "抖音视频"),
                    "author": item.get("author", {}).get("nickname", "未知作者"),
                    "duration": video_info.get("duration", 0) // 1000,
                    "video_id": video_id,
                    "play_url": play_addr.get("url_list", [""])[0] if play_addr else None,
                    "cover": video_info.get("cover", {}).get("url_list", [""])[0] if video_info.get("cover") else None,
                }
                
            return None
            
        except Exception as e:
            print(f"抖音解析错误: {e}")
            return None


class WechatAdapter(PlatformAdapter):
    """微信公众号适配器"""
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """提取公众号视频参数"""
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        
        # 提取各个参数
        params = {}
        for key in ["vid", "mid", "idx", "__biz"]:
            if key in query:
                params[key] = query[key][0]
                
        return json.dumps(params) if params else None
        
    def get_video_info(self, url: str) -> Optional[Dict[str, Any]]:
        """获取公众号视频信息"""
        try:
            response = self.session.get(url, timeout=15)
            html = response.text
            
            # 提取标题
            title_match = re.search(r'var msg_title = [\'"]([^\'"]+)[\'"]', html)
            title = title_match.group(1) if title_match else "公众号视频"
            
            # 提取视频信息
            vid_match = re.search(r'var vid = [\'"]([^\'"]+)[\'"]', html)
            vid = vid_match.group(1) if vid_match else None
            
            return {
                "title": title,
                "author": "公众号",
                "vid": vid,
                "url": url,
            }
            
        except Exception as e:
            print(f"公众号解析错误: {e}")
            return None


def get_adapter(url: str):
    """根据URL获取对应的适配器"""
    url_lower = url.lower()
    
    if "xiaohongshu.com" in url_lower or "xhslink.com" in url_lower:
        return XiaohongshuAdapter()
    elif "bilibili.com" in url_lower or "b23.tv" in url_lower:
        return BilibiliAdapter()
    elif "toutiao.com" in url_lower or "ixigua.com" in url_lower or "365yg.com" in url_lower:
        return ToutiaoAdapter()
    elif "douyin.com" in url_lower:
        return DouyinAdapter()
    elif "mp.weixin.qq.com" in url_lower:
        return WechatAdapter()
    else:
        return None
