"""
番茄时钟 - 桌面 Pomodoro Timer
基于 Python tkinter 构建的桌面应用
"""

import tkinter as tk              # GUI 库
from tkinter import ttk, messagebox  # 主题组件和弹窗
import winsound                    # Windows 系统提示音
import json                        # 读写配置文件
import os                          # 检查配置文件是否存在

# ── 配置文件路径 ──────────────────────────────────────────────────────────
CONFIG_FILE = "pomodoro_config.json"

# ── 默认配置 ──────────────────────────────────────────────────────────────
# focus_time: 专注时长（秒）, short_break: 短休息时长（秒）
# long_break: 长休息时长（秒）, long_break_interval: 每几个番茄后长休息
DEFAULT_CONFIG = {
    "focus_time": 25 * 60,
    "short_break": 5 * 60,
    "long_break": 15 * 60,
    "long_break_interval": 4
}


def load_config():
    """从 JSON 文件加载配置，文件不存在或格式错误则返回默认值"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    """将当前配置写入 JSON 文件"""
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


class PomodoroApp:
    """番茄钟应用主类"""

    # 颜色主题：暗色系
    COLORS = {
        "bg": "#2B2B2B",         # 窗口背景
        "fg": "#FFFFFF",         # 文字主色
        "accent": "#E74C3C",     # 专注模式红色
        "accent2": "#2ECC71",    # 短休息模式绿色
        "accent3": "#3498DB",    # 长休息模式蓝色
        "card": "#363636",       # 圆环底色
        "text_secondary": "#AAAAAA",  # 辅助文字色
        "button_bg": "#404040",       # 按钮背景
        "button_hover": "#505050",    # 按钮悬停
    }

    def __init__(self):
        """初始化：加载配置、创建窗口、设置变量、构建UI"""
        self.config = load_config()          # 加载保存的配置
        self.root = tk.Tk()                  # 主窗口
        self.root.title("番茄时钟")

        # 窗口居中：计算屏幕中心位置，最小值为 0 防止负坐标
        x = max((self.root.winfo_screenwidth() - 420) // 2, 0)
        y = max((self.root.winfo_screenheight() - 520) // 2, 0)
        self.root.geometry(f"420x520+{x}+{y}")
        self.root.configure(bg=self.COLORS["bg"])  # 设置背景色
        self.root.resizable(False, False)           # 禁止调整大小

        # ── 状态变量 ──
        # state 取值: idle(空闲) | focus(专注) | short_break(短休息)
        #           | long_break(长休息) | paused(暂停)
        self.state = "idle"
        self.time_left = self.config["focus_time"]   # 当前剩余时间（秒）
        self.total_time = self.config["focus_time"]  # 当前阶段总时长（秒）
        self.completed_pomodoros = 0                  # 已完成的番茄数
        self.running = False                           # 计时器是否在运行
        self.timer_id = None                           # after() 返回的定时器ID
        self._saved_state = "focus"                    # 暂停前保存的状态，用于恢复

        self.setup_ui()       # 构建界面
        self.update_display() # 刷新显示

    # ══════════════════════════════════════════════════════════════════════
    #  UI 构建
    # ══════════════════════════════════════════════════════════════════════

    def setup_ui(self):
        """构建应用界面：标题、计数器、Canvas圆环、按钮、模式切换、设置入口"""
        # ── 标题 ──
        title = tk.Label(
            self.root, text="🍅 番茄时钟", font=("Segoe UI", 20, "bold"),
            bg=self.COLORS["bg"], fg=self.COLORS["fg"]
        )
        title.pack(pady=(20, 5))

        # ── 番茄计数器 ──
        self.count_label = tk.Label(
            self.root, text="已完成 0 个番茄",
            font=("Segoe UI", 10), bg=self.COLORS["bg"], fg=self.COLORS["text_secondary"]
        )
        self.count_label.pack(pady=(0, 15))

        # ── 圆形倒计时画布 ──
        self.canvas = tk.Canvas(
            self.root, width=260, height=260, bg=self.COLORS["bg"],
            highlightthickness=0  # 去掉默认边框
        )
        self.canvas.pack()

        # 底部的固定圆环（浅灰色）
        self.canvas.create_oval(10, 10, 250, 250, outline=self.COLORS["card"],
                                width=8, tags="bg_circle")

        # 顶部的进度弧（根据剩余比例动态改变角度）
        # start=90 表示从12点钟方向开始，extent 动态更新
        self.arc = self.canvas.create_arc(10, 10, 250, 250, start=90, extent=0,
                                          outline="", fill="",
                                          style=tk.ARC, width=8, tags="progress")
        self.canvas.itemconfig("progress", outline=self.COLORS["accent"])

        # 中央大号时间文字（如 "25:00"）
        self.timer_text = self.canvas.create_text(
            130, 130, text="25:00", font=("Segoe UI", 48, "bold"),
            fill=self.COLORS["fg"], tags="timer_text"
        )

        # 状态文字（如 "准备就绪"、"专注中..."）
        self.status_text = self.canvas.create_text(
            130, 175, text="准备就绪", font=("Segoe UI", 11),
            fill=self.COLORS["text_secondary"], tags="status_text"
        )

        # ── 控制按钮行 ──
        btn_frame = tk.Frame(self.root, bg=self.COLORS["bg"])
        btn_frame.pack(pady=(12, 8))

        self.start_btn = self._make_button(
            btn_frame, "▶  开始", self.toggle_start, self.COLORS["accent2"]
        )
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.reset_btn = self._make_button(
            btn_frame, "⟳  重置", self.reset_timer, self.COLORS["button_bg"]
        )
        self.reset_btn.pack(side=tk.LEFT, padx=6)

        self.skip_btn = self._make_button(
            btn_frame, "⏭  跳过", self.skip_phase, self.COLORS["button_bg"]
        )
        self.skip_btn.pack(side=tk.LEFT, padx=6)

        # ── 模式快速切换行 ──
        mode_frame = tk.Frame(self.root, bg=self.COLORS["bg"])
        mode_frame.pack(pady=(6, 0))

        self.focus_btn = self._make_small_button(
            mode_frame, "专注", lambda: self.switch_mode("focus"), self.COLORS["accent"]
        )
        self.focus_btn.pack(side=tk.LEFT, padx=4)

        self.short_btn = self._make_small_button(
            mode_frame, "短休", lambda: self.switch_mode("short_break"), self.COLORS["accent3"]
        )
        self.short_btn.pack(side=tk.LEFT, padx=4)

        self.long_btn = self._make_small_button(
            mode_frame, "长休", lambda: self.switch_mode("long_break"), self.COLORS["accent3"]
        )
        self.long_btn.pack(side=tk.LEFT, padx=4)

        # ── 设置按钮 ──
        settings_btn = tk.Button(
            self.root, text="⚙  设置", font=("Segoe UI", 9),
            bg=self.COLORS["button_bg"], fg=self.COLORS["fg"],
            relief=tk.FLAT, padx=12, pady=4, cursor="hand2",
            activebackground=self.COLORS["button_hover"],
            activeforeground=self.COLORS["fg"],
            command=self.open_settings
        )
        settings_btn.pack(pady=(12, 16))

    def _make_button(self, parent, text, cmd, color):
        """创建主操作按钮"""
        return tk.Button(
            parent, text=text, font=("Segoe UI", 11, "bold"),
            bg=color, fg=self.COLORS["fg"], relief=tk.FLAT,
            padx=16, pady=6, cursor="hand2", command=cmd,
            activebackground=self.COLORS["button_hover"],
            activeforeground=self.COLORS["fg"]
        )

    def _make_small_button(self, parent, text, cmd, color):
        """创建模式切换小按钮（仅文字颜色不同）"""
        btn = tk.Button(
            parent, text=text, font=("Segoe UI", 9),
            bg=self.COLORS["button_bg"], fg=color, relief=tk.FLAT,
            padx=10, pady=3, cursor="hand2", command=cmd,
            activebackground=self.COLORS["button_hover"],
            activeforeground=color
        )
        return btn

    # ══════════════════════════════════════════════════════════════════════
    #  计时器核心逻辑
    # ══════════════════════════════════════════════════════════════════════

    def format_time(self, secs):
        """将秒数转换为 MM:SS 格式"""
        m, s = divmod(int(secs), 60)
        return f"{m:02d}:{s:02d}"

    def update_display(self):
        """刷新界面：更新时间文字、进度环角度、状态文字、番茄计数"""
        # 更新中央时间
        self.canvas.itemconfig("timer_text", text=self.format_time(self.time_left))

        # 更新进度环：剩余时间占总时间的比例 * 360度
        if self.total_time > 0:
            extent = 360 * (self.time_left / self.total_time)
            self.canvas.itemconfig("progress", extent=extent)

        # 根据当前状态更新状态文字和圆环颜色
        phase_map = {
            "idle": ("准备就绪", self.COLORS["text_secondary"]),
            "focus": ("专注中...", self.COLORS["accent"]),
            "short_break": ("短休息中", self.COLORS["accent2"]),
            "long_break": ("长休息中", self.COLORS["accent3"]),
            "paused": ("已暂停", self.COLORS["text_secondary"]),
        }
        text, color = phase_map.get(self.state, ("", self.COLORS["text_secondary"]))
        self.canvas.itemconfig("status_text", text=text)
        self.canvas.itemconfig("progress", outline=color)

        # 更新番茄计数
        self.count_label.config(text=f"已完成 {self.completed_pomodoros} 个番茄")

    def tick(self):
        """每秒回调函数：减少剩余时间并刷新界面，到 0 时触发结束"""
        if not self.running:
            return
        if self.time_left > 0:
            self.time_left -= 1
            self.update_display()
            # 递归调度自身，实现稳定的秒级倒计时
            self.timer_id = self.root.after(1000, self.tick)
        else:
            self.timer_finished()

    def timer_finished(self):
        """倒计时结束处理：发出提示音，根据当前状态切换下一阶段"""
        self.running = False
        self._beep()

        if self.state == "focus":
            # 专注完成：番茄计数 +1，弹窗提示，自动进入休息
            self.completed_pomodoros += 1
            self.count_label.config(text=f"已完成 {self.completed_pomodoros} 个番茄")
            self.state = "idle"
            messagebox.showinfo("番茄完成", "专注时间结束！休息一下吧 🎉")
            self._start_break()
        else:
            # 休息完成：弹窗提示，回到专注准备状态
            self.state = "idle"
            messagebox.showinfo("休息结束", "休息结束，开始新的专注吧！")
            self._reset_to_focus()

        self.update_display()

    def _start_break(self):
        """
        专注结束后自动进入休息
        规则：每完成 long_break_interval 个番茄 → 长休息，否则短休息
        """
        interval = self.config["long_break_interval"]
        if self.completed_pomodoros % interval == 0:
            self.switch_mode("long_break")
        else:
            self.switch_mode("short_break")
        # 自动开始休息计时
        self.toggle_start()

    def _reset_to_focus(self):
        """休息结束后重置到专注模式"""
        self.time_left = self.config["focus_time"]
        self.total_time = self.config["focus_time"]
        self.state = "idle"
        self.running = False

    # ══════════════════════════════════════════════════════════════════════
    #  用户控制
    # ══════════════════════════════════════════════════════════════════════

    def toggle_start(self):
        """
        开始/暂停切换：处理三种情况
        - idle 状态 → 自动选择专注模式并开始
        - 暂停状态 → 恢复计时
        - 运行中 → 暂停计时
        """
        if self.state == "idle":
            # 空闲时点击"开始" → 进入专注模式
            self._select_default_mode()

        if self.state == "paused":
            # 从暂停恢复：恢复之前保存的状态
            self.running = True
            self.state = self._saved_state
            self.start_btn.config(text="⏸  暂停")
            self.tick()

        elif self.running:
            # 正在运行 → 暂停
            self.running = False
            self._saved_state = self.state   # 保存当前状态以备恢复
            self.state = "paused"
            self.start_btn.config(text="▶  继续")
            self.update_display()

        else:
            # 就绪状态（刚切换了模式）→ 开始计时
            self.running = True
            self.start_btn.config(text="⏸  暂停")
            self.tick()

    def _select_default_mode(self):
        """空闲点击开始时，自动设为专注模式"""
        self.time_left = self.config["focus_time"]
        self.total_time = self.config["focus_time"]
        self.state = "focus"

    def reset_timer(self):
        """重置为专注初始状态"""
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)  # 取消正在执行的定时器
            self.timer_id = None
        self.state = "idle"
        self.time_left = self.config["focus_time"]
        self.total_time = self.config["focus_time"]
        self.start_btn.config(text="▶  开始")
        self.update_display()

    def skip_phase(self):
        """跳过当前阶段，直接触发结束逻辑"""
        if self.state == "idle":
            return  # 空闲时不允许跳过
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.time_left = 1  # 设为 1 秒，下一 tick 即触发结束
        self.timer_finished()

    def switch_mode(self, mode):
        """手动切换到指定模式：专注 / 短休息 / 长休息"""
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.state = mode

        # 根据模式选择对应的配置键和颜色
        mapping = {
            "focus": ("focus_time", self.COLORS["accent"]),
            "short_break": ("short_break", self.COLORS["accent2"]),
            "long_break": ("long_break", self.COLORS["accent3"]),
        }
        key, _ = mapping[mode]
        self.total_time = self.config[key]
        self.time_left = self.total_time
        self.start_btn.config(text="▶  开始")
        self.update_display()

    # ══════════════════════════════════════════════════════════════════════
    #  设置对话框
    # ══════════════════════════════════════════════════════════════════════

    def open_settings(self):
        """
        打开设置窗口（模态对话框）
        可配置：专注时长、短休息、长休息、长休息间隔
        """
        win = tk.Toplevel(self.root)
        win.title("设置")
        wx = max((self.root.winfo_screenwidth() - 360) // 2, 0)
        wy = max((self.root.winfo_screenheight() - 320) // 2, 0)
        win.geometry(f"360x320+{wx}+{wy}")
        win.configure(bg=self.COLORS["bg"])
        win.resizable(False, False)
        win.transient(self.root)  # 设置父窗口
        win.grab_set()            # 模态：禁止操作主窗口

        # 配置字段定义：(配置键, 显示标签, 默认值)
        fields = [
            ("focus_time", "专注时长 (分钟)", 25),
            ("short_break", "短休息 (分钟)", 5),
            ("long_break", "长休息 (分钟)", 15),
            ("long_break_interval", "长休息间隔 (个番茄)", 4),
        ]
        entries = {}

        # 生成表单行
        for i, (key, label, default) in enumerate(fields):
            tk.Label(win, text=label, font=("Segoe UI", 10),
                     bg=self.COLORS["bg"], fg=self.COLORS["fg"]).grid(
                row=i, column=0, padx=15, pady=(12, 2), sticky="w")

            # 时间类字段存储为秒，显示时转为分钟
            val = self.config.get(key, default)
            if "break_interval" not in key:
                display_val = str(val // 60)   # 秒 → 分钟
            else:
                display_val = str(val)          # 次数直接显示

            v = tk.StringVar(value=display_val)
            e = ttk.Entry(win, textvariable=v, width=10, font=("Segoe UI", 11))
            e.grid(row=i, column=1, padx=15, pady=(12, 2), sticky="e")
            entries[key] = v

        def save():
            """保存设置：校验输入 → 更新配置 → 写入文件 → 重置计时器"""
            try:
                for key, var in entries.items():
                    val = int(var.get())
                    if "break_interval" not in key:
                        if val < 1 or val > 120:
                            raise ValueError
                        self.config[key] = val * 60  # 分钟转秒
                    else:
                        if val < 1:
                            raise ValueError
                        self.config[key] = val
                save_config(self.config)  # 写入 JSON 文件
                self.reset_timer()        # 重置计时器以应用新配置
                win.destroy()
            except ValueError:
                messagebox.showerror("错误", "请输入有效的正整数 (专注/休息: 1-120)")

        # 保存/取消按钮
        btn_frame = tk.Frame(win, bg=self.COLORS["bg"])
        btn_frame.grid(row=len(fields), column=0, columnspan=2, pady=(18, 15))

        ttk.Button(btn_frame, text="保存", command=save).pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_frame, text="取消", command=win.destroy).pack(side=tk.LEFT, padx=6)

    def _beep(self):
        """播放 Windows 系统提示音"""
        try:
            winsound.PlaySound("SystemHand", winsound.SND_ALIAS)
        except:
            pass  # 没有声卡或不支持时静默忽略

    # ══════════════════════════════════════════════════════════════════════
    #  启动
    # ══════════════════════════════════════════════════════════════════════

    def run(self):
        """启动主窗口事件循环"""
        self.root.mainloop()


# ── 入口 ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = PomodoroApp()
    app.run()
