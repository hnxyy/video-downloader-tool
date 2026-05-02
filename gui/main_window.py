"""
GUI 主界面 - tkinter 实现
"""

import os
import sys
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
from threading import Thread
from typing import Optional

from core.engine import DownloadEngine, VideoInfo


class MainWindow:
    """主窗口"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("多平台视频下载工具")
        self.root.geometry("800x700")
        self.root.minsize(700, 600)
        
        # 初始化下载引擎
        self.engine = DownloadEngine()
        self.engine.on_log = self._on_log
        self.engine.on_progress = self._on_progress
        
        # 当前解析的视频信息
        self.current_video: Optional[VideoInfo] = None
        
        self._build_ui()
        
    def _build_ui(self):
        """构建界面"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 平台选择
        platform_frame = ttk.LabelFrame(main_frame, text="选择平台", padding="10")
        platform_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.platform_var = tk.StringVar(value="auto")
        platforms = [
            ("自动检测", "auto"),
            ("小红书", "小红书"),
            ("B站", "B站"),
            ("今日头条", "今日头条"),
            ("抖音", "抖音"),
            ("快手", "快手"),
            ("YouTube", "YouTube"),
        ]
        
        for text, value in platforms:
            ttk.Radiobutton(
                platform_frame, text=text, value=value, 
                variable=self.platform_var
            ).pack(side=tk.LEFT, padx=5)
        
        # 链接输入
        url_frame = ttk.LabelFrame(main_frame, text="视频链接", padding="10")
        url_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.url_entry = ttk.Entry(url_frame)
        self.url_entry.pack(fill=tk.X, side=tk.LEFT, expand=True, padx=(0, 5))
        
        # 设置默认链接（示例链接）
        self._default_urls = {
            "B站": "https://www.bilibili.com/video/BV1Li421274T",
            "抖音": "https://www.douyin.com/video/7612873938507307451",
            "今日头条": "https://www.toutiao.com/video/7251156097326252600/",
            "小红书": "https://www.xiaohongshu.com/discovery/item/69e31f1c000000001a02909d?source=webshare&xhsshare=pc_web&xsec_token=AB48oZRX1Xf2n7BIvBu6_dS_Meib4AdZf3Aps2BS3M3Ww=&xsec_source=pc_share",
        }
        
        # 平台选择变化时更新默认链接
        self.platform_var.trace_add("write", self._on_platform_change)
        
        ttk.Button(
            url_frame, text="粘贴", command=self._paste_url
        ).pack(side=tk.LEFT, padx=2)
        
        # 操作按钮
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.parse_btn = ttk.Button(
            btn_frame, text="🔍 解析视频", command=self._parse_video
        )
        self.parse_btn.pack(side=tk.LEFT, padx=5)
        
        self.download_btn = ttk.Button(
            btn_frame, text="⬇️ 下载视频", 
            command=self._download_video,
            state=tk.DISABLED
        )
        self.download_btn.pack(side=tk.LEFT, padx=5)
        
        self.cancel_btn = ttk.Button(
            btn_frame, text="❌ 取消", 
            command=self._cancel_download,
            state=tk.DISABLED
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=5)
        
        # 保存路径 - 默认为可执行文件所在目录下的 downloads 文件夹
        path_frame = ttk.LabelFrame(main_frame, text="保存位置", padding="10")
        path_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 获取默认下载路径（可执行文件所在目录/downloads）
        default_download_path = self._get_default_download_path()
        self.path_var = tk.StringVar(value=default_download_path)
        path_entry = ttk.Entry(path_frame, textvariable=self.path_var)
        path_entry.pack(fill=tk.X, side=tk.LEFT, expand=True, padx=(0, 5))
        
        ttk.Button(
            path_frame, text="浏览...", command=self._choose_path
        ).pack(side=tk.LEFT)
        
        # 视频信息展示
        info_frame = ttk.LabelFrame(main_frame, text="视频信息", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.info_text = tk.Text(info_frame, height=4, wrap=tk.WORD, state=tk.DISABLED)
        self.info_text.pack(fill=tk.X)
        
        # 格式选择
        format_frame = ttk.LabelFrame(main_frame, text="清晰度选择", padding="10")
        format_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.format_var = tk.StringVar()
        self.format_combo = ttk.Combobox(
            format_frame, textvariable=self.format_var, state="readonly"
        )
        self.format_combo.pack(fill=tk.X)
        
        # 进度条
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var, maximum=100
        )
        self.progress_bar.pack(fill=tk.X)
        
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(progress_frame, textvariable=self.status_var).pack(anchor=tk.W)
        
        # 日志输出
        log_frame = ttk.LabelFrame(main_frame, text="下载日志", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, state=tk.DISABLED,
            bg="#1e1e1e", fg="#d4d4d4", font=("Consolas", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # 配置日志标签颜色
        self.log_text.tag_configure("INFO", foreground="#d4d4d4")
        self.log_text.tag_configure("WARNING", foreground="#ffcc00")
        self.log_text.tag_configure("ERROR", foreground="#ff6b6b")
        self.log_text.tag_configure("SUCCESS", foreground="#4ec9b0")
        
    def _on_platform_change(self, *args):
        """平台选择变化时更新默认链接"""
        platform = self.platform_var.get()
        if platform in self._default_urls:
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, self._default_urls[platform])
    
    def _get_default_download_path(self) -> str:
        """获取默认下载路径（可执行文件所在目录/downloads）"""
        try:
            # 获取可执行文件或脚本的目录
            if getattr(sys, 'frozen', False):
                # 打包后的可执行文件
                exe_dir = os.path.dirname(sys.executable)
            else:
                # 开发环境，使用脚本所在目录
                exe_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            
            download_path = os.path.join(exe_dir, "downloads")
            os.makedirs(download_path, exist_ok=True)
            return download_path
        except Exception:
            # 如果出错，使用当前目录
            return os.path.join(os.getcwd(), "downloads")
    
    def _paste_url(self):
        """粘贴剪贴板内容"""
        try:
            url = self.root.clipboard_get()
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, url)
        except:
            pass
    
    def _choose_path(self):
        """选择保存路径"""
        path = filedialog.askdirectory(initialdir=self.path_var.get())
        if path:
            self.path_var.set(path)
            self.engine.set_save_path(path)
    
    def _log(self, message: str, level: str = "INFO"):
        """添加日志"""
        self.root.after(0, lambda: self._add_log(message, level))
    
    def _add_log(self, message: str, level: str = "INFO"):
        """添加日志到文本框"""
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{level}] {message}\n", level)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)
    
    def _on_log(self, message: str, level: str = "INFO"):
        """日志回调"""
        self._log(message, level)
    
    def _on_progress(self, percent: float, message: str):
        """进度回调"""
        self.root.after(0, lambda: self._update_progress(percent, message))
    
    def _update_progress(self, percent: float, message: str):
        """更新进度"""
        self.progress_var.set(percent)
        self.status_var.set(message)
    
    def _parse_video(self):
        """解析视频"""
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("警告", "请输入视频链接")
            return
        
        # 清空之前的信息
        self.current_video = None
        self.format_combo.set("")
        self.format_combo["values"] = []
        self.download_btn.configure(state=tk.DISABLED)
        
        self._log(f"开始解析: {url}")
        self._update_progress(0, "解析中...")
        
        # 在后台线程中解析
        def parse():
            try:
                video_info = self.engine.parse_video(url)
                if video_info:
                    self.root.after(0, lambda: self._show_video_info(video_info))
                else:
                    self._log("解析失败，请检查链接是否正确", "ERROR")
                    self._update_progress(0, "解析失败")
            except Exception as e:
                self._log(f"解析异常: {str(e)}", "ERROR")
                self._update_progress(0, "解析失败")
        
        Thread(target=parse, daemon=True).start()
    
    def _show_video_info(self, video_info: VideoInfo):
        """显示视频信息"""
        self.current_video = video_info
        
        # 更新信息文本
        info = (
            f"标题: {video_info.title}\n"
            f"作者: {video_info.author}\n"
            f"平台: {video_info.platform}\n"
            f"时长: {video_info.duration_string}"
        )
        self.info_text.configure(state=tk.NORMAL)
        self.info_text.delete("1.0", tk.END)
        self.info_text.insert("1.0", info)
        self.info_text.configure(state=tk.DISABLED)
        
        # 更新格式选择
        format_labels = []
        format_values = []
        for fmt in video_info.formats:
            label = fmt.get("label", fmt.get("format_id", "未知"))
            format_labels.append(label)
            format_values.append(fmt.get("format_id", "best"))
        
        self.format_combo["values"] = format_labels
        if format_labels:
            self.format_combo.current(0)
        
        self.download_btn.configure(state=tk.NORMAL)
        self._update_progress(0, "解析完成，可以下载")
        self._log(f"解析完成: {video_info.title}")
    
    def _download_video(self):
        """下载视频"""
        if not self.current_video:
            messagebox.showwarning("警告", "请先解析视频")
            return
        
        url = self.current_video.url
        
        # 获取选中的格式
        format_idx = self.format_combo.current()
        if format_idx >= 0 and format_idx < len(self.current_video.formats):
            format_id = self.current_video.formats[format_idx].get("format_id", "best")
        else:
            format_id = "best"
        
        self._log(f"开始下载，格式: {format_id}")
        self._update_progress(0, "下载中...")
        
        # 更新按钮状态
        self.parse_btn.configure(state=tk.DISABLED)
        self.download_btn.configure(state=tk.DISABLED)
        self.cancel_btn.configure(state=tk.NORMAL)
        
        # 在后台线程中下载
        def download():
            try:
                success = self.engine.download(url, format_id)
                if success:
                    self._log("下载完成!", "SUCCESS")
                else:
                    self._log("下载失败", "ERROR")
            except Exception as e:
                self._log(f"下载异常: {str(e)}", "ERROR")
            finally:
                self.root.after(0, self._reset_buttons)
        
        Thread(target=download, daemon=True).start()
    
    def _cancel_download(self):
        """取消下载"""
        self.engine.cancel()
        self._reset_buttons()
    
    def _reset_buttons(self):
        """重置按钮状态"""
        self.parse_btn.configure(state=tk.NORMAL)
        self.download_btn.configure(
            state=tk.NORMAL if self.current_video else tk.DISABLED
        )
        self.cancel_btn.configure(state=tk.DISABLED)
    
    def run(self):
        """运行主循环"""
        self.root.mainloop()


def main():
    app = MainWindow()
    app.run()


if __name__ == "__main__":
    main()
