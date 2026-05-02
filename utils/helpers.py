"""
工具函数模块
"""

import os
import re
import time
from typing import Optional


def sanitize_filename(filename: str) -> str:
    """清理文件名，移除非法字符"""
    # Windows 非法字符: \ / : * ? " < > |
    filename = re.sub(r'[\\/*?:"<>|]', "_", filename)
    # 移除前后空格和点
    filename = filename.strip(". ")
    # 限制长度
    if len(filename) > 200:
        filename = filename[:200]
    return filename or "untitled"


def format_duration(seconds: Optional[int]) -> str:
    """格式化时长"""
    if not seconds:
        return "未知"
    
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes}:{secs:02d}"


def format_filesize(size_bytes: Optional[int]) -> str:
    """格式化文件大小"""
    if not size_bytes:
        return "未知"
    
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    
    return f"{size_bytes:.1f} TB"


def get_timestamp() -> str:
    """获取时间戳字符串"""
    return time.strftime("%Y%m%d_%H%M%S")


def ensure_dir(path: str) -> str:
    """确保目录存在"""
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
    return path


def is_valid_url(url: str) -> bool:
    """检查是否是有效的URL"""
    pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    return bool(pattern.match(url))


def truncate_text(text: str, max_length: int = 100) -> str:
    """截断文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."
