"""校验实验室页面。"""

import math
import re
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

# 允许直接运行 app/views/checksum_view.py 进行页面预览。
if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parents[2]
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

from app.common.widgets import StepPlayer
from app.core import checksum, crc, hamming, matrix, parity
from app.common.theme import (
    COLOR_BACKGROUND,
    COLOR_ERROR,
    COLOR_PASS,
    COLOR_PRIMARY,
    FONT_FAMILY,
)

# 演示字号比公共主题大 1 磅，便于课堂投影查看。
FONT_NORMAL = (FONT_FAMILY, 11)
FONT_BOLD = (FONT_FAMILY, 11, "bold")


def _mix_colors(start, end, ratio):
    start = start.lstrip("#")
    end = end.lstrip("#")
    channels = []
    for index in (0, 2, 4):
        start_value = int(start[index:index + 2], 16)
        end_value = int(end[index:index + 2], 16)
        value = round(start_value + (end_value - start_value) * ratio)
        channels.append(f"{value:02X}")
    return "#" + "".join(channels)


def _rounded_rectangle(canvas, x1, y1, x2, y2, radius=6, **kwargs):
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


GLOSSARY = {
    "parity": (
        ("校验位", "补在帧末尾的那 1 位，让整帧 1 的个数保持固定的奇偶性。"),
        ("偶校验 / 奇校验", "偶校验把 1 的个数凑成偶数；奇校验凑成奇数。"),
        ("检错", "只能判断数据变没变，不指出是哪一位。"),
        ("候选错误位", "每一位翻过来都可能让校验通过，所以不唯一，只能请求重传。"),
    ),
    "matrix": (
        ("行校验位", "每行末尾补一位，让该行 1 的个数为偶数（偶校验时）。"),
        ("列校验位", "每列底部补一位，让该列 1 的个数为偶数。"),
        ("交叉点", "出错的那一行和那一列同时校验失败，交点就是错误位置。"),
        ("总校验位", "右下角那一位，对行、列校验位再算一次奇偶。"),
    ),
    "crc": (
        ("生成多项式", "0x1021，相当于除法里的除数，只是用 0/1 的模 2 形式表示。"),
        ("模 2 除法", "一位一位只做异或，不借位、不进位。"),
        ("补 0", "计算前先在数据末尾补 16 个 0，给余数腾出位置。"),
        ("余数", "除完后剩下的 16 位，就是 CRC 校验值（附在帧尾）。"),
        ("校验通过", "接收端把整帧再除一次，余数为 0 就认为没有损坏。"),
    ),
    "inet": (
        ("16 位字", "把数据每 16 位切成一段，不足的补 0。"),
        ("反码加法", "相加时最高位的进位要加回最低位，也叫进位回卷。"),
        ("取反", "把累加和按位取反（0 变 1、1 变 0），得到校验和。"),
        ("0xFFFF", "接收端把数据和校验和一起再加一遍，结果为全 1 说明没坏。"),
    ),
    "hamming": (
        ("组内位号", "每 7 位一组，组内从 1 数到 7。"),
        ("校验位", "组内第 1、2、4 位（都是 2 的幂），各负责一部分数据位的奇偶。"),
        ("数据位", "组内第 3、5、6、7 位。"),
        ("伴随式", "接收端重算三个校验方程得到的三位结果，它的十进制值就是出错位号。"),
        ("纠错", "把算出来的那一位取反，即可还原。"),
    ),
}


class ChecksumView(tk.Frame):
    """五种校验方案的发送、错误注入与接收判定可视化。"""

    SCHEMES = (
        "一维奇偶校验（偶）", "一维奇偶校验（奇）",
        "二维奇偶校验（偶）", "二维奇偶校验（奇）",
        "CRC-16/CCITT", "Internet 校验和", "汉明码（7,4）",
    )
    SCHEME_KEYS = {
        "一维奇偶校验（偶）": "parity",
        "一维奇偶校验（奇）": "parity",
        "二维奇偶校验（偶）": "matrix",
        "二维奇偶校验（奇）": "matrix",
        "CRC-16/CCITT": "crc",
        "Internet 校验和": "inet",
        "汉明码（7,4）": "hamming",
    }
    SCHEME_MODES = {
        "一维奇偶校验（偶）": "even",
        "一维奇偶校验（奇）": "odd",
        "二维奇偶校验（偶）": "even",
        "二维奇偶校验（奇）": "odd",
    }
    CRC_PRESET = "CRC-16/CCITT"

    def __init__(self, master, **kwargs):
        kwargs.setdefault("bg", COLOR_BACKGROUND)
        super().__init__(master, **kwargs)

        self.scheme_var = tk.StringVar(value="汉明码（7,4）")
        self.data_var = tk.StringVar(value="10110101")
        self.current = None
        self.received_bits = ""
        self.flipped_positions = set()
        self.receiver_data_bits = ""
        self.receiver_data_color = COLOR_PRIMARY
        self.step_title_labels = []
        self.step_value_labels = []
        self.step_description_labels = []

        self._build_hero()
        self._build_input_area()
        self._build_demo_player()
        self._build_frame_area()
        self._build_analysis_area()
        self.generate_frame()

    def _build_hero(self):
        self.hero = tk.Canvas(
            self, height=104, bg="#0891B2", highlightthickness=0, bd=0,
        )
        self.hero.pack(fill="x", padx=24, pady=(12, 10))
        self.hero.bind("<Configure>", self._draw_hero)

    def _build_input_area(self):
        card = tk.Frame(
            self, bg="#FFFFFF", highlightbackground="#D5DDE9", highlightthickness=1,
        )
        card.pack(fill="x", padx=24, pady=(0, 8))
        tk.Frame(card, bg="#0891B2", height=3).pack(fill="x")

        row = tk.Frame(card, bg="#FFFFFF")
        row.pack(fill="x", padx=18, pady=(9, 4))
        tk.Label(
            row, text="校验方案", bg="#FFFFFF", fg="#334155", font=FONT_BOLD,
        ).pack(side="left")

        ttk.Style(self).theme_use("clam")
        self.scheme_box = ttk.Combobox(
            row,
            textvariable=self.scheme_var,
            values=self.SCHEMES,
            state="readonly",
            width=19,
            font=FONT_NORMAL,
        )
        self.scheme_box.pack(side="left", padx=(10, 16), ipady=3)
        self.scheme_box.bind(
            "<<ComboboxSelected>>", lambda event: self.generate_frame(),
        )

        tk.Label(
            row, text="数据输入", bg="#FFFFFF", fg="#334155", font=FONT_BOLD,
        ).pack(side="left")
        self.data_entry = tk.Entry(
            row,
            textvariable=self.data_var,
            bg="#F5F7FB",
            fg="#1E293B",
            insertbackground=COLOR_PRIMARY,
            font=("Consolas", 12),
            relief="solid",
            bd=1,
        )
        self.data_entry.pack(
            side="left", fill="x", expand=True, padx=(10, 12), ipady=5,
        )
        self.data_entry.bind("<Return>", lambda event: self.generate_frame())

        self.generate_button = tk.Button(
            row,
            text="生成发送帧",
            command=self.generate_frame,
            bg=COLOR_PRIMARY,
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            font=FONT_BOLD,
            relief="flat",
            bd=0,
            padx=18,
            pady=7,
            cursor="hand2",
        )
        self.generate_button.pack(side="left")

        self.glossary_button = tk.Button(
            row,
            text="术语说明",
            command=self._open_glossary_dialog,
            bg="#EEF2F7",
            fg="#334155",
            activebackground="#E2E8F0",
            activeforeground="#1E293B",
            font=FONT_BOLD,
            relief="flat",
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
        )
        self.glossary_button.pack(side="left", padx=(8, 0))

        self.status_label = tk.Label(
            card,
            text="二进制位串；CRC 方案可输入 1～9 个 ASCII 字符（如 123456789）",
            bg="#FFFFFF",
            fg="#64748B",
            font=(FONT_FAMILY, 10),
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=18, pady=(0, 7))

    def _build_frame_area(self):
        card = tk.Frame(
            self, bg="#FFFFFF", highlightbackground="#D5DDE9", highlightthickness=1,
        )
        card.pack(fill="x", padx=24)

        header = tk.Frame(card, bg="#FFFFFF")
        header.pack(fill="x", padx=16, pady=(6, 2))
        tk.Label(
            header, text="帧传输可视化", bg="#FFFFFF", fg="#172033",
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        self.frame_hint = tk.Label(
            header,
            text="蓝框为校验位 · 点击接收帧反转 · 红框为错误位",
            bg="#FFFFFF",
            fg="#8491A5",
            font=(FONT_FAMILY, 9),
        )
        self.frame_hint.pack(side="right")

        self.sent_row = tk.Frame(card, bg="#FFFFFF")
        self.sent_row.pack(fill="x", padx=14)
        tk.Label(
            self.sent_row, text="发送帧", width=8, bg="#FFFFFF", fg="#475569",
            font=FONT_BOLD,
        ).pack(side="left")
        self.sent_canvas = tk.Canvas(
            self.sent_row, height=38, bg="#FFFFFF", highlightthickness=0, bd=0,
        )
        self.sent_canvas.pack(side="left", fill="x", expand=True)
        self.sent_canvas.bind("<Configure>", lambda event: self._draw_frames())

        self.received_row = tk.Frame(card, bg="#FFFFFF")
        self.received_row.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(
            self.received_row, text="接收帧", width=8, bg="#FFFFFF", fg="#475569",
            font=FONT_BOLD,
        ).pack(side="left")
        self.received_canvas = tk.Canvas(
            self.received_row, height=38, bg="#FFFFFF", highlightthickness=0, bd=0,
        )
        self.received_canvas.pack(side="left", fill="x", expand=True)
        self.received_canvas.bind("<Configure>", lambda event: self._draw_frames())

        # 纠错成功后才会显示的一行：与接收帧并排对照
        self.corrected_row = tk.Frame(card, bg="#FFFFFF")
        tk.Label(
            self.corrected_row, text="纠错后帧", width=8, bg="#FFFFFF",
            fg="#059669", font=FONT_BOLD,
        ).pack(side="left")
        self.corrected_canvas = tk.Canvas(
            self.corrected_row, height=38, bg="#FFFFFF",
            highlightthickness=0, bd=0,
        )
        self.corrected_canvas.pack(side="left", fill="x", expand=True)
        self.corrected_canvas.bind(
            "<Configure>", lambda event: self._draw_corrected_frame(),
        )
        self.correction_note = tk.Label(
            card, text="", bg="#FFFFFF", fg="#047857",
            font=(FONT_FAMILY, 9, "bold"), anchor="w",
        )

        # 二维校验专用：发送 / 接收 / 纠错 三个方阵并排显示
        self.matrix_row = tk.Frame(card, bg="#FFFFFF")
        self.matrix_columns = {}
        self.matrix_canvases = {}
        self.matrix_labels = {}
        for matrix_key, matrix_label, matrix_color in (
            ("sent", "发送矩阵", "#475569"),
            ("received", "接收矩阵", "#475569"),
            ("corrected", "纠错后", "#059669"),
        ):
            column = tk.Frame(self.matrix_row, bg="#FFFFFF")
            column.pack(side="left", fill="x", expand=True, padx=(4, 4))
            matrix_label_widget = tk.Label(
                column, text=matrix_label, width=8, bg="#FFFFFF",
                fg=matrix_color, font=FONT_BOLD,
            )
            matrix_label_widget.pack(side="left")
            self.matrix_labels[matrix_key] = matrix_label_widget
            matrix_canvas = tk.Canvas(
                column, width=160, height=102, bg="#FFFFFF",
                highlightthickness=0, bd=0,
            )
            matrix_canvas.pack(side="left", fill="x", expand=True)
            matrix_canvas.bind("<Configure>", lambda event: self._draw_frames())
            self.matrix_columns[matrix_key] = column
            self.matrix_canvases[matrix_key] = matrix_canvas

        # 汉明码专用：每一组 7 位单独一行，组内位号 1~7，校验位在第 1、2、4 位
        self.hamming_row = tk.Frame(card, bg="#FFFFFF")
        self.hamming_columns = {}
        self.hamming_canvases = {}
        self.hamming_labels = {}
        for hamming_key, hamming_label, hamming_color in (
            ("sent", "发送码字", "#475569"),
            ("received", "接收码字", "#475569"),
            ("corrected", "纠错后", "#059669"),
        ):
            hamming_column = tk.Frame(self.hamming_row, bg="#FFFFFF")
            hamming_column.pack(side="left", fill="x", expand=True, padx=(4, 4))
            hamming_label_widget = tk.Label(
                hamming_column, text=hamming_label, width=8, bg="#FFFFFF",
                fg=hamming_color, font=FONT_BOLD,
            )
            hamming_label_widget.pack(side="left")
            hamming_canvas = tk.Canvas(
                hamming_column, width=160, height=102, bg="#FFFFFF",
                highlightthickness=0, bd=0,
            )
            hamming_canvas.pack(side="left", fill="x", expand=True)
            hamming_canvas.bind("<Configure>", lambda event: self._draw_frames())
            self.hamming_columns[hamming_key] = hamming_column
            self.hamming_canvases[hamming_key] = hamming_canvas
            self.hamming_labels[hamming_key] = hamming_label_widget

    def _matrix_view(self):
        """当前是否为二维奇偶校验（方阵显示）。"""
        return bool(self.current and self.current.get("key") == "matrix")

    def _hamming_view(self):
        """当前是否为汉明码（按 7 位一组分行显示）。"""
        return bool(self.current and self.current.get("key") == "hamming")

    def _draw_corrected_frame(self):
        if self._matrix_view() or self._hamming_view():
            self._draw_frames()
            return
        bits = getattr(self, "_corrected_bits", "")
        fixed = getattr(self, "_corrected_fixed", set())
        check = set(self.current.get("check_indices") or ()) if self.current else set()
        self._draw_bits(
            self.corrected_canvas, bits or "",
            check_indices=check, fixed=fixed, accent="#059669",
        )

    def _correction_note_text(self):
        bits = getattr(self, "_demo_corrected_frame", None)
        if not bits:
            return ""
        error_index = getattr(self, "_demo_error_index", None)
        if error_index is None:
            return "候选位不唯一，已请求重传，重传帧与原发送帧一致"
        before = self.received_bits[error_index]
        after = bits[error_index]
        tail = "，已纠正" if getattr(self, "_reveal_corrected", False) else "，等待纠错"
        if self._hamming_view():
            group = error_index // 7 + 1
            position = error_index % 7 + 1
            return (
                f"错误定位：第 {group} 组第 {position} 位"
                f"（{before} → {after}）{tail}"
            )
        return f"错误定位：第 {error_index + 1} 位（{before} → {after}）{tail}"

    def _show_corrected_frame(self, reveal=False):
        bits = getattr(self, "_demo_corrected_frame", None)
        if not bits:
            self._hide_corrected_frame()
            return
        self._corrected_bits = bits
        error_index = getattr(self, "_demo_error_index", None)
        self._corrected_fixed = (
            {error_index} if reveal and error_index is not None else set()
        )
        self._reveal_corrected = reveal
        if self._matrix_view() or self._hamming_view():
            self._draw_frames()
            text = self._correction_note_text()
            self.correction_note.configure(text=text)
            if text and not self.correction_note.winfo_ismapped():
                self.correction_note.pack(fill="x", padx=16, pady=(0, 6))
            return
        if not self.corrected_row.winfo_ismapped():
            self.corrected_row.pack(fill="x", padx=14, pady=(0, 3))
        self._draw_corrected_frame()
        note = getattr(self, "correction_note", None)
        if note is not None:
            note.configure(text=self._correction_note_text())
            if not note.winfo_ismapped():
                note.pack(fill="x", padx=14, pady=(0, 6))

    def _hide_corrected_frame(self):
        self._corrected_bits = ""
        self._corrected_fixed = set()
        row = getattr(self, "corrected_row", None)
        if row is not None:
            row.pack_forget()
        note = getattr(self, "correction_note", None)
        if note is not None:
            note.pack_forget()
        if getattr(self, "matrix_row", None) is not None and (
            self._matrix_view() or self._hamming_view()
        ):
            self._draw_frames()

    def _build_analysis_area(self):
        section = tk.Frame(self, bg=COLOR_BACKGROUND)
        section.pack(fill="both", expand=True, padx=24, pady=(6, 6))
        section.rowconfigure(0, weight=1)
        section.columnconfigure(0, weight=7, uniform="checksum_main")
        section.columnconfigure(1, weight=3, uniform="checksum_main")

        process = tk.Frame(section, bg=COLOR_BACKGROUND)
        process.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        header = tk.Frame(process, bg=COLOR_BACKGROUND)
        header.pack(fill="x", pady=(0, 4))
        tk.Label(
            header, text="计算步骤", bg=COLOR_BACKGROUND, fg="#172033",
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        tk.Label(
            header, text="CALCULATION STEPS", bg=COLOR_BACKGROUND, fg="#94A3B8",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right")

        list_wrap = tk.Frame(process, bg=COLOR_BACKGROUND)
        list_wrap.pack(fill="both", expand=True)
        self.step_canvas = tk.Canvas(
            list_wrap, bg=COLOR_BACKGROUND, highlightthickness=0, bd=0,
        )
        step_scroll = ttk.Scrollbar(
            list_wrap, orient="vertical", command=self.step_canvas.yview,
        )
        self.step_inner = tk.Frame(self.step_canvas, bg=COLOR_BACKGROUND)
        self._step_window = self.step_canvas.create_window(
            (0, 0), window=self.step_inner, anchor="nw",
        )
        self.step_canvas.configure(yscrollcommand=step_scroll.set)
        step_scroll.pack(side="right", fill="y")
        self.step_canvas.pack(side="left", fill="both", expand=True)
        self.step_inner.bind("<Configure>", self._on_step_inner_configure)
        self.step_canvas.bind("<Configure>", self._on_step_canvas_configure)
        self.step_canvas.bind("<MouseWheel>", self._on_step_wheel)
        self.step_cards = []
        self.step_title_labels = []
        self.step_value_labels = []
        self.step_description_labels = []

        receiver = tk.Frame(
            section, bg="#FFFFFF", highlightbackground="#D5DDE9",
            highlightthickness=1,
        )
        receiver.grid(row=0, column=1, sticky="nsew")
        self.receiver_strip = tk.Frame(receiver, bg=COLOR_PASS, height=4)
        self.receiver_strip.pack(fill="x")
        receiver_header = tk.Frame(receiver, bg="#FFFFFF")
        receiver_header.pack(fill="x", padx=16, pady=(10, 4))
        tk.Label(
            receiver_header, text="接收端判定", bg="#FFFFFF", fg="#64748B",
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side="left")
        tk.Label(
            receiver_header, text="RECEIVER", bg="#FFFFFF", fg="#A0AEC0",
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right")

        status_row = tk.Frame(receiver, bg="#FFFFFF")
        status_row.pack(fill="x", padx=16)
        self.receiver_icon = tk.Canvas(
            status_row, width=40, height=38, bg="#FFFFFF",
            highlightthickness=0, bd=0,
        )
        self.receiver_icon.pack(side="left")
        status_text = tk.Frame(status_row, bg="#FFFFFF")
        status_text.pack(side="left", padx=(10, 0))
        self.receiver_status = tk.Label(
            status_text, text="等待发送帧", bg="#FFFFFF", fg="#64748B",
            font=(FONT_FAMILY, 14, "bold"),
        )
        self.receiver_status.pack(anchor="w")
        self.receiver_state = tk.Label(
            status_text, text="WAITING FOR FRAME", bg="#FFFFFF", fg="#94A3B8",
            font=("Segoe UI", 8, "bold"),
        )
        self.receiver_state.pack(anchor="w", pady=(2, 0))
        self._draw_receiver_icon("#94A3B8", "…")

        self.receiver_detail = tk.Label(
            receiver,
            text="选择校验方案并生成发送帧。",
            bg="#FFFFFF",
            fg="#64748B",
            font=(FONT_FAMILY, 9),
            justify="left",
            anchor="nw",
            wraplength=260,
        )
        self.receiver_detail.pack(fill="x", padx=16, pady=(4, 3))

        metrics = tk.Frame(receiver, bg="#FFFFFF")
        metrics.pack(fill="x", padx=16, pady=(0, 4))
        self.receiver_metric_values = []
        for column, title_text in enumerate(("接收帧长", "反转位数")):
            metric = tk.Frame(
                metrics, bg="#F8FAFC", highlightbackground="#E2E8F0",
                highlightthickness=1,
            )
            metric.pack(
                side="left", fill="x", expand=True,
                padx=(0, 8) if column == 0 else (0, 0),
            )
            tk.Label(
                metric, text=title_text, bg="#F8FAFC", fg="#8491A5",
                font=(FONT_FAMILY, 8, "bold"),
            ).pack(pady=(4, 0))
            metric_value = tk.Label(
                metric, text="—", bg="#F8FAFC", fg="#334155",
                font=("Consolas", 12, "bold"),
            )
            metric_value.pack(pady=(0, 4))
            self.receiver_metric_values.append(metric_value)

        self.receiver_extra = tk.Label(
            receiver,
            text="",
            bg="#FFFFFF",
            fg="#334155",
            font=(FONT_FAMILY, 9, "bold"),
            justify="left",
            anchor="nw",
            wraplength=260,
        )
        self.receiver_extra.pack(fill="x", padx=16, pady=(1, 4))
        self.receiver_data_title = tk.Label(
            receiver, text="接收数据", bg="#FFFFFF", fg="#8491A5",
            font=(FONT_FAMILY, 9, "bold"),
        )
        self.receiver_data_title.pack(anchor="w", padx=16)
        self.receiver_data_canvas = tk.Canvas(
            receiver, height=34, bg="#FFFFFF", highlightthickness=0, bd=0,
        )
        self.receiver_data_canvas.pack(fill="x", padx=14, pady=(3, 5))
        self.receiver_data_canvas.bind(
            "<Configure>", lambda event: self._draw_receiver_data(),
        )
        self.receiver_hint = tk.Label(
            receiver,
            text="汉明码演示每次反转 1 位",
            bg="#FFFFFF",
            fg="#94A3B8",
            font=(FONT_FAMILY, 9),
        )
        self.receiver_hint.pack(anchor="w", padx=16, pady=(0, 9))

    def _draw_receiver_icon(self, color, symbol):
        self.receiver_icon.delete("all")
        self.receiver_icon.create_oval(2, 2, 46, 46, fill=color, outline="")
        self.receiver_icon.create_text(
            24, 23, text=symbol, fill="#FFFFFF",
            font=("Segoe UI Symbol", 20, "bold"),
        )

    def _draw_hero(self, event=None):
        canvas = self.hero
        canvas.delete("all")
        width = max(canvas.winfo_width(), 640)
        height = max(canvas.winfo_height(), 104)
        for y in range(height):
            color = _mix_colors("#164E63", "#0891B2", y / height)
            canvas.create_line(0, y, width, y, fill=color)

        line_color = "#67E8F9"
        canvas.create_oval(width - 260, -80, width + 50, 230, outline=line_color)
        canvas.create_oval(width - 205, 5, width - 45, 165, outline=line_color, width=2)
        points = [
            (width - 205, 45), (width - 125, 30), (width - 70, 82),
            (width - 170, 105), (width - 105, 118),
        ]
        for start, end in ((0, 1), (1, 2), (0, 3), (3, 4), (4, 2), (1, 4)):
            canvas.create_line(*points[start], *points[end], fill=line_color, width=2)
        for x, y in points:
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill="#FFFFFF", outline="")

        canvas.create_text(
            28, 18, anchor="w", text="02  /  CHECKSUM LABORATORY",
            fill="#A5F3FC", font=("Segoe UI", 10, "bold"),
        )
        canvas.create_line(28, 34, 66, 34, fill="#FFFFFF", width=3)
        canvas.create_text(
            27, 56, anchor="w", text="校验实验室", fill="#FFFFFF",
            font=(FONT_FAMILY, 22, "bold"),
        )
        canvas.create_text(
            29, 88, anchor="w", text="从发送帧到接收判定，观察校验与纠错的完整过程。",
            fill="#CFFAFE", font=(FONT_FAMILY, 11),
        )

    def generate_frame(self):
        """根据当前方案生成发送帧；CRC 额外支持 ASCII 标准测试文本。"""
        scheme = self.SCHEME_KEYS[self.scheme_var.get()]
        raw_text = self.data_var.get()
        stripped = raw_text.strip()
        compact = "".join(stripped.split())
        text = None

        if scheme == "crc" and compact and any(char not in "01" for char in compact):
            text = stripped
            if len(text) > 9:
                self.status_label.configure(
                    text="CRC 文本模式请输入 1～9 个 ASCII 字符。", fg=COLOR_ERROR,
                )
                self._clear_results()
                return
            try:
                raw = text.encode("ascii")
            except UnicodeEncodeError:
                self.status_label.configure(
                    text="CRC 文本模式仅支持 ASCII 字符。", fg=COLOR_ERROR,
                )
                self._clear_results()
                return
            data = "".join(f"{byte:08b}" for byte in raw)
        else:
            data = compact

        if not data or any(bit not in "01" for bit in data) or (text is None and len(data) > 16):
            self.status_label.configure(
                text="请输入 1～16 位二进制数据；CRC 也可输入 ASCII 文本。", fg=COLOR_ERROR,
            )
            self._clear_results()
            return

        try:
            if scheme == "parity":
                self.current = self._parity_result(data)
            elif scheme == "matrix":
                self.current = self._matrix_result(data)
            elif scheme == "inet":
                self.current = self._internet_checksum_result(data)
            elif scheme == "crc":
                self.current = self._crc_result(data, text=text)
            else:
                self.current = self._hamming_result(data)
        except (ValueError, IndexError) as error:
            self.status_label.configure(text=str(error), fg=COLOR_ERROR)
            self._clear_results()
            return

        self.received_bits = self.current["frame"]
        self.flipped_positions.clear()
        if text is not None:
            status = (
                f"ASCII {len(text)} 字符 · 数据 {len(data)} 位 · "
                f"CRC-16 = {self.current['steps'][-1][1]} · 点击接收帧注入错误"
            )
        else:
            status = (
                f"发送帧已生成 · 数据 {len(data)} 位 · 帧长 "
                f"{len(self.current['frame'])} 位 · 点击接收帧注入错误"
            )
        self.status_label.configure(text=status, fg=COLOR_PASS)
        self._draw_frames()
        self._evaluate_receiver()

    def _open_glossary_dialog(self):
        """按当前方案弹出术语说明，方便课堂上展示。"""
        key = self.SCHEME_KEYS[self.scheme_var.get()]
        terms = GLOSSARY[key]

        existing = getattr(self, "_glossary_dialog", None)
        if existing is not None and existing.winfo_exists():
            existing.destroy()

        dialog = tk.Toplevel(self)
        self._glossary_dialog = dialog
        dialog.title("术语说明 · " + self.scheme_var.get())
        dialog.configure(bg=COLOR_BACKGROUND)
        dialog.geometry("620x430")
        dialog.transient(self.winfo_toplevel())

        card = tk.Frame(
            dialog, bg="#FFFFFF", highlightbackground="#D5DDE9",
            highlightthickness=1,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)
        tk.Frame(card, bg=COLOR_PRIMARY, height=3).pack(fill="x")
        tk.Label(
            card, text="术语说明 · " + self.scheme_var.get(), bg="#FFFFFF",
            fg="#172033", font=(FONT_FAMILY, 13, "bold"),
        ).pack(anchor="w", padx=16, pady=(12, 6))

        text = tk.Text(
            card, bg="#FFFFFF", fg="#334155", relief="flat", bd=0,
            wrap="word", padx=16, pady=6, font=(FONT_FAMILY, 11),
            spacing3=4, cursor="arrow",
        )
        text.pack(fill="both", expand=True, pady=(0, 12))
        text.tag_configure(
            "term", font=(FONT_FAMILY, 11, "bold"), foreground=COLOR_PRIMARY,
            spacing1=6,
        )
        text.tag_configure("desc", foreground="#475569", lmargin2=0)
        for term, desc in terms:
            text.insert("end", term + "\n", "term")
            text.insert("end", desc + "\n\n", "desc")
        text.configure(state="disabled")

        tk.Label(
            card, text="点击右上角关闭，可保留窗口对照演示", bg="#FFFFFF",
            fg="#8491A5", font=(FONT_FAMILY, 9),
        ).pack(anchor="w", padx=16, pady=(0, 10))

    def _parity_result(self, data):
        mode = self.SCHEME_MODES[self.scheme_var.get()]
        encoded = parity.parity_encode(data, mode)
        frame = encoded["result"]["frame"]
        return {
            "key": "parity",
            "mode": mode,
            "data": data,
            "frame": frame,
            "check_indices": {len(data)},
            "steps": self._algorithm_steps(
                encoded, f"{len(data)} BIT",
                f"P = {encoded['result']['parity']}", frame,
            ),
        }

    def _matrix_result(self, data):
        rows = 2
        cols = max(1, math.ceil(len(data) / rows))
        padding = rows * cols - len(data)
        padded = data + "0" * padding
        mode = self.SCHEME_MODES[self.scheme_var.get()]
        encoded = matrix.matrix_encode(padded, rows, cols, mode)
        frame = encoded["result"]["frame"]
        width = cols + 1
        check_indices = {
            row * width + cols for row in range(rows)
        } | set(range(rows * width, len(frame)))
        steps = self._algorithm_steps(
            encoded, f"{rows} × {cols}",
            "ROW " + "".join(encoded["result"]["row_parity"]), frame,
        )
        row_parity = "".join(encoded["result"]["row_parity"])
        col_parity = "".join(encoded["result"]["col_parity"])
        corner = encoded["result"]["matrix"][rows][cols]
        row_lines = []
        for r in range(rows):
            line = padded[r * cols:(r + 1) * cols]
            row_lines.append(
                f"第 {r + 1} 行 {line}：1 的个数 {line.count('1')} → 校验位 {row_parity[r]}"
            )
        col_lines = []
        for c in range(cols):
            column = "".join(padded[r * cols + c] for r in range(rows))
            col_lines.append(
                f"第 {c + 1} 列 {column}：1 的个数 {column.count('1')} → 校验位 {col_parity[c]}"
            )
        if len(steps) >= 4:
            steps[0] = (
                steps[0][0], steps[0][1],
                f"{padded} 按行优先填入 {rows} 行 × {cols} 列的方阵。",
            )
            steps[1] = (steps[1][0], steps[1][1], "；".join(row_lines))
            steps[2] = (steps[2][0], steps[2][1], "；".join(col_lines))
            steps[3] = (
                steps[3][0], steps[3][1],
                f"对行校验位 {row_parity} 再算一次：1 的个数 "
                f"{row_parity.count('1')} → 总校验位 {corner}",
            )
        return {
            "key": "matrix",
            "mode": mode,
            "data": data,
            "frame": frame,
            "rows": rows,
            "cols": cols,
            "padding": padding,
            "check_indices": check_indices,
            "steps": steps,
        }

    def _internet_checksum_result(self, data):
        # 与算法调度层一致：不足 16 位时先在尾部补 0。
        padded = data.ljust(max(len(data), 16), "0")
        data_bytes = checksum.frame_bits_to_bytes(padded)
        encoded = checksum.checksum_frame(data_bytes)
        frame = encoded["result"]["frame_bits"]
        words = [
            (data_bytes[index] << 8) | data_bytes[index + 1]
            for index in range(0, len(data_bytes) - 1, 2)
        ]
        steps = [(
            "【发送端】按 16 位分段",
            f"{len(words)} 段",
            f"数据 {len(data_bytes)} 字节，每 2 字节一段\n" + "\n".join(
                f"第 {index + 1} 段 0x{word:04X} = {word:016b}"
                for index, word in enumerate(words)
            ),
        )]
        total = 0
        for index, word in enumerate(words):
            raw = total + word
            carry = raw >> 16
            folded = (raw & 0xFFFF) + carry
            steps.append((
                f"【发送端】累加第 {index + 1} 段 0x{word:04X}",
                f"0x{folded:04X}",
                f"当前和 {total:016b} (0x{total:04X})\n"
                f"+ 本段 {word:016b} (0x{word:04X})\n"
                f"= {raw:017b} (0x{raw:05X})\n"
                + (
                    f"进位回卷 {raw & 0xFFFF:016b} + 1 = {folded:016b}"
                    if carry else "无进位，保留低 16 位"
                )
                + f"\n当前和 0x{folded:04X}",
            ))
            total = folded
        inverse = (~total) & 0xFFFF
        steps.append((
            "【发送端】取反得校验和",
            f"0x{inverse:04X}",
            f"反码和 {total:016b} (0x{total:04X})\n"
            f"按位取反 {inverse:016b} (0x{inverse:04X})\n"
            f"验算 {total:016b} + {inverse:016b} = 1111111111111111",
        ))
        steps.append((
            "【发送端】组帧发送",
            f"{len(frame)} 位",
            f"帧 = 数据 {len(frame) - 16} 位 + 校验和 16 位\n"
            f"校验和 {inverse:016b}",
        ))
        return {
            "key": "inet",
            "data": data,
            "frame": frame,
            "check_indices": set(range(max(len(frame) - 16, 0), len(frame))),
            "steps": steps,
        }

    def _crc_result(self, data, text=None):
        encoded = crc.crc_encode(data, preset=self.CRC_PRESET)
        frame = encoded["result"]["frame"]
        steps = self._algorithm_steps(
            encoded, "16 BIT · 0x1021",
            f"INIT 0x{encoded['result']['init']:04X}",
            encoded["result"]["crc_hex"],
        )
        if len(steps) > 1:
            title, value, _ = steps[1]
            source = (
                f"ASCII 文本 {text} 转换为 {len(data)} 位数据"
                if text is not None else f"输入 {len(data)} 位二进制数据"
            )
            steps[1] = (
                title, value,
                f"【发送端】{source}\n"
                f"末尾补 16 个 0 腾出余数位置\n"
                f"寄存器初值 0x{encoded['result']['init']:04X} = "
                f"{encoded['result']['init']:016b}\n"
                f"逐字节模 2 除（异或），共 {len(data) // 8} 个字节",
            )
        pattern = re.compile(
            r"移入前 0x([0-9A-Fa-f]{4})，逐位模 2 除完后余数 = 0x([0-9A-Fa-f]{4})"
        )
        byte_bits = [data[index:index + 8] for index in range(0, len(data), 8)]
        for index, bits in enumerate(byte_bits):
            position = 2 + index
            if position >= len(steps):
                break
            matched = pattern.search(steps[position][2])
            if not matched:
                continue
            before = int(matched.group(1), 16)
            after = int(matched.group(2), 16)
            byte_value = int(bits, 2)
            xored = before ^ (byte_value << 8)
            steps[position] = (
                steps[position][0],
                f"0x{after:04X}",
                f"寄存器 {before:016b} (0x{before:04X})\n"
                f"字节 {bits} 左移 8 位后异或：\n"
                f"{before:016b} ⊕ {byte_value:08b}00000000\n"
                f"= {xored:016b} (0x{xored:04X})\n"
                f"左移 8 次，最高位为 1 时异或 0x1021\n"
                f"→ {after:016b} (0x{after:04X})",
            )
        return {
            "key": "crc",
            "data": data,
            "text": text,
            "frame": frame,
            "check_indices": set(range(len(data), len(frame))),
            "steps": steps,
        }

    def _hamming_result(self, data):
        encoded = hamming.hamming_encode(data)
        frame = encoded["result"]["frame"]
        mode = encoded["result"].get("mode", "even")
        mode_name = "偶校验" if mode == "even" else "奇校验"
        blocks = [frame[index:index + 7] for index in range(0, len(frame), 7)]
        steps = [(
            "【发送端】分组与位号",
            f"{len(blocks)} 组",
            "每 4 位数据分一组，编码成 7 位码字\n"
            "位号 1 2 3 4 5 6 7\n"
            "名称 p1 p2 d1 p4 d2 d3 d4\n"
            "校验位在 1、2、4 位，数据位在 3、5、6、7 位",
        )]
        for index, code in enumerate(blocks):
            p1, p2, d1, p4, d2, d3, d4 = code
            count_p1 = int(d1) + int(d2) + int(d4)
            count_p2 = int(d1) + int(d3) + int(d4)
            count_p4 = int(d2) + int(d3) + int(d4)
            steps.append((
                f"【发送端】第 {index + 1} 组数据 {d1}{d2}{d3}{d4}",
                f"码字 {code}",
                f"位号 1 2 3 4 5 6 7\n"
                f"名称 p1 p2 d1 p4 d2 d3 d4\n"
                f"取值 ? ? {d1} ? {d2} {d3} {d4}\n"
                f"p1 = {d1}⊕{d2}⊕{d4} = {p1}（{count_p1} 个 1，{mode_name}）\n"
                f"p2 = {d1}⊕{d3}⊕{d4} = {p2}（{count_p2} 个 1，{mode_name}）\n"
                f"p4 = {d2}⊕{d3}⊕{d4} = {p4}（{count_p4} 个 1，{mode_name}）\n"
                f"码字 {code}",
            ))
        steps.append((
            "【发送端】组帧",
            f"{len(frame)} 位",
            "各组码字依次拼接：\n"
            + " ".join(blocks)
            + f"\n整帧 {frame}",
        ))
        check_indices = {
            block_start + parity_index
            for block_start in range(0, len(frame), 7)
            for parity_index in (0, 1, 3)
        }
        return {
            "key": "hamming",
            "mode": mode,
            "data": data,
            "frame": frame,
            "check_indices": check_indices,
            "steps": steps,
        }

    @staticmethod
    def _algorithm_steps(response, first, second, final):
        """直接展示算法层步骤，并提取关键结果作为卡片视觉焦点。"""
        source = response.get("steps", [])
        steps = []
        for index, step in enumerate(source):
            value = first if index == 0 else second if index == 1 else "···"
            if index == len(source) - 1:
                value = final
            steps.append((step["title"], value, step["detail"]))
        return steps

    def _flip_bit(self, index):
        if not self.received_bits:
            return

        # 汉明码演示限制为单个错误，避免超出其纠错能力。
        if self.current["key"] == "hamming" and index not in self.flipped_positions:
            for old_index in list(self.flipped_positions):
                self.received_bits = self._toggle_bit(self.received_bits, old_index)
            self.flipped_positions.clear()

        self.received_bits = self._toggle_bit(self.received_bits, index)
        if index in self.flipped_positions:
            self.flipped_positions.remove(index)
        else:
            self.flipped_positions.add(index)
        self._draw_frames()
        self._evaluate_receiver()

    def _evaluate_receiver(self):
        if self.current is None:
            return

        scheme = self.current["key"]
        if scheme == "parity":
            outcome = self._check_parity()
        elif scheme == "matrix":
            outcome = self._check_matrix()
        elif scheme == "inet":
            outcome = self._check_internet_checksum()
        elif scheme == "crc":
            outcome = self._check_crc()
        else:
            outcome = self._check_hamming()

        color = outcome["color"]
        self.receiver_strip.configure(bg=color)
        self.receiver_status.configure(text=outcome["title"], fg=color)
        passed = color == COLOR_PASS
        self._draw_receiver_icon(color, "✓" if passed else "!")
        self.receiver_state.configure(
            text="FRAME ACCEPTED" if passed else "ERROR DETECTED", fg=color,
        )
        for metric, value in zip(
            self.receiver_metric_values,
            (f"{len(self.received_bits)} bit", f"{len(self.flipped_positions)} bit"),
        ):
            metric.configure(text=value, fg=color)
        self.receiver_detail.configure(text=outcome["detail"])
        self.receiver_extra.configure(text=outcome["extra"])
        if scheme == "hamming" or outcome.get("corrected", False):
            data_title = "纠错后恢复的数据"
        elif outcome.get("retransmitted", False):
            data_title = "重传后恢复的数据"
        else:
            data_title = "接收端提取的数据"
        self.receiver_data_title.configure(text=data_title)
        hints = {
            "parity": "校验位：让整帧 1 的个数保持奇/偶；只能检错，候选不唯一时重传",
            "matrix": "行、列各补一位校验位；行列同时出错 → 交点即错误位，可纠 1 位",
            "inet": "16 位分段 → 反码求和（进位回卷）→ 取反得校验和；收端相加为 0xFFFF 即通过",
            "crc": "数据末尾补 16 个 0 → 模 2 除法（异或）→ 余数即 CRC；整帧再除余数 0 即通过",
            "hamming": "每 7 位一组，组内第 1、2、4 位是校验位；伴随式的十进制值就是出错位号",
        }
        self.receiver_hint.configure(text=hints[scheme])
        self.receiver_data_bits = outcome["data"]
        self.receiver_data_color = color
        self._draw_receiver_data()

        # 全部步骤完整保留，交给可滚动的步骤面板显示详细算式。
        encode_steps = self.current["steps"]
        receiver_steps = list(outcome.get("steps") or [outcome["step"]])
        all_steps = encode_steps + receiver_steps
        self._render_steps(all_steps)
        if self.step_value_labels:
            self.step_value_labels[-1].configure(fg=color)

        # 记录纠错/重传信息，供逐步演示使用
        self._demo_corrected_frame = None
        self._demo_error_index = None
        self._demo_retransmitted = False
        corrected_frame = outcome.get("corrected_frame")
        if corrected_frame and len(corrected_frame) == len(self.received_bits):
            self._demo_corrected_frame = corrected_frame
            for position, (before, after) in enumerate(
                zip(self.received_bits, corrected_frame)
            ):
                if before != after:
                    self._demo_error_index = position
                    break
            self._demo_retransmitted = self._demo_error_index is None
        elif outcome.get("retransmitted"):
            self._demo_retransmitted = True
            self._demo_corrected_frame = self.current["frame"]

        self._setup_demo(all_steps)
        if self._demo_corrected_frame:
            self._show_corrected_frame()

    def _check_parity(self):
        mode = self.current["mode"]
        mode_name = parity.MODE_NAMES[mode]
        want = "偶数" if mode == "even" else "奇数"
        verdict = parity.parity_check(self.received_bits, mode)
        valid = verdict.get("ok", True) and not verdict.get("detected", False)
        message = verdict.get("message", "")
        bits = self.received_bits
        data_bits, parity_bit = bits[:-1], bits[-1:]
        ones_all = bits.count("1")
        ones_data = data_bits.count("1")
        count_step = (
            "【接收端】1. 数一数 1 的个数",
            f"{ones_all} 个",
            f"收到 {bits}\n"
            f"前 {len(data_bits)} 位是数据 {data_bits}（{ones_data} 个 1）\n"
            f"最后 1 位是校验位 {parity_bit}\n"
            f"合计 {ones_data} + {parity_bit} = {ones_all} 个 1\n"
            f"{mode_name}要求总数是{want}：{ones_all} 是"
            f"{'偶' if ones_all % 2 == 0 else '奇'}数 → "
            + ("满足，判为正确" if valid else "不满足，判为出错"),
        )
        if valid:
            steps = [
                count_step,
                (
                    "【接收端】2. 取出数据",
                    self.current["data"],
                    f"校验通过后，去掉最后 1 位校验位\n"
                    f"只保留前 {len(data_bits)} 位数据 → {self.current['data']}",
                ),
            ]
            return {
                "title": "校验通过",
                "color": COLOR_PASS,
                "detail": message,
                "extra": f"{mode_name}只能检错，无法定位或纠正错误位。",
                "data": self.received_bits[:-1],
                "step": steps[-1],
                "steps": steps,
            }

        # 一维校验只有 1 位校验信息：先枚举候选错误位，说明定位是否唯一；
        # 无法唯一时按真实协议的做法请求重传，用重传帧恢复数据。
        located = parity.parity_locate(self.received_bits, mode)
        candidates = located.get("candidates", [])
        total = len(self.received_bits)
        if candidates:
            shown = "、".join(str(index + 1) for index in candidates[:8])
            if len(candidates) > 8:
                shown += " …"
            locate_text = f"候选错误位：第 {shown} 位，共 {len(candidates)} 个"
            step_value = f"{len(candidates)} 候选"
        else:
            locate_text = "候选错误位：无（疑似多位错误，单比特翻转均无法通过校验）"
            step_value = "无法定位"
        extra = (
            f"{locate_text}\n"
            f"候选不唯一 → 请求重传，恢复数据：{self.current['data']}"
        )
        steps = [
            count_step,
            (
                "【接收端】2. 尝试定位是哪一位错了",
                step_value,
                "办法：把每一位依次取反，看能不能让 1 的个数重新符合要求\n"
                f"{locate_text}\n"
                "一维奇偶校验只有 1 位校验信息，任何一位翻转都能凑成合法帧\n"
                "所以只能知道“坏了”，说不出“坏在哪”",
            ),
            (
                "【接收端】3. 请求重传并恢复",
                self.current["data"],
                f"检出错就丢弃这一帧，请发送端重发\n"
                f"重传帧与原发送帧一致 → 取出前 {len(data_bits)} 位 → "
                f"{self.current['data']}",
            ),
        ]
        return {
            "title": "检出错误，已请求重传",
            "color": COLOR_ERROR,
            "detail": f"{message}；{total} 个位置都可能出错，无法唯一定位。",
            "extra": extra,
            "data": self.current["data"],
            "retransmitted": True,
            "step": steps[-1],
            "steps": steps,
        }

    def _check_matrix(self):
        rows_count = self.current["rows"]
        cols_count = self.current["cols"]
        width = cols_count + 1
        grid = [
            list(self.received_bits[index:index + width])
            for index in range(0, len(self.received_bits), width)
        ]
        verdict = matrix.matrix_check(grid, self.current["mode"])
        detected = verdict.get("detected", False)
        corrected_matrix = verdict.get("corrected")
        corrected = detected and corrected_matrix is not None
        output_grid = corrected_matrix if corrected else grid
        message = verdict.get("message", "")
        data = "".join(
            output_grid[row][column]
            for row in range(rows_count)
            for column in range(cols_count)
        )[:len(self.current["data"])]
        corrected_frame = "".join("".join(row) for row in output_grid)

        mode = self.current["mode"]
        want = "偶数" if mode == "even" else "奇数"
        row_lines = []
        bad_rows = []
        for row in range(rows_count):
            line = "".join(grid[row])
            ones = line.count("1")
            ok = (ones % 2 == 0) if mode == "even" else (ones % 2 == 1)
            row_lines.append(
                f"第 {row + 1} 行 {line}：{ones} 个 1 → {'正常' if ok else '异常'}"
            )
            if not ok:
                bad_rows.append(row + 1)
        col_lines = []
        bad_cols = []
        for column in range(cols_count + 1):
            line = "".join(grid[row][column] for row in range(rows_count + 1))
            ones = line.count("1")
            ok = (ones % 2 == 0) if mode == "even" else (ones % 2 == 1)
            col_lines.append(
                f"第 {column + 1} 列 {line}：{ones} 个 1 → {'正常' if ok else '异常'}"
            )
            if not ok:
                bad_cols.append(column + 1)

        if not detected:
            title = "校验通过"
            color = COLOR_PASS
            extra = "行、列校验全部通过，无需纠错。"
            step_value = "PASS"
            judge = "所有行、所有列的 1 的个数都符合要求\n→ 判定没有出错"
        elif corrected:
            title = "错误已定位并纠正"
            color = COLOR_PASS
            row, column = verdict["error_pos"]
            before = grid[row][column]
            after = output_grid[row][column]
            extra = (
                f"纠错位置：第 {row + 1} 行第 {column + 1} 列"
                f"（{before} → {after}）\n纠错后帧：{corrected_frame}"
            )
            step_value = f"R{row + 1} · C{column + 1}"
            judge = (
                f"只有第 {row + 1} 行、第 {column + 1} 列同时异常\n"
                f"行列交叉点 = 第 {row + 1} 行第 {column + 1} 列\n"
                f"该位是 {before}，取反得 {after}\n"
                f"翻转后行、列重新满足{want}要求，纠错完成"
            )
        else:
            title = "检测到无法纠正的错误"
            color = COLOR_ERROR
            extra = "多位错误导致交叉点不唯一，只能检错，不能擅自纠正。"
            step_value = "UNCERTAIN"
            judge = (
                f"异常行 {len(bad_rows)} 个、异常列 {len(bad_cols)} 个\n"
                "多位出错时交叉点不止一个，无法确定该改哪一位\n"
                "只能检出错误并请求重传"
            )

        steps = [
            (
                "【接收端】1. 逐行数 1 的个数",
                f"{len(bad_rows)} 行异常",
                f"{'偶' if mode == 'even' else '奇'}校验：每行（含行校验位）的 1 的个数应为{want}\n"
                + "\n".join(row_lines),
            ),
            (
                "【接收端】2. 逐列数 1 的个数",
                f"{len(bad_cols)} 列异常",
                "每列（含列校验位）同样统计 1 的个数\n"
                + "\n".join(col_lines),
            ),
            (
                "【接收端】3. 行列交叉定位并纠错",
                step_value,
                judge,
            ),
        ]
        return {
            "title": title,
            "color": color,
            "detail": message,
            "extra": extra,
            "data": data,
            "corrected": corrected,
            "corrected_frame": corrected_frame if corrected else None,
            "step": steps[-1],
            "steps": steps,
        }

    def _check_internet_checksum(self):
        received = checksum.frame_bits_to_bytes(self.received_bits)
        verdict = checksum.inet_verify(received)
        valid = verdict.get("ok", True) and not verdict.get("detected", False)
        message = verdict.get("message", "")
        sum_hex = verdict.get("result", {}).get("sum_hex")
        detail = message
        if sum_hex is not None:
            value = int(sum_hex, 16)
            detail += (
                f"\n【接收端】数据各段 + 校验和 反码相加\n"
                f"和 {value:016b} ({sum_hex})"
                + (" → 全 1，通过" if valid else " → 非全 1，帧出错")
            )
        # 接收端拆成三步讲给初学者：分段 → 逐段相加 → 看结果。
        received_bytes = checksum.frame_bits_to_bytes(self.received_bits)
        words = [
            (received_bytes[index] << 8) | received_bytes[index + 1]
            for index in range(0, len(received_bytes) - 1, 2)
        ]
        words_hex = [
            f"第 {index + 1} 段 {word:016b} (0x{word:04X})"
            for index, word in enumerate(words)
        ]
        running = 0
        add_lines = []
        for index, word in enumerate(words):
            raw = running + word
            carry = raw >> 16
            folded = (raw & 0xFFFF) + carry
            add_lines.append(
                f"{running:016b} + {word:016b} = {raw:017b}"
                + (f" → 回卷 {folded:016b}" if carry else "")
            )
            running = folded
        steps = [
            (
                "【接收端】重新按 16 位分段",
                f"{len(words)} 段",
                "收到的数据连同最后的校验和一起分段：\n" + "\n".join(words_hex),
            ),
            (
                "【接收端】反码累加（含校验和）",
                f"0x{running:04X}",
                "逐段相加，有进位就加回最低位：\n" + "\n".join(add_lines),
            ),
            (
                "【接收端】看结果是否全 1",
                sum_hex or "—",
                f"最终和 {running:016b} (0x{running:04X})\n"
                + (
                    "全为 1 → 与发送端互补，数据完整，通过"
                    if valid else "不全是 1 → 说明某段被改动，帧出错"
                ),
            ),
        ]
        return {
            "title": "校验通过" if valid else "检测到传输错误",
            "color": COLOR_PASS if valid else COLOR_ERROR,
            "detail": detail,
            "extra": "仅用于检错，不能定位或纠正错误位。",
            "data": self.received_bits[:len(self.current["data"])],
            "step": steps[2],
            "steps": steps,
        }

    def _check_crc(self):
        verdict = crc.crc_check(
            self.received_bits,
            preset=self.CRC_PRESET,
            data_len=len(self.current["data"]),
        )
        valid = verdict.get("ok", True) and not verdict.get("detected", False)
        message = verdict.get("message", "")
        remainder_hex = verdict.get("result", {}).get("remainder_hex")
        detail = message
        data_length = len(self.current["data"])
        if remainder_hex is not None:
            value = int(remainder_hex, 16)
            detail += (
                f"\n【接收端】整帧 {len(self.received_bits)} 位 ÷ 0x1021\n"
                f"余数 {value:016b} ({remainder_hex})"
                + (" → 全 0，通过" if valid else " → 非 0，帧损坏")
            )
        received_data = self.received_bits[:data_length]
        received_crc = self.received_bits[data_length:]
        remainder_value = int(remainder_hex, 16) if remainder_hex else 0
        # 接收端拆成三步讲给初学者：拆帧 → 再除一次 → 看余数。
        steps = [
            (
                "【接收端】1. 把帧拆回两段",
                f"{data_length} + {len(received_crc)} 位",
                f"前 {data_length} 位是原始数据\n"
                f"后 {len(received_crc)} 位是发送端附上的 CRC\n"
                f"收到的 CRC = {received_crc}",
            ),
            (
                "【接收端】2. 整帧再做一次模 2 除法",
                f"{len(self.received_bits)} 位 ÷ 0x1021",
                "接收端不“反向解码”，而是把「数据 + CRC」整体\n"
                "当作被除数，再除以同一个多项式 0x1021\n"
                "规则和发送端一模一样：最高位为 1 就异或 0x1021\n"
                "数据没被改动时，整帧除完的余数应为全 0",
            ),
            (
                "【接收端】3. 看余数判断对错",
                remainder_hex or "—",
                f"余数 = {remainder_value:016b} (0x{remainder_value:04X})\n"
                + (
                    "余数为全 0 → 说明数据没被改动，校验通过"
                    if valid else "余数非 0 → 数据在传输中被改动，判为损坏"
                )
                + "\nCRC 只能发现错误，不能定位，只能请求重传",
            ),
        ]
        return {
            "title": "余数为零，通过" if valid else "余数非零，帧损坏",
            "color": COLOR_PASS if valid else COLOR_ERROR,
            "detail": detail,
            "extra": "CRC 能检测常见传输错误，但本页面不执行纠错。",
            "data": self.received_bits[:data_length],
            "step": steps[2],
            "steps": steps,
        }

    def _check_hamming(self):
        verdict = hamming.hamming_decode(self.received_bits)
        ok = verdict.get("ok", True)
        corrected_frame = verdict.get("corrected_frame", self.received_bits)
        corrected = ok and corrected_frame != self.received_bits
        error_pos = verdict.get("error_pos")
        syndrome = verdict.get("syndrome")
        message = verdict.get("message", "")

        restored_data = "".join(
            corrected_frame[block_start + offset]
            for block_start in range(0, len(corrected_frame), 7)
            for offset in (2, 4, 5, 6)
        )[:len(self.current["data"])]
        if not ok:
            title = "检测到无法纠正的错误"
            detail = message
            extra = "请每次只反转一个接收位，再观察汉明码纠错。"
        elif corrected:
            title = "错误已定位并纠正"
            position = f" 错误位置：{error_pos}。" if error_pos is not None else ""
            detail = f"{message}{position}已使用算法返回的纠错帧恢复数据。"
            extra = f"纠错后帧：{corrected_frame}"
        else:
            title = "校验通过，无需纠错"
            detail = message
            extra = "点击上方接收帧的任意位，可观察定位与纠错结果。"

        step_text = f"hamming_decode 返回综合症 {syndrome}；{message}"
        # 接收端逐组展开校验方程，两组及以上时也全部分析。
        if syndrome is not None and self.received_bits:
            mode = self.current.get("mode", "even")
            mode_name = "偶校验" if mode == "even" else "奇校验"
            want = "偶数" if mode == "even" else "奇数"
            lines = [
                f"【接收端】{mode_name}：每组包含校验位后，1 的个数应为{want}",
            ]
            corrected_blocks = [
                corrected_frame[start:start + 7]
                for start in range(0, len(corrected_frame), 7)
            ]
            for block_index in range(len(self.received_bits) // 7):
                received_block = self.received_bits[block_index * 7:block_index * 7 + 7]
                if len(received_block) < 7:
                    break
                b1, b2, b3, b4, b5, b6, b7 = received_block
                s1 = int(b1) ^ int(b3) ^ int(b5) ^ int(b7)
                s2 = int(b2) ^ int(b3) ^ int(b6) ^ int(b7)
                s4 = int(b4) ^ int(b5) ^ int(b6) ^ int(b7)
                value = s4 * 4 + s2 * 2 + s1
                count1 = sum(int(bit) for bit in (b1, b3, b5, b7))
                count2 = sum(int(bit) for bit in (b2, b3, b6, b7))
                count4 = sum(int(bit) for bit in (b4, b5, b6, b7))
                lines.append("")
                lines.append(
                    f"第 {block_index + 1} 组收到 {received_block}"
                    f"（共 {received_block.count('1')} 个 1）"
                )
                lines.append(
                    f"s1 = {b1}⊕{b3}⊕{b5}⊕{b7} = {s1}"
                    f"（{count1} 个 1，{mode_name}应{want}）"
                )
                lines.append(
                    f"s2 = {b2}⊕{b3}⊕{b6}⊕{b7} = {s2}"
                    f"（{count2} 个 1，{mode_name}应{want}）"
                )
                lines.append(
                    f"s4 = {b4}⊕{b5}⊕{b6}⊕{b7} = {s4}"
                    f"（{count4} 个 1，{mode_name}应{want}）"
                )
                if value:
                    before = received_block[value - 1]
                    block = corrected_blocks[block_index] if block_index < len(corrected_blocks) else received_block
                    after = block[value - 1] if len(block) == 7 else before
                    lines.append(
                        f"伴随式 {s4}{s2}{s1} = {value} → 第 {value} 位出错，{before}→{after}"
                    )
                else:
                    lines.append("伴随式 000 = 0 → 无错误")
            lines.append("")
            lines.append("纠错后帧 " + corrected_frame)
            lines.append("取每组第 3/5/6/7 位 → " + restored_data)
            step_text = "\n".join(lines)
        return {
            "title": title,
            "color": COLOR_PASS if ok else COLOR_ERROR,
            "detail": detail,
            "extra": extra,
            "data": restored_data,
            "corrected_frame": corrected_frame,
            "step": (
                "综合症与纠错",
                "".join(map(str, syndrome)) if syndrome is not None else "—",
                step_text,
            ),
        }

    def _build_demo_player(self):
        self._demo_steps = []
        self.step_cards = []
        self._demo_focus = set()
        self._demo_corrected_frame = None
        self._demo_error_index = None
        self._demo_retransmitted = False
        self._corrected_bits = ""
        self._corrected_fixed = set()
        self._reveal_corrected = False
        self.demo_player = StepPlayer(self, interval=900)
        self.demo_player.pack(fill="x", padx=24, pady=(0, 6))

    def _setup_demo(self, steps):
        """重新装载四步计算过程，并清空卡片等待逐步展示。"""
        self._demo_steps = [tuple(step) for step in steps]
        titles = [
            f"{index + 1}. {step[0]}"
            for index, step in enumerate(self._demo_steps)
        ]
        corrected = getattr(self, "_demo_corrected_frame", None)
        error_index = getattr(self, "_demo_error_index", None)
        if corrected:
            start = len(self._demo_steps)
            if error_index is not None:
                titles.append(
                    f"{start + 1}. 定位错误位：第 {error_index + 1} 位"
                )
                titles.append(
                    f"{start + 2}. 纠错：第 {error_index + 1} 位取反，生成纠错后帧"
                )
                titles.append(f"{start + 3}. 从纠错后帧恢复原始数据")
            else:
                titles.append(f"{start + 1}. 候选位不唯一，无法纠错")
                titles.append(f"{start + 2}. 请求重传，收到重传帧")
                titles.append(f"{start + 3}. 从重传帧恢复原始数据")
        self.demo_player.load(titles, self._apply_checksum_step)

    def _apply_checksum_step(self, index):
        total = len(self._demo_steps)
        if not total:
            self._render_steps([])
            self._highlight_step_cards(-1)
            self._demo_focus = set()
            self._hide_corrected_frame()
            self._draw_frames()
            return
        visible = 0 if index < 0 else min(index + 1, total)
        self._render_steps(self._demo_steps[:visible])
        self._highlight_step_cards(min(index, total - 1) if index >= 0 else -1)
        self._scroll_to_step(min(index, visible - 1) if index >= 0 else -1)
        error_index = getattr(self, "_demo_error_index", None)
        if index < total:
            self._demo_focus = self._step_focus(index)
        elif index == total:
            self._demo_focus = (
                {error_index} if error_index is not None else set()
            )
        else:
            self._demo_focus = set()
        if getattr(self, "_demo_corrected_frame", None):
            self._show_corrected_frame(reveal=index >= total + 1)
        else:
            self._hide_corrected_frame()
        self._draw_frames()

    def _highlight_step_cards(self, index):
        for position, card in enumerate(getattr(self, "step_cards", [])):
            if position == index:
                card.configure(
                    highlightbackground="#2563EB", highlightthickness=2,
                )
            elif 0 <= position < index:
                card.configure(
                    highlightbackground="#93C5FD", highlightthickness=1,
                )
            else:
                card.configure(
                    highlightbackground="#D5DDE9", highlightthickness=1,
                )

    def _step_focus(self, index):
        """按当前步骤给出需要高亮的帧位集合。"""
        if index < 0 or not self.current:
            return set()
        frame = self.current.get("frame") or ""
        total = len(frame)
        check = set(self.current.get("check_indices") or ())
        data_positions = set(range(total)) - check
        if index == 0:
            return data_positions
        if index == 1:
            return check or set(range(total))
        if index == 2:
            return set(range(total))
        return set(self.flipped_positions) or check

    def _draw_frames(self):
        if self._hamming_view():
            self.sent_row.pack_forget()
            self.received_row.pack_forget()
            self.corrected_row.pack_forget()
            self.matrix_row.pack_forget()
            if not self.hamming_row.winfo_ismapped():
                self.hamming_row.pack(fill="x", padx=8, pady=(2, 6))
            self.frame_hint.configure(
                text="每组 7 位 · 蓝底为第 1、2、4 位校验位 · 点击接收位翻转",
            )
            check = self.current["check_indices"]
            focus = getattr(self, "_demo_focus", set())
            self._draw_hamming(
                self.hamming_canvases["sent"], self.current["frame"],
                check=check, focus=focus,
            )
            self._draw_hamming(
                self.hamming_canvases["received"], self.received_bits,
                check=check, flipped=self.flipped_positions,
                interactive=True, focus=focus,
            )
            corrected = getattr(self, "_demo_corrected_frame", None)
            corrected_canvas = self.hamming_canvases["corrected"]
            if corrected:
                self._draw_hamming(
                    corrected_canvas, corrected, check=check, panel=True,
                    fixed=getattr(self, "_corrected_fixed", set()),
                    accent="#059669",
                )
                self.hamming_labels["corrected"].configure(
                    text="纠错后 ✓", fg="#047857",
                    font=(FONT_FAMILY, 11, "bold"),
                )
            else:
                self.hamming_labels["corrected"].configure(
                    text="纠错后", fg="#94A3B8", font=FONT_BOLD,
                )
                corrected_canvas.delete("all")
                corrected_canvas.create_text(
                    max(corrected_canvas.winfo_width(), 60) / 2,
                    max(corrected_canvas.winfo_height(), 60) / 2,
                    text="暂无纠错结果",
                    fill="#A0AEC0", font=(FONT_FAMILY, 10),
                )
                self.correction_note.pack_forget()
            return

        if self._matrix_view():
            self.sent_row.pack_forget()
            self.received_row.pack_forget()
            self.corrected_row.pack_forget()
            self.hamming_row.pack_forget()
            if not self.matrix_row.winfo_ismapped():
                self.matrix_row.pack(fill="x", padx=8, pady=(2, 6))
            self.frame_hint.configure(
                text="蓝底为校验位 · 点击接收矩阵方块反转 · 红格为错误位",
            )
            check = self.current["check_indices"]
            focus = getattr(self, "_demo_focus", set())
            self._draw_matrix(
                self.matrix_canvases["sent"], self.current["frame"],
                check=check, focus=focus,
            )
            self._draw_matrix(
                self.matrix_canvases["received"], self.received_bits,
                check=check, flipped=self.flipped_positions,
                interactive=True, focus=focus,
            )
            corrected = getattr(self, "_demo_corrected_frame", None)
            corrected_canvas = self.matrix_canvases["corrected"]
            if corrected:
                self._draw_matrix(
                    corrected_canvas, corrected,
                    check=check, accent="#059669", panel=True,
                    fixed=getattr(self, "_corrected_fixed", set()),
                )
                self.matrix_labels["corrected"].configure(
                    text="纠错后 ✓", fg="#047857",
                    font=(FONT_FAMILY, 11, "bold"),
                )
            else:
                self.matrix_labels["corrected"].configure(
                    text="纠错后", fg="#94A3B8", font=FONT_BOLD,
                )
                corrected_canvas.delete("all")
                corrected_canvas.create_text(
                    max(corrected_canvas.winfo_width(), 60) / 2,
                    max(corrected_canvas.winfo_height(), 60) / 2,
                    text="暂无纠错结果",
                    fill="#A0AEC0", font=(FONT_FAMILY, 10),
                )
                self.correction_note.pack_forget()
            return

        self.matrix_row.pack_forget()
        self.hamming_row.pack_forget()
        self.frame_hint.configure(
            text="蓝框为校验位 · 点击接收帧反转 · 红框为错误位",
        )
        if not self.received_row.winfo_ismapped():
            self.received_row.pack(fill="x", padx=14, pady=(0, 6))
        if not self.sent_row.winfo_ismapped():
            self.sent_row.pack(fill="x", padx=14, before=self.received_row)
        frame = self.current["frame"] if self.current else ""
        check_indices = self.current["check_indices"] if self.current else set()
        focus = getattr(self, "_demo_focus", set())
        self._draw_bits(
            self.sent_canvas, frame, check_indices=check_indices,
            focus=focus,
        )
        self._draw_bits(
            self.received_canvas,
            self.received_bits,
            check_indices=check_indices,
            flipped=self.flipped_positions,
            interactive=True,
            focus=focus,
        )

    def _draw_receiver_data(self):
        if self.current and self.current.get("text") is not None:
            self.receiver_data_canvas.delete("all")
            self.receiver_data_canvas.create_text(
                max(self.receiver_data_canvas.winfo_width(), 220) / 2, 22,
                text=self.current["text"], fill=self.receiver_data_color,
                font=("Consolas", 13, "bold"),
            )
            return
        self._draw_bits(
            self.receiver_data_canvas,
            self.receiver_data_bits,
            check_indices=set(range(len(self.receiver_data_bits))),
            accent=self.receiver_data_color,
            show_positions=False,
        )

    def _draw_hamming(
        self, canvas, bits, check=None, flipped=None, fixed=None,
        focus=None, interactive=False, accent=COLOR_PRIMARY, panel=False,
    ):
        """汉明码按 7 位一组分行显示，组内位号 1~7，校验位在 1、2、4。"""
        canvas.delete("all")
        if not bits:
            canvas.create_text(
                8, 20, anchor="w", text="等待生成发送帧",
                fill="#94A3B8", font=(FONT_FAMILY, 10),
            )
            return
        group_size = 7
        groups = max(1, math.ceil(len(bits) / group_size))
        check = check or set()
        flipped = flipped or set()
        fixed = fixed or set()
        focus = focus or set()
        width = max(canvas.winfo_width(), 80)
        height = max(canvas.winfo_height(), 80)
        gap = 3
        cell = min(
            26,
            (width - 16 - gap * (group_size - 1)) / group_size,
            (height - 22 - 13 * groups) / groups,
        )
        cell = max(cell, 7)
        grid_width = cell * group_size + gap * (group_size - 1)
        start_x = max((width - grid_width) / 2, 6)
        row_height = cell + 13
        start_y = max((height - row_height * groups) / 2, 2)
        font_size = 11 if cell >= 15 else 9
        if panel:
            _rounded_rectangle(
                canvas, start_x - 6, start_y - 4,
                start_x + grid_width + 6,
                start_y + row_height * groups - 5, 10,
                fill="#ECFDF5", outline="#10B981", width=2,
            )
        for index, bit in enumerate(bits):
            group, column = divmod(index, group_size)
            x1 = start_x + column * (cell + gap)
            y1 = start_y + group * row_height
            x2, y2 = x1 + cell, y1 + cell
            selected = index in flipped
            corrected_bit = index in fixed
            is_check = index in check
            if corrected_bit:
                background, border, foreground = "#059669", "#047857", "#FFFFFF"
            elif selected:
                background, border, foreground = COLOR_ERROR, COLOR_ERROR, "#FFFFFF"
            elif is_check:
                background, border, foreground = "#E0E7FF", accent, accent
            else:
                background, border, foreground = "#FFFFFF", "#CBD5E1", "#334155"
            tag = f"cell_{index}"
            _rounded_rectangle(
                canvas, x1, y1, x2, y2, 4,
                fill=background, outline=border, width=1, tags=(tag,),
            )
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2, text=bit, fill=foreground,
                font=("Consolas", font_size, "bold"), tags=(tag,),
            )
            # 组内位号：1~7，校验位用蓝色加粗，直接体现 2 的幂
            position = column + 1
            canvas.create_text(
                (x1 + x2) / 2, y2 + 6, text=str(position),
                fill=accent if is_check else "#A0AEC0",
                font=("Segoe UI", 7, "bold" if is_check else "normal"),
                tags=(tag,),
            )
            if index in focus:
                _rounded_rectangle(
                    canvas, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 6,
                    fill="", outline="#0EA5E9", width=2, tags=(tag,),
                )
            if interactive:
                canvas.tag_bind(
                    tag, "<Button-1>", lambda event, i=index: self._flip_bit(i),
                )

    def _draw_matrix(
        self, canvas, bits, check=None, flipped=None, fixed=None,
        focus=None, interactive=False, accent=COLOR_PRIMARY, panel=False,
    ):
        """把帧按 (cols+1) 列排成两行数据 + 行/列校验的矩阵。"""
        canvas.delete("all")
        if not bits or not self.current:
            return
        cols = self.current["cols"] + 1
        rows = max(1, math.ceil(len(bits) / cols))
        check = check or set()
        flipped = flipped or set()
        fixed = fixed or set()
        focus = focus or set()
        width = max(canvas.winfo_width(), 80)
        height = max(canvas.winfo_height(), 80)
        gap = 3
        # 纠错结果格子更大，方便投影时看清
        cell_cap = 34 if panel else 30
        inset = 10 if panel else 6
        cell = min(
            cell_cap,
            (width - 10 - gap * (cols - 1)) / cols,
            (height - inset - gap * (rows - 1)) / rows,
        )
        cell = max(cell, 8)
        grid_width = cell * cols + gap * (cols - 1)
        grid_height = cell * rows + gap * (rows - 1)
        start_x = max((width - grid_width) / 2, 5)
        start_y = max((height - grid_height) / 2, 3)
        font_size = 13 if cell >= 26 else 11 if cell >= 17 else 9
        if panel:
            _rounded_rectangle(
                canvas, start_x - 6, start_y - 6,
                start_x + grid_width + 6, start_y + grid_height + 6, 10,
                fill="#ECFDF5", outline="#10B981", width=2,
            )
        for index, bit in enumerate(bits):
            row, column = divmod(index, cols)
            x1 = start_x + column * (cell + gap)
            y1 = start_y + row * (cell + gap)
            x2, y2 = x1 + cell, y1 + cell
            selected = index in flipped
            corrected_bit = index in fixed
            is_check = index in check
            if corrected_bit:
                background, border, foreground = "#059669", "#047857", "#FFFFFF"
            elif selected:
                background, border, foreground = COLOR_ERROR, COLOR_ERROR, "#FFFFFF"
            elif is_check:
                background, border, foreground = "#E0E7FF", accent, accent
            else:
                background, border, foreground = "#FFFFFF", "#CBD5E1", "#334155"
            tag = f"cell_{index}"
            _rounded_rectangle(
                canvas, x1, y1, x2, y2, 4,
                fill=background, outline=border, width=1, tags=(tag,),
            )
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2, text=bit, fill=foreground,
                font=("Consolas", font_size, "bold"), tags=(tag,),
            )
            if index in focus:
                _rounded_rectangle(
                    canvas, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 6,
                    fill="", outline="#0EA5E9", width=2, tags=(tag,),
                )
            if interactive:
                canvas.tag_bind(
                    tag, "<Button-1>", lambda event, i=index: self._flip_bit(i),
                )

    def _draw_bits(
        self, canvas, bits, check_indices=None, flipped=None,
        interactive=False, accent=COLOR_PRIMARY, show_positions=True,
        focus=None, fixed=None,
    ):
        canvas.delete("all")
        if not bits:
            canvas.create_text(
                8, 20, anchor="w", text="等待生成发送帧",
                fill="#94A3B8", font=(FONT_FAMILY, 10),
            )
            return

        check_indices = check_indices or set()
        flipped = flipped or set()
        focus = focus or set()
        fixed = fixed or set()
        width = max(canvas.winfo_width(), 220)
        count = len(bits)
        gap = 3 if count <= 32 else 1
        cell_width = min(26, (width - 12 - gap * (count - 1)) / count)
        cell_width = max(cell_width, 6)
        bit_font_size = 10 if cell_width >= 12 else 8
        total_width = cell_width * count + gap * (count - 1)
        start_x = max((width - total_width) / 2, 4)
        # 根据画布实际高度计算位块与下标位置，避免下标被底边裁掉。
        canvas_height = max(canvas.winfo_height(), 30)
        if show_positions:
            box_height = max(min(25, canvas_height - 18), 14)
            label_y = 2 + box_height + 6
        else:
            box_height = max(min(24, canvas_height - 4), 16)
            label_y = 0

        for index, bit in enumerate(bits):
            x1 = start_x + index * (cell_width + gap)
            x2 = x1 + cell_width
            selected = index in flipped
            corrected_bit = index in fixed
            check = index in check_indices
            if corrected_bit:
                background, border, foreground = "#059669", "#047857", "#FFFFFF"
            elif selected:
                background, border, foreground = COLOR_ERROR, COLOR_ERROR, "#FFFFFF"
            elif check:
                background, border, foreground = "#E0E7FF", accent, accent
            else:
                background, border, foreground = "#FFFFFF", "#CBD5E1", "#334155"
            tag = f"bit_{index}"
            _rounded_rectangle(
                canvas, x1, 2, x2, 2 + box_height, 4,
                fill=background, outline=border, width=1, tags=(tag,),
            )
            canvas.create_text(
                (x1 + x2) / 2, 2 + box_height / 2, text=bit,
                fill=foreground, font=("Consolas", bit_font_size, "bold"), tags=(tag,),
            )
            if index in focus:
                _rounded_rectangle(
                    canvas, x1 - 2, 0, x2 + 2, 4 + box_height, 6,
                    fill="", outline="#0EA5E9", width=2, tags=(tag,),
                )
            if show_positions:
                canvas.create_text(
                    (x1 + x2) / 2, label_y, text=str(index + 1),
                    fill="#A0AEC0", font=("Segoe UI", 7), tags=(tag,),
                )
            if interactive:
                canvas.tag_bind(
                    tag, "<Button-1>", lambda event, i=index: self._flip_bit(i),
                )

    @staticmethod
    def _shorten_bit_runs(text, limit=22):
        """卡片内压缩超长位串，避免 ASCII 文本的数据位撑破步骤卡。"""

        def replace(match):
            bits = match.group(0)
            if len(bits) <= limit:
                return bits
            half = limit // 2
            return f"{bits[:half]}…{bits[-half:]}（共 {len(bits)} 位）"

        return re.sub(r"[01]{17,}", replace, text)

    def _on_step_inner_configure(self, event=None):
        self.step_canvas.configure(scrollregion=self.step_canvas.bbox("all"))

    def _on_step_canvas_configure(self, event):
        self.step_canvas.itemconfigure(self._step_window, width=event.width)

    def _on_step_wheel(self, event):
        self.step_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _scroll_to_step(self, index):
        """把当前步骤卡滚动到可视区域，便于逐步演示时对照。"""
        if not self.step_cards or index < 0 or index >= len(self.step_cards):
            return
        self.step_inner.update_idletasks()
        card = self.step_cards[index]
        total = max(self.step_inner.winfo_height(), 1)
        top = card.winfo_y()
        bottom = top + card.winfo_height()
        canvas_height = max(self.step_canvas.winfo_height(), 1)
        view_top = self.step_canvas.canvasy(0)
        if top < view_top or bottom > view_top + canvas_height:
            self.step_canvas.yview_moveto(max(0.0, (top - 8) / total))

    def _render_steps(self, steps):
        """按可见步骤重建卡片列表，完整展示每一步的算式与中间结果。"""
        for child in self.step_inner.winfo_children():
            child.destroy()
        self.step_cards = []
        self.step_title_labels = []
        self.step_value_labels = []
        self.step_description_labels = []
        colors = ("#6366F1", COLOR_PRIMARY, "#0891B2", COLOR_PASS)
        if not steps:
            placeholder = tk.Label(
                self.step_inner,
                text="生成发送帧后，这里会逐步展开每一步的算式、代入的数字与结果。",
                bg=COLOR_BACKGROUND, fg="#94A3B8", font=FONT_NORMAL, anchor="w",
            )
            placeholder.pack(fill="x", padx=4, pady=14)
            placeholder.bind("<MouseWheel>", self._on_step_wheel)
            return
        for index, (title, value, description) in enumerate(steps):
            color = colors[index % len(colors)]
            card = tk.Frame(
                self.step_inner, bg="#FFFFFF",
                highlightbackground="#D5DDE9", highlightthickness=1,
            )
            card.pack(fill="x", pady=(0, 8))
            tk.Frame(card, bg=color, height=3).pack(fill="x")

            header = tk.Frame(card, bg="#FFFFFF")
            header.pack(fill="x", padx=12, pady=(6, 2))
            tk.Label(
                header, text=f"{index + 1:02d}", bg=color, fg="#FFFFFF",
                font=("Segoe UI", 10, "bold"), width=3, pady=1,
            ).pack(side="left")
            step_title = tk.Label(
                header, text=title, bg="#FFFFFF", fg="#263248",
                font=(FONT_FAMILY, 13, "bold"), anchor="w",
            )
            step_title.pack(side="left", padx=(8, 0))

            step_value = tk.Label(
                card, text=self._shorten_bit_runs(value, 26), bg="#F8FAFC",
                fg=color, font=("Consolas", 12, "bold"), anchor="w",
                padx=8, pady=3, justify="left",
            )
            step_value.pack(fill="x", padx=12, pady=(2, 3))
            multiline = "\n" in description
            step_desc = tk.Label(
                card,
                text=description if multiline else self._shorten_bit_runs(description),
                bg="#FFFFFF", fg="#3B4A5E",
                font=("Consolas", 11) if multiline else (FONT_FAMILY, 12),
                justify="left", anchor="nw", width=1, wraplength=520,
            )
            step_desc.pack(fill="x", padx=12, pady=(0, 8))
            card.bind(
                "<Configure>",
                lambda event, label=step_desc: label.configure(
                    wraplength=max(event.width - 26, 220),
                ),
            )
            self.step_cards.append(card)
            self.step_title_labels.append(step_title)
            self.step_value_labels.append(step_value)
            self.step_description_labels.append(step_desc)
            for widget in (card, header, step_title, step_value, step_desc):
                widget.bind("<MouseWheel>", self._on_step_wheel)

    def _clear_results(self):
        self.current = None
        self.received_bits = ""
        self.flipped_positions.clear()
        self.receiver_data_bits = ""
        self._draw_frames()
        self._draw_receiver_data()
        self.receiver_strip.configure(bg="#CBD5E1")
        self.receiver_status.configure(text="等待有效输入", fg="#64748B")
        self.receiver_state.configure(text="WAITING FOR FRAME", fg="#94A3B8")
        self._draw_receiver_icon("#94A3B8", "…")
        for metric in self.receiver_metric_values:
            metric.configure(text="—", fg="#334155")
        self.receiver_detail.configure(text="请输入有效数据。")
        self.receiver_extra.configure(text="")
        self._render_steps([])
        self._demo_steps = []
        if hasattr(self, "demo_player"):
            self.demo_player.load([])

    @staticmethod
    def _toggle_bit(bits, index):
        return bits[:index] + str(1 - int(bits[index])) + bits[index + 1:]


__all__ = ["ChecksumView"]


if __name__ == "__main__":
    root = tk.Tk()
    root.title("校验实验室")
    window_width, window_height = 1100, 800
    x = max((root.winfo_screenwidth() - window_width) // 2, 0)
    y = max((root.winfo_screenheight() - window_height) // 2, 0)
    root.geometry(f"{window_width}x{window_height}+{x}+{y}")
    root.minsize(1000, 760)
    ChecksumView(root).pack(fill="both", expand=True)
    root.update_idletasks()
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()
    root.mainloop()
