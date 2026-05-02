"""
多平台视频下载工具 - 主入口
支持：小红书、B站、今日头条、抖音、微信公众号
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.main_window import main

if __name__ == "__main__":
    main()
