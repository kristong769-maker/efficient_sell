# -*- coding: utf-8 -*-
"""Windows native UI for EasySell."""

import json
import math
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from update_support import (
    LATEST_RELEASE_API,
    UpdateError,
    download_file,
    download_text,
    fetch_latest_release,
    parse_sha256_file,
    select_release_update,
    sha256_file,
)

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / ".data"
UI_PREFERENCES = DATA_DIR / "ui-preferences.json"
APP_NAME = "EasySell"
APP_VERSION = "1.3.0"
BG = "#edf0fa"
BG_END = "#dbd7f3"
PANEL = "#ffffff"
PANEL_2 = "#f6f8fa"
LISTING_PANEL = "#f3f7fb"
LINE = "#dce3e9"
TEXT = "#1b2838"
MUTED = "#6b7a8c"
BLUE = "#2a475e"
GREEN = "#3c6c5d"
RED = "#963e49"
NAVY = "#1b2838"
HEADER_MUTED = "#b6c2ce"
SOFT_BLUE = "#edf3f7"
SOFT_GREEN = "#e9f1ed"
SOFT_AMBER = "#f9f4ed"
AMBER = "#77502e"
WARM_BUTTON = "#805638"
INPUT_FOCUS = "#6687a1"
CONTENT_WIDTH = 1040
MIN_ART_FORM_WIDTH = 670
CARD_RADIUS = 12
DARK_BG = "#16202d"
DARK_CARD_HOVER = "#263a52"
SKY_THEMES = {
    "light": ("#e3f2f8", BG, BG_END, "#f9f8ff", "#b6b4da", "#9794c7", "#d5d6ec", "#c5cde5", "#b6c2df"),
    "dark": ("#112232", DARK_BG, "#312e50", "#414568", "#716f99", "#aaa9d3", "#303653", "#252d48", "#172238"),
}
BUTTON_HOVER = {
    BLUE: "#223b50",
    RED: "#80313c",
    SOFT_BLUE: "#e2ebf1",
    PANEL_2: "#e9eff4",
}
DARK_SURFACES = {
    BG: DARK_BG, PANEL: "#1f2f42", PANEL_2: "#253548",
    LISTING_PANEL: "#23364a", LINE: "#384b60",
    BLUE: "#36536c", RED: "#70404c", SOFT_BLUE: "#293f54", SOFT_GREEN: "#263f3e",
    SOFT_AMBER: "#342f2f", WARM_BUTTON: "#79563e", INPUT_FOCUS: "#7596b0",
    "#e9edf1": "#172230", "#eef1f4": "#202c3b", "#e9e0d6": "#54453f",
    "#e2ebf1": "#344d64", "#e9eff4": "#2f4358", "#edf2f5": "#33485d",
    "#223b50": "#2b465d", "#345772": "#42647f", "#80313c": "#613641",
    "#916445": "#8d653f", "#6b482f": "#644632", "#dfeae4": "#304b47",
    "#b8cfc4": "#46665f", "#9bb0c1": "#5a738b",
    "#e7eef4": "#334b61", "#deebf3": "#385773", "#d8e8ff": "#37516a",
    "#d3dde7": "#485f75", "#a9bed4": "#59758e", "#dce5eb": "#34495d",
}
DARK_FOREGROUNDS = {
    TEXT: "#e0e8f0", MUTED: "#adbdcb", BLUE: "#b0c9de", GREEN: "#a0c7b6",
    RED: "#eda8b0", AMBER: "#d9b491",
    "#657283": "#92a2b2", "#9aa8b3": "#8c9dad", "#788795": "#9baebb",
    "#87939e": "#8c9caa",
}
ICON_LINES = {
    "scan": (((7, 2), (4, 3), (2, 6), (2, 9), (4, 12), (7, 13),
              (10, 12), (12, 9), (12, 6), (10, 3), (7, 2)), ((11, 11), (16, 16))),
    "listing": (((6, 4), (3, 4), (3, 16), (15, 16), (15, 4), (12, 4)),
                ((6, 2), (12, 2), (12, 6), (6, 6), (6, 2)),
                ((6, 9), (12, 9)), ((6, 12), (12, 12))),
    "instant": (((10, 1), (3, 10), (8, 10), (7, 17), (15, 7), (10, 7), (10, 1)),),
    "update": (((15, 6), (13, 3), (9, 2), (5, 3), (2, 7)),
               ((15, 2), (15, 6), (11, 6)),
               ((3, 12), (5, 15), (9, 16), (13, 15), (16, 11)),
               ((3, 16), (3, 12), (7, 12))),
}
PRICE_MODE_BUYER = "买家支付总价"
PRICE_MODE_RECEIVE = "卖家实收金额"
PRICE_MODE_LOWEST = "市场最低在售价"
PRICE_MODE_HIGHEST = "最高求购价（优先立即成交）"
CATEGORY_ALL = "全部可售商品"
CATEGORY_CASES = "武器箱"
CATEGORY_KEYS = "钥匙"
CATEGORY_CARDS = "集换式卡牌"
CATEGORY_SPECIFIC = "特定商品"
CATEGORY_VALUES = (
    CATEGORY_ALL,
    CATEGORY_CASES,
    CATEGORY_KEYS,
    CATEGORY_CARDS,
    CATEGORY_SPECIFIC,
)
CATEGORY_KEYS_BY_LABEL = {
    CATEGORY_ALL: "all",
    CATEGORY_CASES: "weapon_case",
    CATEGORY_KEYS: "key",
    CATEGORY_CARDS: "trading_card",
    CATEGORY_SPECIFIC: "specific",
}


class ApiError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def show_main_window(root):
    if os.name == "nt":
        try:
            import window_restore

            # Tk keeps WS_EX_LAYERED after opacity returns to 100%. Both
            # values round to 255 on Windows. Do this once, while withdrawn.
            root.attributes("-alpha", 0.999)
            root.attributes("-alpha", 1.0)
            window_restore.install(root)
        except (ImportError, AttributeError, OSError, tk.TclError):
            # A missing Windows API must not prevent the normal Tk window.
            pass
    root.deiconify()


def blend_color(start, end, fraction):
    return "#" + "".join(
        f"{round(left + (right - left) * fraction):02x}"
        for left, right in zip(start, end)
    )


def gradient_colors(widget, start, end):
    return tuple(
        tuple(value // 257 for value in widget.winfo_rgb(color))
        for color in (start, end)
    )


class CanvasGradient:
    """Keep the color bands on the canvas; resizing only changes their geometry."""

    def __init__(self, canvas, start, end, *, diagonal, middle=None):
        self.canvas = canvas
        self.diagonal = diagonal
        self.size = None
        self.set_colors(start, end, middle)

    def set_colors(self, start, end, middle=None):
        steps = 40 if self.diagonal else 64
        if middle:
            first = gradient_colors(self.canvas, start, middle)
            last = gradient_colors(self.canvas, middle, end)
            self.colors = [
                blend_color(*first, t * 2) if t <= .5 else blend_color(*last, t * 2 - 1)
                for t in (i / (steps - 1) for i in range(steps))
            ]
        else:
            first, last = gradient_colors(self.canvas, start, end)
            self.colors = [blend_color(first, last, i / (steps - 1)) for i in range(steps)]
        for item, color in zip(self.canvas.find_withtag("gradient"), self.colors):
            self.canvas.itemconfigure(item, fill=color)

    def clear(self):
        if self.size is not None:
            self.canvas.delete("gradient")
            self.size = None

    def resize(self, width, height):
        if min(width, height) < 2:
            return
        # For a 135-degree gradient, equal colors lie on x + y = constant.
        span = width + height if self.diagonal else width
        size = (span, span if self.diagonal else height)
        if self.size == size:
            return
        if self.size is None:
            for i, color in enumerate(self.colors):
                if self.diagonal:
                    self.canvas.create_polygon(
                        i, 0, i + 1, 0, 0, i + 1, 0, i,
                        fill=color, outline="", tags="gradient",
                    )
                else:
                    self.canvas.create_rectangle(
                        i, 0, i + 1, 1, fill=color, outline="", tags="gradient",
                    )
            self.canvas.tag_lower("gradient")
            steps = len(self.colors)
            self.size = (steps, steps if self.diagonal else 1)
        self.canvas.scale("gradient", 0, 0, size[0] / self.size[0], size[1] / self.size[1])
        self.size = size


class MoonScene:
    """Fixed backdrop, kept outside the scrollable form and its hit targets."""

    def __init__(self, canvas):
        self.canvas = canvas
        start, middle, end = SKY_THEMES["light"][:3]
        self.gradient = CanvasGradient(canvas, start, end, middle=middle, diagonal=True)
        self.theme = None
        self.portraits = []
        self.avatar = None
        try:
            source = tk.PhotoImage(master=canvas, file=str(ROOT / "public" / "moon-dragon.png"))
            self.portraits = [source.subsample(step) for step in (3, 4, 5)]
            # Keep a small face detail for windows with no room for the full figure.
            self.avatar = tk.PhotoImage(master=canvas, width=44, height=44)
            canvas.tk.call(self.avatar, "copy", source, "-from", 216, 0, 656, 440, "-subsample", 10)
        except tk.TclError:
            # Missing optional art must not prevent access to inventory.
            self.avatar = None

        self.ridges = []
        for points in (
            (0,93, 120,70, 232,105, 305,94, 522,140, 716,99, 827,115, 988,68, 1067,94, 1200,52),
            (0,62, 83,92, 137,85, 332,135, 470,115, 670,153, 880,113, 998,128, 1123,91, 1200,112),
            (0,118, 101,108, 260,151, 417,135, 558,161, 762,137, 898,153, 1050,115, 1125,129, 1200,89),
        ):
            item = canvas.create_polygon(*points, 1200, 180, 0, 180, outline="", tags=("scenery", "ridges"))
            self.ridges.append(item)
        self.ridge_size = (1200, 180)
        self.ridge_y = 0
        tags = ("scenery", "portrait")
        self.moon = canvas.create_oval(-120, 19, 120, 259, outline="", tags=tags)
        self.rings = [
            canvas.create_oval(-r, 139 - r, r, 139 + r, fill="", tags=tags)
            for r in (116, 128)
        ]
        for x, y, r in ((-106, 67, 7), (104, 45, 7), (-127, 166, 7), (145, 121, 6),
                        (132, 370, 7), (-134, 397, 6), (-94, 43, 3), (128, 85, 3)):
            canvas.create_polygon(
                x, y-r, x+1, y-1, x+r, y, x+1, y+1, x, y+r, x-1, y+1, x-r, y, x-1, y-1,
                outline="", tags=(*tags, "spark"),
            )
        self.art = canvas.create_image(0, 0, anchor="n", tags=tags)
        self.portrait = None
        self.position = (0, 0)
        self.scale = 1
        canvas.itemconfigure("portrait", state="hidden")

    def set_theme(self, mode):
        if self.theme == mode:
            return
        self.theme = mode
        start, middle, end, moon, ring, star, *ridges = SKY_THEMES[mode]
        self.gradient.set_colors(start, end, middle)
        self.canvas.itemconfigure(self.moon, fill=moon)
        for item in self.rings:
            self.canvas.itemconfigure(item, outline=ring)
        self.canvas.itemconfigure("spark", fill=star)
        for item, color in zip(self.ridges, ridges):
            self.canvas.itemconfigure(item, fill=color)

    def resize(self, width, height):
        if min(width, height) < 2:
            return 0
        self.gradient.resize(width, height)
        ridge_height = max(1, min(180, round(height * .23)))
        y = height - ridge_height
        self.canvas.move("ridges", 0, y - self.ridge_y)
        self.canvas.scale("ridges", 0, y, width / self.ridge_size[0], ridge_height / self.ridge_size[1])
        self.ridge_size = (width, ridge_height)
        self.ridge_y = y

        space = min(width - MIN_ART_FORM_WIDTH - 40, int(width * .29), int(height * .55), 370)
        portrait = next((p for p in self.portraits if p.width() + 20 <= space and p.height() + 24 <= height), None)
        if portrait is not self.portrait:
            self.portrait = portrait
            self.canvas.itemconfigure("portrait", state="normal" if portrait else "hidden")
            if portrait:
                self.canvas.itemconfigure(self.art, image=portrait)
        if not portrait:
            return 0
        # Tk scales image positions, not pixels. Switch among preloaded sizes only.
        x = width - max(20, (width - CONTENT_WIDTH - space) // 2) - space // 2
        y = (height - portrait.height()) // 2
        self.canvas.move("portrait", x - self.position[0], y - self.position[1])
        self.position = (x, y)
        scale = portrait.height() / 560
        if scale != self.scale:
            self.canvas.scale("portrait", x, y, scale / self.scale, scale / self.scale)
            self.scale = scale
        return space


def rounded_points(x, y, width, height, radius):
    right, bottom = x + width, y + height
    radius = min(radius, width / 2, height / 2)
    return (
        x + radius, y, x + radius, y, right - radius, y,
        right, y, right, y + radius, right, y + radius,
        right, bottom - radius, right, bottom, right - radius, bottom,
        right - radius, bottom, x + radius, bottom, x, bottom,
        x, bottom - radius, x, bottom - radius, x, y + radius, x, y,
        x + radius, y,
    )


class RoundedPanel(tk.Frame):
    def __init__(self, parent, surface, fill, border, *, workspace=False):
        super().__init__(parent, bg=surface)
        self.backdrop = tk.Canvas(self, bg=surface, highlightthickness=0, bd=0)
        self.backdrop.place(x=0, y=0, relwidth=1, relheight=1)
        self.content = tk.Frame(self, bg=fill)
        margin = 14 if not workspace else CARD_RADIUS
        self.content.pack(fill="both", expand=True, padx=margin, pady=(margin, margin + 4))
        self.fill = fill
        self.border = border
        self.hovered = False
        # Insets (left/right, top, bottom) and opacity for each persistent layer.
        shadows = (
            [(0, 4, 0, .025), (2, 6, 2, .035), (4, 8, 4, .045)]
            if workspace else [(1, 3, 1, .045)]
        )
        self.layers = []
        for x, top, bottom, opacity in [*shadows, (1, 1, 4, None)]:
            item = self.backdrop.create_polygon(
                0, 0, 0, 0, 0, 0, smooth=True, splinesteps=20, outline="", tags="panel",
            )
            self.layers.append((item, x, top, bottom, opacity))
        self.drawn_size = None
        self.redraw()
        self.bind("<Configure>", self.resize_panel)

    def resize_panel(self, event):
        width, height = event.width, event.height
        if self.drawn_size == (width, height) or min(width, height) < 12:
            return
        self.drawn_size = (width, height)
        for item, x, top, bottom, _opacity in self.layers:
            self.backdrop.coords(
                item, *rounded_points(x, top, width - 2 * x, height - top - bottom, CARD_RADIUS)
            )

    def redraw(self):
        surface = self.cget("bg")
        shadow_colors = gradient_colors(self, surface, NAVY if surface == BG else "#000000")
        for item, _x, _top, _bottom, opacity in self.layers:
            if opacity is not None:
                self.backdrop.itemconfigure(item, fill=blend_color(*shadow_colors, opacity))
            else:
                fill = DARK_CARD_HOVER if self.hovered else self.fill
                self.backdrop.itemconfigure(item, fill=fill, outline=self.border)

    def set_hovered(self, hovered):
        if hovered == self.hovered:
            return
        self.hovered = hovered
        fill = DARK_CARD_HOVER if hovered else self.fill
        self.content.configure(bg=fill)
        for child in self.content.winfo_children():
            if isinstance(child, tk.Label):
                child.configure(bg=fill)
        self.backdrop.itemconfigure(self.layers[-1][0], fill=fill)


class GradientHeader(tk.Canvas):
    def __init__(self, parent, avatar):
        super().__init__(parent, bg=NAVY, highlightthickness=0, bd=0)
        self.gradient = CanvasGradient(self, NAVY, BLUE, middle="#39446b", diagonal=False)
        self.create_polygon(
            *rounded_points(16, 18, 43, 43, 12), smooth=True, splinesteps=20, fill=BLUE, outline=""
        )
        self.mark = self.create_text(37, 39, text="ES", fill="#d5e2ec", font=("Segoe UI", 13, "bold"))
        self.avatar = self.create_image(37, 39, image=avatar, state="hidden") if avatar else None
        self.avatar_shown = False
        self.title = self.create_text(75, 27, text=APP_NAME, fill="white",
                                      font=("Segoe UI", 21, "bold"), anchor="w")
        self.version = self.create_text(76, 58, text=f"本地运行 · v{APP_VERSION}", fill=HEADER_MUTED,
                                        font=("Microsoft YaHei UI", 9), anchor="w")
        self.status = self.create_text(0, 0, anchor="e", text="● 正在启动后台…",
                                       fill="#e5bc96", font=("Microsoft YaHei UI", 9, "bold"))
        self.actions = tk.Frame(self, bg=BLUE, highlightthickness=0)
        self.actions_window = self.create_window(0, 0, anchor="ne", window=self.actions)
        self.configure(height=84)
        self.bind("<Configure>", self.layout_header)

    def set_status(self, text, color):
        self.itemconfigure(self.status, text=text, fill=color)

    def show_avatar(self, visible):
        if self.avatar and visible != self.avatar_shown:
            self.itemconfigure(self.avatar, state="normal" if visible else "hidden")
            self.itemconfigure(self.mark, state="hidden" if visible else "normal")
            self.avatar_shown = visible

    def layout_header(self, event):
        width, height = event.width, event.height
        if self.gradient.size == (width, height):
            return
        self.gradient.resize(width, height)
        self.coords(self.status, width - 16, 26)
        self.coords(self.actions_window, width - 16, 42)


class SteamQuickSellApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("980x780")
        self.root.minsize(620, 460)
        self.root.configure(bg=BG)
        icon_path = ROOT / "assets" / "es-moon.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.backend = None
        self.backend_log = None
        self.port = self.find_free_port()
        self.token = secrets.token_urlsafe(32)
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.preview = None
        self.currency = None
        self.quote_after = None
        self.quote_revision = 0
        self.quote_ready = False
        self.reference_after = None
        self.reference_revision = 0
        self.reference_index = None
        self.estimated_receive = None
        self.preview_deadline = None
        self.expiry_after = None
        self.last_scan_payload = None
        self.last_job = None
        self.job_polling = False
        self.refresh_payload = None
        self.controls_enabled = False
        self.status_after = None
        self.status_busy = False
        self.status_misses = 0
        self.steam_account = None
        self.update_info = None
        self.update_checking = False
        self.update_downloading = False
        self.sale_in_progress = False
        self.closing = False
        self.scroll_layout_callback = None
        self.viewport_size = None
        self.content_width = None
        self.content_left = 20
        self.form_bounds = None
        self.scroll_region = None
        self.wheel_target = None
        self.wheel_remainder = 0
        self.job_result_rows = []
        self.scan_in_progress = False
        self.delist_busy = False
        self.delist_snapshot = None
        self.theme_mode = "light"
        self.theme_images = {}
        self.icon_buttons = []

        self.create_theme("light")
        self.build_ui()
        self.apply_theme(self.load_theme())
        self.price_var.trace_add("write", self.on_quote_input_changed)
        self.quantity_var.trace_add("write", self.on_quote_input_changed)
        self.set_controls_enabled(False)
        self.run_async(self.start_backend, self.backend_ready, self.backend_failed)
        self.root.after(450, self.show_previous_update_result)
        if os.environ.get("STEAM_QUICK_SELL_DISABLE_UPDATE_CHECK") != "1":
            self.root.after(1200, lambda: self.check_for_updates(silent=True))

    @staticmethod
    def find_free_port():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    @staticmethod
    def load_theme():
        try:
            return "dark" if json.loads(UI_PREFERENCES.read_text(encoding="utf-8")).get("theme") == "dark" else "light"
        except (OSError, ValueError, AttributeError):
            return "light"

    def toggle_theme(self):
        self.apply_theme("dark" if self.theme_mode == "light" else "light")
        try:
            UI_PREFERENCES.parent.mkdir(parents=True, exist_ok=True)
            UI_PREFERENCES.write_text(json.dumps({"theme": self.theme_mode}), encoding="utf-8")
        except OSError:
            pass

    def theme_bg(self, color):
        return DARK_SURFACES.get(color, color) if self.theme_mode == "dark" else color

    def theme_fg(self, color):
        return DARK_FOREGROUNDS.get(color, color) if self.theme_mode == "dark" else color

    def apply_theme(self, mode):
        if mode != self.theme_mode:
            surface_map, text_map = DARK_SURFACES, DARK_FOREGROUNDS
            if mode == "light":
                surface_map = {value: key for key, value in surface_map.items()}
                text_map = {value: key for key, value in text_map.items()}
            self.theme_mode = mode
            self.create_theme(mode)

            def recolor(widget):
                if not isinstance(widget, ttk.Widget):
                    if getattr(widget, "_hover_base", None) is not None:
                        widget.configure(bg=widget._hover_base)
                        widget._hover_base = None
                    options = {}
                    for table, properties in (
                        (surface_map, ("bg", "activebackground", "highlightbackground", "highlightcolor",
                                       "selectbackground", "selectcolor", "buttonbackground", "disabledbackground")),
                        (text_map, ("fg", "activeforeground", "disabledforeground", "insertbackground",
                                    "selectforeground")),
                    ):
                        for option in properties:
                            if option in widget.keys() and (value := widget.cget(option)) in table:
                                options[option] = table[value]
                    if options:
                        widget.configure(**options)
                if isinstance(widget, RoundedPanel):
                    for attribute in ("fill", "border"):
                        color = getattr(widget, attribute)
                        setattr(widget, attribute, surface_map.get(color, color))
                    if widget.hovered and mode == "light":
                        widget.set_hovered(False)
                    widget.redraw()
                if isinstance(widget, ttk.Combobox):
                    self.color_combobox_menu(widget)
                for child in widget.winfo_children():
                    recolor(child)

            recolor(self.root)
            self.items_tree.tag_configure("even", background=self.theme_bg(PANEL_2))
            self.items_tree.tag_configure("odd", background=self.theme_bg(PANEL))
            for index, (_line, color) in enumerate(self.job_result_rows):
                self.result_list.itemconfigure(index, foreground=self.theme_fg(color))
            self.update_search_placeholder()
            self.scene.set_theme(mode)
        self.theme_button.configure(text="切换浅色" if mode == "dark" else "切换深色")
        for button, name, color in self.icon_buttons:
            self.paint_icon(button, name, color)
        self.paint_icon(
            self.update_action_button, "update",
            "white" if self.update_action_button.cget("fg") == "white" else BLUE,
        )

    def color_combobox_menu(self, box):
        menu = box.tk.call("ttk::combobox::PopdownWindow", box._w)
        box.tk.call(f"{menu}.f.l", "configure",
                    "-background", self.theme_bg(PANEL), "-foreground", self.theme_fg(TEXT),
                    "-selectbackground", self.theme_bg("#deebf3"),
                    "-selectforeground", self.theme_fg(TEXT))

    def create_theme(self, mode):
        style = ttk.Style(self.root)
        name = f"SteamSell{mode}"
        if name in style.theme_names():
            style.theme_use(name)
            return
        style.theme_create(name, parent="clam")
        style.theme_use(name)
        self.theme_images[mode] = {}
        images_for_theme = self.theme_images[mode]
        bg, fg = self.theme_bg, self.theme_fg
        disabled_surface = self.button_surface(bg("#e9edf1"), bg(LINE))
        for name, fill, hover, pressed, border, foreground in (
            ("Listing", BLUE, "#345772", "#223b50", BLUE, "white"),
            ("Lowest", PANEL, SOFT_GREEN, "#dfeae4", "#b8cfc4", GREEN),
            ("Highest", WARM_BUTTON, "#916445", "#6b482f", WARM_BUTTON, "white"),
        ):
            images = [
                self.button_surface(bg(fill), bg(border)),
                self.button_surface(bg(hover), bg(border)),
                self.button_surface(bg(pressed), bg(border)),
                disabled_surface,
                self.button_surface(bg(fill), bg(INPUT_FOCUS)),
                self.button_surface(bg(hover), bg(INPUT_FOCUS)),
            ]
            images_for_theme[f"{name} surfaces"] = images
            surface = f"{name}.SaleButton.surface"
            style.element_create(
                surface, "image", images[0],
                ("disabled", images[3]), ("pressed", images[2]),
                ("focus", "active", images[5]),
                ("focus", images[4]), ("active", images[1]),
                border=9, width=24, height=24, padding=(12, 8), sticky="nsew",
            )
            button_style = f"{name}.Sale.TButton"
            style.layout(button_style, [(surface, {"children": [("Button.label", {"sticky": ""})], "sticky": "nsew"})])
            style.configure(button_style, foreground=fg(foreground), font=("Microsoft YaHei UI", 9, "bold"))
            style.map(button_style, foreground=[("disabled", fg("#657283"))])
        field_images = [
            self.button_surface(bg(fill), bg(edge))
            for fill, edge in (
                (PANEL_2, LINE), (PANEL_2, "#9bb0c1"),
                (PANEL_2, INPUT_FOCUS), ("#eef1f4", LINE),
            )
        ]
        images_for_theme["fields"] = field_images
        style.element_create(
            "RoundedField.surface", "image", field_images[0],
            ("disabled", field_images[3]), ("focus", field_images[2]),
            ("hover", field_images[1]), border=9, width=24, height=24, sticky="nsew",
        )
        style.layout("Rounded.TEntry", [
            ("RoundedField.surface", {"sticky": "nsew", "children": [
                ("Entry.padding", {"sticky": "nsew", "children": [
                    ("Entry.textarea", {"sticky": "nsew"}),
                ]}),
            ]}),
        ])
        style.layout("Rounded.TCombobox", [
            ("RoundedField.surface", {"sticky": "nsew", "children": [
                ("Combobox.padding", {"sticky": "nsew", "children": [
                    ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
                    ("Combobox.textarea", {"sticky": "nsew"}),
                ]}),
            ]}),
        ])
        for widget_style in ("Rounded.TEntry", "Rounded.TCombobox"):
            style.configure(
                widget_style, foreground=fg(TEXT), fieldbackground=bg(PANEL_2),
                insertcolor=fg(TEXT), padding=(9, 7),
            )
            style.map(widget_style, foreground=[("disabled", fg(MUTED))])
        style.configure(
            "Rounded.TCombobox",
            fieldbackground=bg(PANEL_2),
            background=bg(PANEL_2),
            foreground=fg(TEXT),
            arrowcolor=fg(TEXT),
            bordercolor=bg(LINE),
            lightcolor=bg(LINE),
            darkcolor=bg(LINE),
            font=("Microsoft YaHei UI", 10),
        )
        style.map(
            "Rounded.TCombobox",
            fieldbackground=[("disabled", bg("#eef1f4")), ("active", bg("#edf3f7")), ("readonly", bg(PANEL_2))],
            background=[("active", bg("#e7eef4"))],
            bordercolor=[("focus", bg(INPUT_FOCUS)), ("active", bg("#9bb0c1"))],
            foreground=[("disabled", fg(MUTED)), ("readonly", fg(TEXT))],
            selectbackground=[("readonly", bg(PANEL_2))],
            selectforeground=[("readonly", fg(TEXT))],
        )
        style.configure(
            "Dark.Treeview",
            background=bg(PANEL_2),
            fieldbackground=bg(PANEL_2),
            foreground=fg(TEXT),
            rowheight=34,
            bordercolor=bg(LINE),
            borderwidth=0,
            font=("Microsoft YaHei UI", 10),
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=bg(SOFT_BLUE),
            foreground=fg(TEXT),
            relief="flat",
            padding=8,
            font=("Microsoft YaHei UI", 9, "bold"),
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", bg("#deebf3"))],
            foreground=[("selected", fg(TEXT))],
        )
        style.configure(
            "Dark.Horizontal.TProgressbar",
            troughcolor=bg(PANEL_2),
            background=fg(GREEN),
            bordercolor=bg(PANEL_2),
            lightcolor=fg(GREEN),
            darkcolor=fg(GREEN),
        )
        style.configure(
            "Vertical.TScrollbar",
            background=bg("#d3dde7"),
            troughcolor=bg(BG),
            bordercolor=bg(BG),
            arrowcolor=fg(MUTED),
            lightcolor=bg("#d3dde7"),
            darkcolor=bg("#d3dde7"),
            arrowsize=13,
        )
        style.map("Vertical.TScrollbar", background=[("active", bg("#a9bed4"))])
        style.configure(
            "Scan.Horizontal.TProgressbar", troughcolor=bg(SOFT_BLUE),
            background=bg(INPUT_FOCUS), bordercolor=bg(SOFT_BLUE),
            lightcolor=bg(INPUT_FOCUS), darkcolor=bg(INPUT_FOCUS), thickness=5,
        )

    def paint_icon(self, button, name, color):
        images = self.theme_images[self.theme_mode]
        fg = self.theme_fg(color)
        disabled_fg = self.theme_fg("#657283") if isinstance(button, ttk.Widget) else self.theme_fg("#9aa8b3")
        key = (name, fg, disabled_fg)
        if key not in images:
            images[key] = (self.line_icon(name, fg), self.line_icon(name, disabled_fg))
        normal, disabled = images[key]
        if isinstance(button, ttk.Widget):
            button.configure(image=(normal, "disabled", disabled), compound="left")
        else:
            button.configure(image=normal, compound="left")

    def line_icon(self, name, color):
        image = tk.PhotoImage(master=self.root, width=24, height=20)
        for line in ICON_LINES[name]:
            for (x0, y0), (x1, y1) in zip(line, line[1:]):
                steps = max(abs(x1 - x0), abs(y1 - y0), 1)
                for step in range(steps + 1):
                    x = round(x0 + (x1 - x0) * step / steps)
                    y = round(y0 + (y1 - y0) * step / steps)
                    image.put(color, to=(x, y + 1, x + 2, y + 3))
        return image

    def button_surface(self, fill, border):
        # ttk tiles the center of a nine-slice image. Keep it large enough for
        # a typical control, while the element's requested size stays 24 x 24.
        width, height = 512, 56
        image = tk.PhotoImage(master=self.root, width=width, height=height)
        image.put(border, to=(0, 6, width, height - 6))
        image.put(fill, to=(1, 6, width - 1, height - 6))
        for y in range(6):
            inset = math.ceil(6 - math.sqrt(36 - (6 - y) ** 2))
            for row in (y, height - y - 1):
                image.put(border, to=(inset, row, width - inset, row + 1))
                if y:
                    image.put(fill, to=(inset + 1, row, width - inset - 1, row + 1))
        return image

    def build_ui(self):
        scroll_shell = tk.Frame(self.root, bg=BG)
        scroll_shell.pack(fill="both", expand=True)
        # Tk can paint a scrolled canvas before yscrollcommand runs. Keep the
        # artwork on a fixed parent and scroll only the form's own viewport.
        self.scene_canvas = tk.Canvas(scroll_shell, bg=BG, highlightthickness=0, bd=0)
        self.scene = MoonScene(self.scene_canvas)
        self.scene.set_theme(self.theme_mode)
        self.canvas = tk.Canvas(self.scene_canvas, bg=BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(
            scroll_shell,
            orient="vertical",
            command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.scene_canvas.pack(side="left", fill="both", expand=True)

        self.scroll_content = tk.Frame(self.canvas, bg=BG)
        outer = tk.Frame(self.scroll_content, bg=BG)
        outer.pack(fill="both", expand=True)
        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.scroll_content,
            anchor="nw",
        )
        self.scroll_content.bind("<Configure>", self.check_form_height)
        # A shorter form can disappear above the viewport without a Configure.
        # Recheck on return too, in case cards collapsed while minimized.
        self.scroll_content.bind("<Unmap>", self.check_form_height)
        self.canvas.bind("<Map>", self.check_form_height)
        self.scene_canvas.bind("<Configure>", self.schedule_scroll_layout)

        header = GradientHeader(outer, self.scene.avatar)
        self.header = header
        header.pack(fill="x", pady=(0, 16))

        header_buttons = header.actions
        self.update_check_button = tk.Button(
            header_buttons,
            text="检查更新",
            command=self.check_for_updates,
            bg=BLUE,
            fg="white",
            activebackground="#345772",
            activeforeground="white",
            disabledforeground=HEADER_MUTED,
            relief="flat",
            cursor="hand2",
            padx=7,
            pady=4,
            font=("Microsoft YaHei UI", 8, "bold"),
        )
        self.update_check_button.pack(side="right")
        self.theme_button = tk.Button(
            header_buttons, text="切换深色", command=self.toggle_theme,
            bg=NAVY, fg=HEADER_MUTED, activebackground=BLUE, activeforeground="white",
            relief="flat", cursor="hand2", padx=7, pady=4,
            font=("Microsoft YaHei UI", 8),
        )
        self.theme_button.pack(side="right", padx=(0, 6))
        self.bind_button_hover(self.theme_button, BLUE)
        self.bind_button_hover(self.update_check_button, "#345772")

        self.update_panel = self.card(outer)
        tk.Frame(
            self.update_panel,
            bg=BLUE,
            width=4,
        ).pack(side="left", fill="y")
        update_text = tk.Frame(self.update_panel, bg=PANEL)
        update_text.pack(side="left", fill="x", expand=True, padx=22, pady=17)
        self.update_title = tk.Label(
            update_text,
            text="",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 13, "bold"),
        )
        self.update_title.pack(anchor="w")
        self.update_hint = tk.Label(
            update_text,
            text="",
            bg=PANEL,
            fg=MUTED,
            justify="left",
            wraplength=620,
            font=("Microsoft YaHei UI", 9),
        )
        self.update_hint.pack(anchor="w", pady=(5, 0))
        self.update_action_button = self.button(
            self.update_panel,
            "下载并安装",
            self.download_and_install_update,
            BLUE,
            "white",
        )
        self.update_action_button.pack(side="right", padx=22, ipadx=8)

        self.connection_panel = self.card(outer)
        tk.Frame(
            self.connection_panel,
            bg=BLUE,
            width=4,
        ).pack(side="left", fill="y")
        login_text = tk.Frame(self.connection_panel, bg=PANEL)
        login_text.pack(side="left", fill="x", expand=True, padx=22, pady=20)
        self.connection_title = tk.Label(
            login_text,
            text="正在连接桌面 Steam",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 14, "bold"),
        )
        self.connection_title.pack(anchor="w")
        self.connection_hint = tk.Label(
            login_text,
            text="请保持桌面 Steam 正在运行并处于登录状态。",
            bg=PANEL,
            fg=MUTED,
            font=("Microsoft YaHei UI", 10),
        )
        self.connection_hint.pack(anchor="w", pady=(7, 0))
        self.reconnect_button = self.button(
            self.connection_panel, "重新检测", self.refresh_status, BLUE, "white"
        )
        self.reconnect_button.pack(side="right", padx=22, ipadx=10)

        self.workspace = tk.Frame(outer, bg=BG)

        setup_shell = RoundedPanel(self.workspace, BG, PANEL, LINE, workspace=True)
        setup_shell.pack(fill="x", pady=(0, 14))
        setup_card = setup_shell.content
        setup_header = tk.Frame(setup_card, bg=PANEL)
        setup_header.grid(
            row=0,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=20,
            pady=(17, 15),
        )
        tk.Label(
            setup_header,
            text="选择商品与出售方式",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 14, "bold"),
        ).pack(side="left")
        self.open_delist_button = self.button(
            setup_header, "市场下架", self.load_delist_listings, SOFT_BLUE, BLUE
        )
        self.open_delist_button.pack(side="right")

        self.field_label(setup_card, "商品种类").grid(
            row=1, column=0, sticky="w", padx=(20, 10)
        )
        self.field_label(setup_card, "搜索商品").grid(
            row=1, column=1, sticky="w"
        )
        self.field_label(setup_card, "匹配方式").grid(
            row=1, column=2, sticky="w", padx=(10, 20)
        )

        self.category_var = tk.StringVar(value=CATEGORY_ALL)
        self.category_box = ttk.Combobox(
            setup_card,
            textvariable=self.category_var,
            values=CATEGORY_VALUES,
            state="readonly",
            width=13,
            style="Rounded.TCombobox",
        )
        self.category_box.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=(20, 10),
            pady=(5, 10),
        )
        self.category_box.bind("<<ComboboxSelected>>", self.on_category_changed)

        self.name_entry = self.entry(setup_card, width=16)
        self.name_entry.grid(
            row=2,
            column=1,
            sticky="ew",
            pady=(5, 10),
        )
        self.name_entry.bind("<Return>", lambda _event: self.scan())
        self.search_placeholder = tk.Label(
            self.name_entry, text="输入名称或关键词", bg=PANEL_2, fg="#788795",
            font=("Microsoft YaHei UI", 9), cursor="xterm",
        )
        self.search_placeholder.bind("<Button-1>", lambda _event: self.name_entry.focus_set())
        for sequence in ("<FocusIn>", "<FocusOut>"):
            self.name_entry.bind(sequence, self.update_search_placeholder, add="+")
        self.search_var = tk.StringVar()
        self.name_entry.configure(textvariable=self.search_var)
        self.search_var.trace_add("write", self.update_search_placeholder)

        self.match_mode = tk.StringVar(value="包含关键词")
        self.mode_box = ttk.Combobox(
            setup_card,
            textvariable=self.match_mode,
            values=("精确匹配", "包含关键词"),
            state="readonly",
            width=13,
            style="Rounded.TCombobox",
        )
        self.mode_box.grid(
            row=2,
            column=2,
            sticky="ew",
            padx=(10, 20),
            pady=(5, 10),
        )

        self.category_help = tk.Label(
            setup_card,
            text="扫描库存中的全部可售商品；此分类无需搜索。",
            bg=PANEL,
            fg=MUTED,
            font=("Microsoft YaHei UI", 9),
            justify="left",
            anchor="w",
        )
        self.category_help.grid(
            row=3,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=20,
            pady=(2, 18),
        )

        sale_modes = tk.Frame(setup_card, bg=PANEL)
        sale_modes.grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=20,
            pady=(0, 20),
        )
        for column in range(2):
            sale_modes.grid_columnconfigure(column, weight=1, uniform="sale_modes")
        self.listing_mode = RoundedPanel(sale_modes, PANEL, LISTING_PANEL, LINE)
        self.instant_mode = RoundedPanel(sale_modes, PANEL, SOFT_AMBER, "#e9e0d6")
        self.listing_mode.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.instant_mode.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        for panel, title, description, color in (
            (self.listing_mode, "上架出售", "自定义价格，或按市场最低价挂单", BLUE),
            (self.instant_mode, "即时出售", "按最高求购价优先成交", AMBER),
        ):
            tk.Label(
                panel.content, text=title, bg=panel.fill, fg=color,
                font=("Microsoft YaHei UI", 12, "bold"),
            ).pack(anchor="w")
            tk.Label(
                panel.content, text=description, bg=panel.fill, fg=MUTED,
                font=("Microsoft YaHei UI", 9),
            ).pack(anchor="w", pady=(4, 13))

        self.scan_button = ttk.Button(
            self.listing_mode.content, text="扫描后自定义价格",
            command=self.scan, style="Listing.Sale.TButton",
        )
        self.scan_button.pack(fill="x")
        self.item_lowest_button = ttk.Button(
            self.listing_mode.content, text="以市场底价上架",
            command=lambda: self.scan("lowest"), style="Lowest.Sale.TButton",
        )
        self.item_lowest_button.pack(fill="x", pady=(7, 0))
        self.item_highest_button = ttk.Button(
            self.instant_mode.content, text="以最高求购价出售",
            command=lambda: self.scan("highest_buy"), style="Highest.Sale.TButton",
        )
        self.item_highest_button.pack(fill="x")
        for panel in (self.listing_mode, self.instant_mode):
            self.bind_sale_card_hover(panel)

        self.scan_status = tk.Frame(setup_card, bg=SOFT_BLUE)
        self.scan_status_label = tk.Label(
            self.scan_status, bg=SOFT_BLUE, fg=BLUE, anchor="w",
            font=("Microsoft YaHei UI", 9),
        )
        self.scan_status_label.pack(fill="x", padx=12, pady=(7, 5))
        self.scan_progress = ttk.Progressbar(
            self.scan_status, mode="indeterminate", style="Scan.Horizontal.TProgressbar",
        )
        self.scan_progress.pack(fill="x", padx=12, pady=(0, 9))
        for column in range(3):
            setup_card.grid_columnconfigure(column, weight=1, uniform="filters")

        self.preview_card = self.card(self.workspace)
        preview_header = tk.Frame(self.preview_card, bg=PANEL)
        preview_header.pack(fill="x", padx=20, pady=(16, 12))
        tk.Label(
            preview_header,
            text="库存与定价",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 14, "bold"),
        ).pack(side="left")
        self.live_inventory_label = tk.Label(
            preview_header,
            text="库存快照",
            bg=SOFT_GREEN,
            fg=GREEN,
            padx=10,
            pady=5,
            font=("Microsoft YaHei UI", 8, "bold"),
        )
        self.live_inventory_label.pack(side="right")

        inventory = tk.Frame(self.preview_card, bg=PANEL)
        inventory.pack(fill="both", expand=True, padx=20)
        self.build_reference_panel(inventory)
        tree_wrap = tk.Frame(inventory, bg=PANEL)
        tree_wrap.pack(side="left", fill="both", expand=True)
        self.items_tree = ttk.Treeview(
            tree_wrap,
            columns=("name", "game", "count", "market_price"),
            show="headings",
            selectmode="browse",
            height=5,
            style="Dark.Treeview",
        )
        self.items_tree.heading("name", text="物品")
        self.items_tree.heading("game", text="游戏")
        self.items_tree.heading("count", text="可上架数量")
        self.items_tree.heading("market_price", text="每件价格")
        # Start small enough to fit the narrowest form; ttk expands these two
        # columns into spare room, keeping the quantity and price visible.
        self.items_tree.column("name", width=134, minwidth=130, anchor="w")
        self.items_tree.column("game", width=90, minwidth=90, anchor="w")
        self.items_tree.column("count", width=86, stretch=False, anchor="center")
        self.items_tree.column("market_price", width=118, stretch=False, anchor="e")
        self.items_tree.tag_configure("even", background=PANEL_2)
        self.items_tree.tag_configure("odd", background=PANEL)
        scrollbar = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.items_tree.yview)
        self.items_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.items_tree.pack(side="left", fill="both", expand=True)
        self.items_tree.bind("<<TreeviewSelect>>", self.select_reference)
        self.reference_detail = tk.Label(
            self.preview_card, bg=PANEL, fg=MUTED, anchor="w", justify="left",
            font=("Microsoft YaHei UI", 9),
        )

        self.preview_summary = tk.Label(
            self.preview_card,
            text="",
            bg=SOFT_BLUE,
            fg=BLUE,
            anchor="w",
            padx=12,
            pady=8,
            font=("Microsoft YaHei UI", 9),
        )
        self.preview_summary.pack(fill="x", padx=20, pady=(10, 13))
        self.preview_warning = tk.Label(
            self.preview_card, bg=SOFT_AMBER, fg=AMBER, justify="left",
            anchor="w", padx=12, pady=6, font=("Microsoft YaHei UI", 9),
        )

        quote_tools = tk.Frame(self.preview_card, bg=PANEL)
        quote_tools.pack(fill="x", padx=20, pady=(0, 8))
        self.expiry_label = tk.Label(quote_tools, bg=PANEL, fg=MUTED, anchor="w")
        self.expiry_label.pack(side="left")
        self.rescan_button = self.button(
            quote_tools, "按原条件重扫", self.rescan, SOFT_BLUE, BLUE
        )
        self.rescan_button.pack(side="right")

        pricing = tk.Frame(self.preview_card, bg=PANEL)
        pricing.pack(fill="x", padx=20)
        pricing.grid_columnconfigure(1, weight=1)
        pricing.grid_columnconfigure(2, weight=1)

        self.quantity_var = tk.StringVar(value="1")
        self.price_var = tk.StringVar()
        self.price_mode = tk.StringVar(value=PRICE_MODE_BUYER)

        self.quantity_label = self.field_label(pricing, "出售数量（可上架 0 件）")
        self.quantity_label.grid(row=0, column=0, sticky="w")
        self.price_label = self.field_label(pricing, "每件价格（Steam 钱包币种）")
        self.price_label.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.field_label(pricing, "价格含义").grid(row=0, column=2, sticky="w", padx=(12, 0))

        self.quantity_spin = tk.Spinbox(
            pricing,
            from_=1,
            to=1,
            textvariable=self.quantity_var,
            bg=PANEL_2,
            fg=TEXT,
            insertbackground=TEXT,
            buttonbackground="#dce5eb",
            relief="flat",
            width=10,
            font=("Segoe UI", 11),
        )
        self.quantity_spin.grid(row=1, column=0, sticky="ew", ipady=8)
        self.quantity_all_button = self.button(
            pricing, "全部", self.select_all_quantity, SOFT_BLUE, BLUE
        )
        self.quantity_all_button.grid(row=2, column=0, sticky="w", pady=(5, 0))
        self.price_entry = self.entry(pricing, self.price_var, width=12)
        self.price_entry.grid(row=1, column=1, sticky="ew", padx=(12, 0))
        self.price_mode_box = ttk.Combobox(
            pricing,
            textvariable=self.price_mode,
            values=(PRICE_MODE_BUYER, PRICE_MODE_RECEIVE),
            state="readonly",
            width=17,
            style="Rounded.TCombobox",
        )
        self.price_mode_box.grid(row=1, column=2, sticky="ew", padx=(12, 0))
        self.price_mode_box.bind("<<ComboboxSelected>>", self.on_price_mode_changed)

        self.quote_label = tk.Label(
            self.preview_card,
            text="输入价格后显示手续费预估",
            bg=PANEL_2,
            fg=MUTED,
            anchor="w",
            padx=12,
            pady=10,
            highlightbackground=LINE,
            highlightthickness=1,
            font=("Microsoft YaHei UI", 9),
        )
        self.quote_label.pack(fill="x", padx=20, pady=(12, 8))

        self.confirm_var = tk.BooleanVar(value=False)
        self.confirm_check = tk.Checkbutton(
            self.preview_card,
            text="我已核对物品、数量和每件价格，确认提交 Steam 市场出售请求",
            variable=self.confirm_var,
            command=self.update_sell_state,
            bg=PANEL,
            fg=TEXT,
            activebackground=PANEL,
            activeforeground=TEXT,
            selectcolor=PANEL_2,
            wraplength=820,
            justify="left",
            font=("Microsoft YaHei UI", 9),
        )
        self.confirm_check.pack(anchor="w", padx=20)
        self.sell_button = self.button(
            self.preview_card, "确认并一键出售", self.sell, RED, "white"
        )
        self.sell_button.pack(fill="x", padx=20, pady=(10, 18))

        self.progress_card = self.card(self.workspace)
        progress_header = tk.Frame(self.progress_card, bg=PANEL)
        progress_header.pack(fill="x", padx=20, pady=(16, 10))
        tk.Label(
            progress_header,
            text="出售进度",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 14, "bold"),
        ).pack(side="left")
        self.progress_numbers = tk.Label(
            progress_header, bg=SOFT_GREEN, fg=GREEN, padx=10, pady=4,
            font=("Segoe UI", 10, "bold"),
        )
        self.progress_numbers.pack(side="right")
        self.progress_text = tk.Label(
            self.progress_card,
            text="准备中…",
            bg=PANEL,
            fg=TEXT,
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        self.progress_text.pack(anchor="w", padx=20)
        self.progress_bar = ttk.Progressbar(
            self.progress_card,
            orient="horizontal",
            mode="determinate",
            style="Dark.Horizontal.TProgressbar",
        )
        self.progress_bar.pack(fill="x", padx=20, pady=8)
        self.result_summary = tk.Label(
            self.progress_card,
            text="",
            bg=PANEL,
            fg=MUTED,
            anchor="w",
            justify="left",
            font=("Microsoft YaHei UI", 9),
        )
        self.result_summary.pack(fill="x", padx=20)
        result_tools = tk.Frame(self.progress_card, bg=PANEL)
        result_tools.pack(fill="x", padx=20, pady=(8, 0))
        self.result_filter = tk.StringVar(value="全部结果")
        result_filter_box = ttk.Combobox(
            result_tools, textvariable=self.result_filter,
            values=("全部结果", "失败及待核实", "待手机或邮箱确认"),
            state="readonly", width=18, style="Rounded.TCombobox",
        )
        result_filter_box.pack(side="left")
        result_filter_box.bind("<<ComboboxSelected>>", lambda _event: self.render_job_results())
        self.copy_results_button = self.button(
            result_tools, "复制结果", self.copy_results, SOFT_BLUE, BLUE
        )
        self.copy_results_button.pack(side="right")
        result_wrap = tk.Frame(self.progress_card, bg=PANEL)
        result_wrap.pack(fill="both", expand=True, padx=20, pady=(8, 16))
        self.result_list = tk.Listbox(
            result_wrap,
            height=5,
            bg=PANEL_2,
            fg=TEXT,
            selectbackground="#d8e8ff",
            selectforeground=TEXT,
            relief="flat",
            highlightbackground=LINE,
            highlightthickness=1,
            font=("Microsoft YaHei UI", 9),
        )
        result_scrollbar = ttk.Scrollbar(
            result_wrap, orient="vertical", command=self.result_list.yview
        )
        self.result_list.configure(yscrollcommand=result_scrollbar.set)
        self.result_list.pack(side="left", fill="both", expand=True)
        result_scrollbar.pack(side="right", fill="y")
        self.scrollable_lists = {tree_wrap: self.items_tree, result_wrap: self.result_list}
        self.build_delist_panel()
        self.icon_buttons = [
            (self.scan_button, "scan", "white"),
            (self.item_lowest_button, "listing", GREEN),
            (self.item_highest_button, "instant", "white"),
            (self.sell_button, "listing", "white"),
            (self.update_check_button, "update", "white"),
            (self.rescan_button, "update", BLUE),
            (self.refresh_delist_button, "update", BLUE),
        ]
        for box in (self.category_box, self.mode_box, self.price_mode_box, result_filter_box):
            box.configure(postcommand=lambda box=box: self.color_combobox_menu(box))
        self.bind_page_wheel(scroll_shell)
        self.on_category_changed()

    def build_delist_panel(self):
        self.delist_card = self.card(self.workspace)
        header = tk.Frame(self.delist_card, bg=PANEL)
        header.pack(fill="x", padx=20, pady=(14, 8))
        tk.Label(
            header, text="市场下架", bg=PANEL, fg=TEXT,
            font=("Microsoft YaHei UI", 14, "bold"),
        ).pack(side="left")
        self.refresh_delist_button = self.button(
            header, "刷新挂单", self.load_delist_listings, SOFT_BLUE, BLUE
        )
        self.refresh_delist_button.pack(side="right")
        form = tk.Frame(self.delist_card, bg=PANEL)
        form.pack(fill="x", padx=20, pady=(0, 8))
        form.grid_columnconfigure(0, weight=1)
        self.field_label(form, "挂单关键词").grid(row=0, column=0, sticky="w")
        self.field_label(form, "下架件数").grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.delist_query = tk.StringVar()
        self.delist_quantity = tk.StringVar(value="1")
        self.delist_query_entry = self.entry(form, self.delist_query)
        self.delist_query_entry.grid(row=1, column=0, sticky="ew")
        self.delist_quantity_entry = self.entry(form, self.delist_quantity, width=10)
        self.delist_quantity_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0))
        self.delist_status = tk.Label(
            self.delist_card, bg=PANEL, fg=MUTED, anchor="w", justify="left",
            font=("Microsoft YaHei UI", 9),
        )
        self.delist_status.pack(fill="x", padx=20)
        for kind in ("listings", "results"):
            wrap = tk.Frame(self.delist_card, bg=PANEL)
            if kind == "listings":
                wrap.pack(fill="x", padx=20, pady=(6, 8))
            else:
                self.delist_result_wrap = wrap
            rows = tk.Listbox(
                wrap, height=5, bg=PANEL_2, fg=TEXT, selectbackground="#d8e8ff",
                selectforeground=TEXT, relief="flat", highlightbackground=LINE,
                highlightthickness=1, font=("Microsoft YaHei UI", 9),
            )
            bar = ttk.Scrollbar(wrap, orient="vertical", command=rows.yview)
            rows.configure(yscrollcommand=bar.set)
            rows.pack(side="left", fill="both", expand=True)
            bar.pack(side="right", fill="y")
            self.scrollable_lists[wrap] = rows
            if kind == "listings":
                self.delist_items = rows
            else:
                self.delist_results = rows
        actions = tk.Frame(self.delist_card, bg=PANEL)
        actions.pack(fill="x", padx=20, pady=(4, 14))
        self.delist_selected_button = self.button(
            actions, "按数量下架", lambda: self.submit_delist("filtered"), BLUE, "white"
        )
        self.delist_selected_button.pack(side="left")
        self.delist_all_button = self.button(
            actions, "一键下架全部", lambda: self.submit_delist("all"), SOFT_BLUE, BLUE
        )
        self.delist_all_button.pack(side="left", padx=(8, 0))
        self.delist_query.trace_add("write", lambda *_args: self.render_delist_listings())
        self.delist_quantity.trace_add("write", lambda *_args: self.update_delist_controls())

    def matching_delist_listings(self):
        def normalized(value):
            return unicodedata.normalize("NFKC", value or "").strip().lower()

        query = normalized(self.delist_query.get())
        return [
            row for row in (self.delist_snapshot or {}).get("listings", [])
            if not query or any(query in normalized(row.get(key))
                               for key in ("name", "market_name", "market_hash_name"))
        ]

    def delist_count(self):
        value = self.delist_quantity.get().strip()
        return int(value) if 0 < len(value) <= 10 and value.isascii() and value.isdigit() else 0

    def update_delist_controls(self):
        blocked = not self.controls_enabled or self.sale_in_progress or self.scan_in_progress or self.delist_busy
        state = "disabled" if blocked else "normal"
        self.open_delist_button.configure(state=state)
        self.refresh_delist_button.configure(state=state)
        self.delist_query_entry.configure(state="disabled" if self.delist_busy else "normal")
        self.delist_quantity_entry.configure(state="disabled" if self.delist_busy else "normal")
        available = sum(row["amount"] for row in self.matching_delist_listings())
        listings = (self.delist_snapshot or {}).get("listings", [])
        self.delist_selected_button.configure(
            state=state if 0 < self.delist_count() <= available else "disabled"
        )
        self.delist_all_button.configure(state=state if listings else "disabled")

    def render_delist_listings(self):
        matching = self.matching_delist_listings()
        self.delist_items.delete(0, "end")
        if matching:
            self.delist_items.insert("end", *(f"{row['name']}  × {row['amount']}" for row in matching))
        if self.delist_snapshot:
            total = sum(row["amount"] for row in self.delist_snapshot["listings"])
            self.delist_status.configure(text=f"匹配 {sum(row['amount'] for row in matching)} 件 · 全部在售 {total} 件")
        self.update_delist_controls()

    def set_delist_busy(self, busy):
        self.delist_busy = busy
        if busy:
            for button in (self.scan_button, self.item_lowest_button, self.item_highest_button, self.rescan_button):
                button.configure(state="disabled")
        else:
            self.reset_scan_buttons()
        self.update_sell_state()
        self.update_delist_controls()

    def load_delist_listings(self):
        if self.open_delist_button.cget("state") == "disabled":
            return
        self.delist_card.pack(fill="x", pady=(0, 14))
        self.reveal_section(self.delist_card)
        self.set_delist_busy(True)
        self.delist_snapshot = None
        self.render_delist_listings()
        self.delist_status.configure(text="正在读取在售挂单…")

        def received(snapshot):
            self.delist_snapshot = snapshot
            self.render_delist_listings()
            self.set_delist_busy(False)

        def failed(error):
            self.delist_status.configure(text=f"读取挂单失败：{error}")
            self.set_delist_busy(False)

        self.run_async(lambda: self.api("/api/market/listings", "POST", timeout=90), received, failed)

    def submit_delist(self, scope):
        button = self.delist_all_button if scope == "all" else self.delist_selected_button
        if button.cget("state") == "disabled":
            return
        query = self.delist_query.get().strip()
        if scope == "all":
            quantity = sum(row["amount"] for row in self.delist_snapshot["listings"])
            target = "全部在售挂单，不受关键词影响"
        else:
            quantity = self.delist_count()
            target = f"关键词「{query}」匹配的挂单" if query else "当前列表中的挂单"
        if not messagebox.askyesno(
            "确认下架", f"确认下架 {quantity} 件物品吗？\n范围：{target}\n下架按整条挂单执行。",
            icon="warning", parent=self.root,
        ):
            return
        payload = {"snapshotId": self.delist_snapshot["id"], "scope": scope, "query": query, "quantity": quantity}
        self.set_delist_busy(True)
        self.delist_result_wrap.pack_forget()
        self.delist_status.configure(text="正在创建下架任务…")

        def accepted(job):
            self.delist_snapshot = None
            self.preview = None
            self.confirm_var.set(False)
            self.live_inventory_label.configure(text="库存已变动，请重新扫描")
            self.quantity_all_button.configure(state="disabled")
            self.refresh_expiry()
            self.schedule_quote()
            self.poll_delist_job(job["id"])

        def failed(error):
            self.delist_status.configure(text=str(error))
            self.set_delist_busy(False)

        self.run_async(lambda: self.api("/api/delist", "POST", payload), accepted, failed)

    def poll_delist_job(self, job_id):
        if self.closing or not self.delist_busy:
            return

        def received(job):
            if job["state"] != "finished":
                self.delist_status.configure(text=f"{job['statusText']} · {job['completed']} / {job['total']} 件")
                self.root.after(900, lambda: self.poll_delist_job(job_id))
                return
            self.delist_snapshot = job.get("snapshot")
            self.render_delist_listings()
            summary = (
                f"已下架 {job['succeeded']} 件 · 失败 {job['failed']} 件 · "
                f"待核实 {job['uncertain']} 件 · 跳过 {job['skipped']} 件"
            )
            if self.delist_snapshot:
                remaining = sum(row["amount"] for row in self.delist_snapshot["listings"])
                summary += f" · 剩余在售 {remaining} 件"
            else:
                summary += " · 请刷新挂单"
            error = job.get("fatalError") or job.get("refreshError")
            self.delist_status.configure(text=f"{summary} · {error}" if error else summary)
            self.delist_results.delete(0, "end")
            if job["results"]:
                self.delist_results.insert("end", *(
                    f"{row['name']}  × {row['amount']}  ·  {row['message']}" for row in job["results"]
                ))
                self.delist_result_wrap.pack(fill="x", padx=20, pady=(0, 14))
            self.set_delist_busy(False)

        def failed(error):
            if getattr(error, "status", None) == 404:
                self.render_delist_listings()
                self.delist_status.configure(text="任务记录不可用，请刷新挂单并核对 Steam 市场")
                self.set_delist_busy(False)
                return
            self.delist_status.configure(text="暂时无法读取进度，正在重试…")
            self.root.after(1500, lambda: self.poll_delist_job(job_id))

        self.run_async(lambda: self.api(f"/api/jobs/{job_id}", timeout=10), received, failed)

    @staticmethod
    def card(parent):
        return tk.Frame(
            parent,
            bg=PANEL,
            highlightbackground=LINE,
            highlightthickness=1,
            bd=0,
        )

    def build_reference_panel(self, parent):
        panel = self.reference_panel = tk.Frame(parent, bg=LISTING_PANEL, width=184,
                                               highlightbackground=LINE, highlightthickness=1)
        panel.pack_propagate(False)

        def label(text, color, bold=False):
            widget = tk.Label(panel, text=text, bg=LISTING_PANEL, fg=color, anchor="w",
                              font=("Microsoft YaHei UI", 9, "bold" if bold else "normal"))
            widget.pack(fill="x", padx=10, expand=True)
            return widget

        def price_row(title, color):
            line = tk.Frame(panel, bg=LISTING_PANEL)
            line.pack(fill="x", padx=10, expand=True)
            tk.Label(line, text=title, bg=LISTING_PANEL, fg=TEXT,
                     font=("Microsoft YaHei UI", 9)).pack(side="left")
            value = tk.Label(line, bg=LISTING_PANEL, fg=color, font=("Microsoft YaHei UI", 9, "bold"))
            value.pack(side="right")
            return value

        self.reference_name = label("", TEXT, True)
        label("每件 · 买家支付价", MUTED)
        self.reference_lowest = price_row("市场底价", GREEN)
        self.reference_highest = price_row("最高求购价", AMBER)
        self.reference_time = label("", MUTED)
        self.reference_refresh = self.button(panel, "刷新行情", lambda: self.select_reference(refresh=True),
                                             SOFT_BLUE, BLUE)
        self.reference_refresh.configure(pady=4, padx=6, font=("Microsoft YaHei UI", 9))
        self.reference_refresh.pack(fill="x", padx=10, pady=(0, 6))

    def check_form_height(self, event):
        # Moving the form while scrolling doesn't change the scroll range.
        if event.type == tk.EventType.Configure:
            height = event.height
        else:
            if not self.canvas.winfo_ismapped():
                return
            bounds = self.canvas.bbox(self.canvas_window)
            if not bounds:
                return
            height = bounds[3]
        if not self.scroll_region or self.scroll_region[3] != height:
            self.schedule_scroll_layout()

    def schedule_scroll_layout(self, _event=None):
        if not self.closing and self.scroll_layout_callback is None:
            self.scroll_layout_callback = self.root.after_idle(self.update_scroll_region)

    def update_scroll_region(self):
        self.scroll_layout_callback = None
        width, height = self.scene_canvas.winfo_width(), self.scene_canvas.winfo_height()
        if min(width, height) < 2 or not self.scene_canvas.winfo_ismapped():
            return
        if self.viewport_size != (width, height):
            self.viewport_size = (width, height)
            art_space = self.scene.resize(width, height)
            self.header.show_avatar(not art_space)
            self.resize_scroll_content(width - art_space, with_portrait=bool(art_space))
        # Let the embedded frame follow its natural height. Forcing a height here
        # prevents the canvas from seeing some changes as cards appear or disappear.
        bounds = self.canvas.bbox(self.canvas_window)
        if bounds:
            # Clip to the form, leaving the sky and ridges visible around it.
            visible_height = min(bounds[3], max(1, height - 40))
            form_bounds = (self.content_left, self.content_width, visible_height)
            if form_bounds != self.form_bounds:
                self.canvas.place(x=self.content_left, y=20, width=self.content_width, height=visible_height)
                self.form_bounds = form_bounds
            region = (0, 0, self.content_width, bounds[3])
            if region != self.scroll_region:
                self.canvas.configure(scrollregion=region)
                self.scroll_region = region

    def resize_scroll_content(self, width, *, with_portrait=False):
        content_width = max(1, min(CONTENT_WIDTH, width - 40))
        if with_portrait:
            # Absorb small width changes in the margins rather than reflowing every control.
            for size in (CONTENT_WIDTH, 910, 790, MIN_ART_FORM_WIDTH):
                if size <= content_width:
                    content_width = size
                    break
        self.content_left = (width - content_width) // 2
        if content_width == self.content_width:
            return
        was_stacked = self.content_width is not None and self.content_width < 640
        self.content_width = content_width
        self.canvas.itemconfigure(self.canvas_window, width=content_width)
        wrap_width = max(200, content_width - 72)
        for label in (
            self.category_help, self.quote_label, self.result_summary,
            self.confirm_check, self.preview_warning, self.delist_status, self.reference_detail
        ):
            label.configure(wraplength=wrap_width)
        self.update_hint.configure(wraplength=max(200, wrap_width - 150))
        self.connection_hint.configure(wraplength=max(200, wrap_width - 150))
        stacked = content_width < 640
        if stacked == was_stacked:
            return
        if stacked:
            self.listing_mode.grid_configure(columnspan=2, padx=0)
            self.instant_mode.grid_configure(row=1, column=0, columnspan=2, padx=0, pady=(8, 0))
        else:
            self.listing_mode.grid_configure(columnspan=1, padx=(0, 6))
            self.instant_mode.grid_configure(row=0, column=1, columnspan=1, padx=(6, 0), pady=0)

    def bind_sale_card_hover(self, panel):
        def entered(_event):
            panel.set_hovered(self.theme_mode == "dark")

        def left(_event):
            x, y = self.root.winfo_pointerxy()
            left, top = panel.winfo_rootx(), panel.winfo_rooty()
            if not (left <= x < left + panel.winfo_width() and top <= y < top + panel.winfo_height()):
                panel.set_hovered(False)

        def bind_tree(widget):
            widget.bind("<Enter>", entered, add="+")
            widget.bind("<Leave>", left, add="+")
            for child in widget.winfo_children():
                bind_tree(child)

        bind_tree(panel)

    def bind_page_wheel(self, scroll_shell):
        tag = "SteamQuickSellPageWheel"
        self.root.bind_class(tag, "<MouseWheel>", self.on_mouse_wheel)

        def add_tag(widget):
            widget.bindtags((tag, *widget.bindtags()))
            for child in widget.winfo_children():
                add_tag(child)

        add_tag(scroll_shell)
        self.root.bindtags((tag, *self.root.bindtags()))

    def on_mouse_wheel(self, event):
        if not event.delta:
            return "break"

        try:
            widget = self.root.winfo_containing(event.x_root, event.y_root)
        except KeyError:
            # Tk creates the combobox dropdown outside tkinter's widget registry.
            return None
        if widget is None:
            return None
        target = None
        while widget is not None:
            target = self.scrollable_lists.get(widget)
            if target is not None:
                break
            widget = widget.master

        if target is not self.wheel_target or self.wheel_remainder * event.delta < 0:
            self.wheel_remainder = 0
        self.wheel_target = target
        delta = self.wheel_remainder + event.delta
        steps, remainder = divmod(abs(delta), 120)
        self.wheel_remainder = remainder if delta > 0 else -remainder
        direction = -1 if delta > 0 else 1

        for _ in range(steps):
            first, last = target.yview() if target is not None else (0, 1)
            if (direction < 0 and first > 0) or (direction > 0 and last < 1):
                target.yview_scroll(direction, "units")
            else:
                offset = self.canvas.canvasy(0) + direction * 52
                self.scroll_page_to(offset)

        return "break"

    def reveal_section(self, section):
        self.root.update_idletasks()
        if not section.winfo_ismapped():
            return
        top = section.winfo_rooty() - self.scroll_content.winfo_rooty()
        current_top = self.canvas.canvasy(0)
        if current_top <= top and top + 42 <= current_top + self.canvas.winfo_height():
            return
        self.scroll_page_to(top - 12)

    def scroll_page_to(self, offset):
        _, _, _, height = self.canvas.bbox(self.canvas_window)
        height = max(height, self.canvas.winfo_height())
        maximum = height - self.canvas.winfo_height()
        self.canvas.yview_moveto(min(maximum, max(0, offset)) / height)

    def bind_button_hover(self, button, hover):
        button._hover_base = None

        def enter(_event):
            if button.cget("state") == "normal":
                button._hover_base = button.cget("bg")
                button.configure(bg=self.theme_bg(hover))

        def leave(_event):
            if button._hover_base is not None:
                if button.cget("bg") == self.theme_bg(hover):
                    button.configure(bg=button._hover_base)
                button._hover_base = None

        button.bind("<Enter>", enter, add="+")
        button.bind("<Leave>", leave, add="+")

    def button(self, parent, text, command, background, foreground):
        hover = BUTTON_HOVER.get(background, "#edf2f5")
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=background,
            fg=foreground,
            activebackground=hover,
            activeforeground=foreground,
            disabledforeground="#9aa8b3",
            relief="flat",
            cursor="hand2",
            borderwidth=0,
            highlightbackground=parent.cget("bg"),
            highlightcolor=BLUE,
            highlightthickness=1,
            padx=16,
            pady=10,
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        self.bind_button_hover(button, hover)
        return button

    @staticmethod
    def entry(parent, variable=None, width=20):
        return ttk.Entry(
            parent,
            textvariable=variable,
            width=width,
            style="Rounded.TEntry",
            font=("Microsoft YaHei UI", 10),
        )

    @staticmethod
    def field_label(parent, text):
        return tk.Label(
            parent,
            text=text,
            bg=PANEL,
            fg=MUTED,
            font=("Microsoft YaHei UI", 9),
        )

    def check_for_updates(self, silent=False):
        if self.update_checking or self.update_downloading:
            return
        self.update_checking = True
        self.update_check_button.configure(text="检查中…", state="disabled")
        api_url = os.environ.get(
            "STEAM_QUICK_SELL_UPDATE_API_URL",
            LATEST_RELEASE_API,
        )

        def checked(update):
            self.update_checking = False
            self.update_check_button.configure(state="normal")
            self.update_info = update
            if update.get("is_newer"):
                self.show_update_available(update)
                self.update_check_button.configure(text="发现新版本")
            else:
                self.update_panel.pack_forget()
                self.update_check_button.configure(text="已是最新版")
                self.root.after(2600, self.restore_update_check_text)

        def failed(error):
            self.update_checking = False
            self.update_check_button.configure(text="检查更新", state="normal")
            if not silent:
                messagebox.showwarning("检查更新失败", str(error))

        self.run_async(
            lambda: select_release_update(
                fetch_latest_release(api_url=api_url),
                APP_VERSION,
            ),
            checked,
            failed,
        )

    def restore_update_check_text(self):
        if (
            not self.update_checking
            and not self.update_downloading
            and not (self.update_info or {}).get("is_newer")
        ):
            self.update_check_button.configure(text="检查更新")

    def show_update_available(self, update):
        version = update.get("version", "")
        notes = " ".join(str(update.get("notes") or "").split())
        if len(notes) > 210:
            notes = notes[:207].rstrip() + "…"
        installable = bool(
            update.get("zip_url")
            and (update.get("sha256") or update.get("checksum_url"))
        )
        self.update_title.configure(text=f"发现新版本 v{version}")
        if installable:
            detail = notes or "新版已经可以下载，安装前会自动校验文件完整性。"
            self.update_hint.configure(
                text=f"{detail}\n更新期间程序会自动关闭，完成后重新启动。",
            )
            self.update_action_button.configure(
                text="下载并安装",
                command=self.download_and_install_update,
                state="normal",
                bg=self.theme_bg(BLUE),
                fg="white",
            )
        else:
            self.update_hint.configure(
                text=(
                    (notes + "\n" if notes else "")
                    + "此 Release 没有可校验的自动更新包，请从发布页面手动下载。"
                ),
            )
            self.update_action_button.configure(
                text="查看发布页面",
                command=self.open_release_page,
                state="normal",
                bg=self.theme_bg(PANEL_2),
                fg=self.theme_fg(BLUE),
            )
        self.paint_icon(self.update_action_button, "update", "white" if installable else BLUE)
        self.update_panel.pack(
            fill="x",
            pady=(0, 12),
            after=self.header,
        )

    def open_release_page(self):
        url = str((self.update_info or {}).get("html_url") or "").strip()
        if not url.startswith(
            "https://github.com/kristong769-maker/efficient_sell/releases/"
        ):
            url = "https://github.com/kristong769-maker/efficient_sell/releases"
        webbrowser.open(url)

    def download_and_install_update(self):
        update = self.update_info or {}
        if self.update_downloading:
            return
        if self.sale_in_progress or self.delist_busy:
            messagebox.showwarning(
                "暂时不能更新",
                "请等待当前上架任务和库存刷新完成后再更新。",
            )
            return
        if not (
            update.get("zip_url")
            and (update.get("sha256") or update.get("checksum_url"))
        ):
            self.open_release_page()
            return
        version = str(update.get("version") or "")
        if not messagebox.askyesno(
            "安装程序更新",
            f"确认下载并安装 v{version} 吗？\n\n"
            "下载完成后程序会自动关闭、替换文件并重新启动。"
            "\nSteam 登录状态和本地日志不会被删除。",
        ):
            return

        self.update_downloading = True
        self.set_controls_enabled(False)
        self.update_check_button.configure(text="正在下载…", state="disabled")
        self.update_action_button.configure(text="正在下载更新包…", state="disabled")

        def downloaded(result):
            self.update_action_button.configure(text="正在启动更新器…")
            try:
                self.launch_updater(result)
            except Exception as error:
                download_failed(error)

        def download_failed(error):
            self.update_downloading = False
            self.update_check_button.configure(text="发现新版本", state="normal")
            self.update_action_button.configure(
                text="重试下载",
                state="normal",
                command=self.download_and_install_update,
            )
            if self.workspace.winfo_ismapped():
                self.set_controls_enabled(True)
                self.update_sell_state()
            messagebox.showerror("更新下载失败", str(error))

        self.run_async(
            lambda: self.download_update_package(update),
            downloaded,
            download_failed,
        )

    @staticmethod
    def download_update_package(update):
        zip_name = Path(str(update.get("zip_name") or "")).name
        if not zip_name or zip_name != str(update.get("zip_name") or ""):
            raise UpdateError("更新包文件名无效")
        expected = str(update.get("sha256") or "").lower()
        if not expected:
            checksum_text = download_text(update.get("checksum_url"))
            expected = parse_sha256_file(checksum_text, zip_name)
        update_dir = DATA_DIR / "updates"
        package_path = update_dir / zip_name
        download_file(update.get("zip_url"), package_path)
        actual = sha256_file(package_path)
        if actual != expected:
            package_path.unlink(missing_ok=True)
            raise UpdateError("更新包完整性校验失败，文件已删除")
        return {
            "package": package_path,
            "sha256": actual,
            "version": str(update.get("version") or ""),
        }

    def launch_updater(self, result):
        updater_path = ROOT / "updater.py"
        if not updater_path.exists():
            raise UpdateError("程序目录缺少 updater.py")
        python_executable = Path(sys.executable)
        if python_executable.name.lower() == "python.exe":
            pythonw = python_executable.with_name("pythonw.exe")
            if pythonw.exists():
                python_executable = pythonw
        command = [
            str(python_executable),
            str(updater_path),
            "--package",
            str(result["package"]),
            "--sha256",
            result["sha256"],
            "--version",
            result["version"],
            "--app-dir",
            str(ROOT),
            "--wait-pid",
            str(os.getpid()),
        ]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
        self.root.after(150, self.close)

    def show_previous_update_result(self):
        result_path = DATA_DIR / "update-result.json"
        if not result_path.exists():
            return
        try:
            result = json.loads(result_path.read_text(encoding="utf-8-sig"))
            result_path.unlink()
        except (OSError, json.JSONDecodeError):
            return
        if result.get("success"):
            messagebox.showinfo(
                "更新完成",
                f"程序已成功更新到 v{result.get('version', APP_VERSION)}。",
            )
        else:
            messagebox.showerror(
                "更新失败",
                str(result.get("message") or "更新器没有完成文件替换，已尝试恢复旧版本。"),
            )

    def start_backend(self):
        node = shutil.which("node.exe") or shutil.which("node")
        if not node:
            raise ApiError("未找到 Node.js，请先安装 Node.js 20 或更高版本")
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.backend_log = open(DATA_DIR / "backend.log", "ab", buffering=0)
        env = os.environ.copy()
        env.update(
            {
                "STEAM_QUICK_SELL_NATIVE": "1",
                "STEAM_QUICK_SELL_STEAM_CLIENT": "1",
                "STEAM_QUICK_SELL_PORT": str(self.port),
                "STEAM_QUICK_SELL_APP_TOKEN": self.token,
            }
        )
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.backend = subprocess.Popen(
            [node, "--experimental-websocket", str(ROOT / "src" / "main.js")],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=self.backend_log,
            stderr=self.backend_log,
            creationflags=flags,
        )
        deadline = time.time() + 25
        while time.time() < deadline:
            if self.backend.poll() is not None:
                raise ApiError("后台启动失败，请查看 .data/backend.log")
            try:
                self.api("/api/bootstrap")
                return
            except Exception:
                time.sleep(0.35)
        raise ApiError("后台启动超时，请查看 .data/backend.log")

    def api(self, path, method="GET", payload=None, timeout=70):
        data = None
        headers = {"Content-Type": "application/json"}
        if method != "GET":
            data = json.dumps(payload or {}).encode("utf-8")
            headers["Origin"] = self.base_url
            headers["X-App-Token"] = self.token
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            try:
                body = json.loads(error.read().decode("utf-8"))
                message = body.get("error") or str(error)
            except Exception:
                message = str(error)
            raise ApiError(message, status=error.code) from error
        except urllib.error.URLError as error:
            raise ApiError(f"无法连接本地后台：{error.reason}") from error

    def run_async(self, work, success=None, failure=None):
        def target():
            try:
                result = work()
                if success:
                    self.safe_after(lambda: success(result))
            except Exception as error:
                callback = failure or self.show_error
                self.safe_after(lambda error=error: callback(error))

        threading.Thread(target=target, daemon=True).start()

    def safe_after(self, callback):
        try:
            self.root.after(0, callback)
        except tk.TclError:
            pass

    def backend_ready(self, _result):
        self.refresh_status(manual=False)

    def backend_failed(self, error):
        self.header.set_status("● 启动失败", "#ffadba")
        messagebox.showerror("启动失败", str(error))

    def schedule_status_check(self):
        if not self.closing:
            self.status_after = self.root.after(
                12_000 if self.controls_enabled and not self.status_misses else 3_000,
                lambda: self.refresh_status(manual=False),
            )

    def status_check_paused(self):
        return self.scan_in_progress or self.sale_in_progress or self.delist_busy or self.update_downloading

    def refresh_status(self, manual=True):
        if self.status_after is not None:
            self.root.after_cancel(self.status_after)
            self.status_after = None
        if self.closing or self.status_busy:
            return
        if self.status_check_paused():
            self.schedule_status_check()
            return
        self.status_busy = True
        if manual or (not self.connection_panel.winfo_manager() and not self.controls_enabled):
            self.header.set_status("● 正在检查登录状态…", "#e5bc96")
            self.reconnect_button.configure(state="disabled", text="检测中…")
        self.run_async(
            lambda: self.api("/api/status", timeout=12),
            self.finish_status_check,
            lambda error: self.finish_status_check({"state": "client_unavailable", "hint": str(error)}),
        )

    def finish_status_check(self, status):
        self.status_busy = False
        if self.closing:
            return
        self.reconnect_button.configure(state="normal", text="重新检测")
        if not self.status_check_paused():
            self.status_misses = self.status_misses + 1 if status.get("state") == "client_unavailable" else 0
            if not (self.controls_enabled and self.status_misses == 1):
                self.apply_status(status)
        self.schedule_status_check()

    def apply_status(self, status):
        account = status.get("account") if status.get("loggedIn") else None
        if self.steam_account is not None and account != self.steam_account:
            self.preview = None
            self.delist_snapshot = None
            self.confirm_var.set(False)
            self.preview_card.pack_forget()
            self.delist_card.pack_forget()
            self.refresh_expiry()
            self.schedule_quote()
        self.steam_account = account
        if status.get("loggedIn"):
            self.header.set_status("● Steam 已连接", "#a7cabb")
            if status.get("currency") != self.currency:
                self.show_wallet_currency(status.get("currency"))
            if not self.controls_enabled:
                self.connection_panel.pack_forget()
                self.workspace.pack(fill="both", expand=True)
                self.set_controls_enabled(True)
                self.update_sell_state()
        else:
            label, color = {
                "awaiting_login": ("等待 Steam 登录", "#e5bc96"),
                "awaiting_community": ("等待 Steam 社区会话", "#e5bc96"),
                "client_unavailable": ("Steam 本地连接不可用", "#e5bc96"),
                "steam_stopped": ("未检测到 Steam", "#ffadba"),
            }.get(status.get("state"), ("未连接 Steam 客户端", "#ffadba"))
            self.header.set_status(f"● {label}", color)
            self.connection_title.configure(text=label)
            self.connection_hint.configure(
                text=status.get("hint") or "请保持桌面 Steam 正在运行并处于登录状态。"
            )
            if self.controls_enabled:
                self.set_controls_enabled(False)
                self.workspace.pack_forget()
            if not self.connection_panel.winfo_manager():
                self.connection_panel.pack(fill="x")

    def show_wallet_currency(self, currency):
        self.currency = currency
        code = (currency or {}).get("code", "Steam 钱包币种")
        self.price_label.configure(text=f"每件价格（{code}）")

    def set_controls_enabled(self, enabled):
        self.controls_enabled = enabled
        state = "normal" if enabled else "disabled"
        self.category_box.configure(state="readonly" if enabled else "disabled")
        for control in (
            self.scan_button,
            self.item_lowest_button,
            self.item_highest_button,
        ):
            control.configure(state=state)
        self.on_category_changed()
        if not enabled:
            self.sell_button.configure(state="disabled")
        self.rescan_button.configure(state=state if self.last_scan_payload else "disabled")
        self.update_delist_controls()

    def on_category_changed(self, _event=None):
        category_label = self.category_var.get()
        searchable = category_label != CATEGORY_ALL
        entry_state = (
            "normal"
            if self.controls_enabled and searchable
            else "disabled"
        )
        mode_state = (
            "readonly"
            if self.controls_enabled and searchable
            else "disabled"
        )
        self.name_entry.configure(state=entry_state)
        self.mode_box.configure(state=mode_state)
        if _event is not None:
            self.match_mode.set("精确匹配" if category_label == CATEGORY_SPECIFIC else "包含关键词")
        help_text = {
            CATEGORY_ALL: "扫描库存中的全部可售商品；此分类无需搜索。",
            CATEGORY_CASES: "仅识别 CS2 武器箱；可留空扫描全部，或输入关键词缩小范围。",
            CATEGORY_KEYS: "识别库存中的可售钥匙；可留空扫描全部，或输入关键词缩小范围。",
            CATEGORY_CARDS: "识别全部可售集换式卡牌；可按卡牌名关键词搜索。",
            CATEGORY_SPECIFIC: "请输入商品名称；建议使用精确匹配，避免误售相似商品。",
        }.get(category_label, "")
        self.category_help.configure(text=help_text)
        self.update_search_placeholder()

    def update_search_placeholder(self, *_args):
        disabled = self.name_entry.cget("state") == "disabled"
        if self.search_var.get() or self.root.tk.call("focus") == str(self.name_entry):
            self.search_placeholder.place_forget()
            return
        unavailable = self.category_var.get() == CATEGORY_ALL
        self.search_placeholder.configure(
            text="此分类无需搜索" if unavailable else "输入名称或关键词",
            bg=self.theme_bg("#eef1f4" if disabled else PANEL_2),
            fg=self.theme_fg("#87939e" if disabled else "#788795"),
            cursor="arrow" if disabled else "xterm",
        )
        self.search_placeholder.place(x=8, rely=0.5, anchor="w")

    def set_scan_indicator(self, message=None):
        if message is not None:
            self.scan_status_label.configure(text=message)
            self.scan_status.grid(row=5, column=0, columnspan=3, sticky="ew", padx=20, pady=(0, 18))
            self.scan_progress.start(18)
        else:
            self.scan_progress.stop()
            self.scan_status.grid_remove()

    def rescan(self):
        if self.last_scan_payload:
            self.scan(payload=dict(self.last_scan_payload))

    def scan(self, market_price_mode=None, *, payload=None):
        if self.sale_in_progress or self.scan_in_progress or self.delist_busy or not self.controls_enabled:
            return
        category_label = self.category_var.get()
        category = CATEGORY_KEYS_BY_LABEL.get(category_label, "all")
        name = self.name_entry.get().strip()
        if payload is None and category == "specific" and not name:
            messagebox.showinfo("请输入名称", "请先输入要出售的物品名称")
            self.name_entry.focus_set()
            return
        self.scan_in_progress = True
        self.update_delist_controls()
        self.preview = None
        self.confirm_var.set(False)
        self.schedule_quote()
        self.refresh_expiry()
        self.live_inventory_label.configure(
            text="正在更新库存…", bg=self.theme_bg(SOFT_BLUE), fg=self.theme_fg(BLUE)
        )
        self.preview_warning.pack_forget()
        self.quantity_all_button.configure(state="disabled")
        if payload is not None:
            self.category_var.set(next(
                (label for label, key in CATEGORY_KEYS_BY_LABEL.items() if key == payload["category"]),
                CATEGORY_ALL,
            ))
            self.on_category_changed()
            self.name_entry.configure(state="normal")
            self.name_entry.delete(0, "end")
            self.name_entry.insert(0, payload["name"])
            self.match_mode.set("包含关键词" if payload["mode"] == "contains" else "精确匹配")
        for control in (
            self.category_box,
            self.name_entry,
            self.mode_box,
            self.scan_button,
            self.item_lowest_button,
            self.item_highest_button,
            self.rescan_button,
        ):
            control.configure(state="disabled")
        if payload is None:
            payload = {
                "category": category,
                "name": "" if category == "all" else name,
                "mode": "contains" if self.match_mode.get() == "包含关键词" else "exact",
            }
            if market_price_mode:
                payload["marketPriceMode"] = market_price_mode
        self.last_scan_payload = dict(payload)
        market_price_mode = payload.get("marketPriceMode")
        self.update_search_placeholder()
        self.set_scan_indicator({
            "highest_buy": "正在扫描库存并读取最高求购价…",
            "lowest": "正在扫描库存并读取市场底价…",
        }.get(market_price_mode, "正在扫描可售库存…"))
        self.run_async(
            lambda: self.api(
                "/api/preview",
                "POST",
                payload,
                timeout=360 if market_price_mode else 240,
            ),
            self.render_preview,
            self.scan_failed,
        )

    def reset_scan_buttons(self):
        self.scan_in_progress = False
        self.set_scan_indicator()
        state = "normal" if self.controls_enabled else "disabled"
        self.category_box.configure(
            state="readonly" if self.controls_enabled else "disabled"
        )
        self.scan_button.configure(state=state, text="扫描后自定义价格")
        self.item_lowest_button.configure(
            state=state,
            text="以市场底价上架",
        )
        self.item_highest_button.configure(
            state=state,
            text="以最高求购价出售",
        )
        self.rescan_button.configure(state=state)
        self.on_category_changed()
        self.update_delist_controls()

    def scan_failed(self, error):
        self.reset_scan_buttons()
        self.live_inventory_label.configure(
            text="扫描失败 · 请重新扫描", bg=self.theme_bg(SOFT_AMBER), fg=self.theme_fg(AMBER)
        )
        self.show_error(error)

    def clear_reference(self):
        if self.reference_after is not None:
            self.root.after_cancel(self.reference_after)
            self.reference_after = None
        self.reference_revision += 1
        self.reference_index = None
        self.reference_panel.pack_forget()
        self.reference_detail.pack_forget()

    def select_reference(self, _event=None, *, refresh=False):
        preview = self.preview
        selection = self.items_tree.selection()
        if not preview or preview.get("marketPriceMode") or not selection or self.quote_expired():
            return
        index = self.items_tree.index(selection[0])
        if not refresh and self.reference_index == index:
            return
        self.reference_index = index
        self.reference_revision += 1
        revision = self.reference_revision
        if self.reference_after is not None:
            self.root.after_cancel(self.reference_after)
        group = preview["groups"][index]
        self.reference_name.configure(text=f"参考行情  ·  {index + 1} / {len(preview['groups'])}")
        self.reference_detail.configure(text=f"查看行情：{group['name']} · {group.get('appName', '')}")
        self.reference_detail.pack(fill="x", padx=20, pady=(4, 0), before=self.preview_summary)
        self.reference_lowest.configure(text="—")
        self.reference_highest.configure(text="—")
        self.reference_time.configure(text="正在读取行情…")
        self.reference_refresh.configure(state="disabled")
        payload = {"previewId": preview["previewId"], "groupIndex": index, "refresh": refresh}

        def show(result, error=None):
            if self.preview is not preview or revision != self.reference_revision or self.quote_expired():
                return
            if result.get("currency"):
                self.show_wallet_currency(result["currency"])
            self.reference_lowest.configure(text=result.get("lowest") or "读取失败")
            self.reference_highest.configure(text=result.get("highest") or "读取失败")
            if error is not None:
                status = "钱包配置读取失败" if "钱包" in str(error) else "行情请求失败"
                reason = str(error) if isinstance(error, ApiError) else "连接超时，请稍后刷新"
                self.reference_detail.configure(text=f"{group['name']} · {reason}")
            elif not result.get("lowest") and not result.get("highest"):
                status = "行情暂不可用"
            else:
                status = time.strftime("%H:%M:%S 更新", time.localtime(result["asOf"] / 1000))
            self.reference_time.configure(text=status)
            self.reference_refresh.configure(state="normal")

        def load():
            self.reference_after = None
            self.run_async(
                lambda: self.api("/api/market/reference", "POST", payload, timeout=20),
                show, lambda error: show({}, error),
            )

        self.reference_after = self.root.after(0 if refresh else 180, load)

    def render_preview(self, preview, refreshed=False):
        self.reset_scan_buttons()
        self.clear_reference()
        self.preview = preview
        if preview.get("currency"):
            self.show_wallet_currency(preview["currency"])
        expires_at = preview.get("expiresAt")
        server_time = preview.get("serverTime") or time.time() * 1000
        self.preview_deadline = (
            time.monotonic() + (expires_at - server_time) / 1000
            if expires_at is not None else None
        )
        self.refresh_expiry()
        market_price_mode = preview.get("marketPriceMode")
        reference = not market_price_mode and bool(preview.get("groups")) and not self.quote_expired()
        self.items_tree.configure(displaycolumns=("name", "game", "count") if reference else "#all")
        self.items_tree.heading(
            "market_price",
            text=(
                "最高求购价"
                if market_price_mode == "highest_buy"
                else "市场最低在售价"
                if market_price_mode == "lowest"
                else "每件价格"
            ),
        )
        self.items_tree.delete(*self.items_tree.get_children())
        for index, group in enumerate(preview.get("groups", [])):
            self.items_tree.insert(
                "",
                "end",
                tags=("even" if index % 2 == 0 else "odd",),
                values=(
                    group.get("name", ""),
                    group.get("appName", ""),
                    group.get("count", 0),
                    group.get("marketPriceFormatted") or "—",
                ),
            )
        if reference:
            self.reference_panel.pack(side="right", fill="y", padx=(10, 0), before=self.items_tree.master)
            first = self.items_tree.get_children()[0]
            self.items_tree.selection_set(first)
            self.items_tree.focus(first)
            self.select_reference()
        count = int(preview.get("usableCount", 0))
        updated_at = time.strftime("%H:%M:%S")
        self.live_inventory_label.configure(
            text=(
                f"已更新 {updated_at} · 实时可上架 {count} 件"
                if refreshed
                else f"库存快照 {updated_at} · 可上架 {count} 件"
            ),
            bg=self.theme_bg(SOFT_GREEN),
            fg=self.theme_fg(GREEN),
        )
        self.quantity_label.configure(
            text=(
                f"出售数量（最高价求购可接收 {count} 件）"
                if market_price_mode == "highest_buy"
                else f"出售数量（可上架 {count} 件）"
            )
        )
        self.quantity_spin.configure(to=max(1, count))
        self.quantity_var.set(count)
        self.quantity_all_button.configure(state="normal" if count else "disabled")
        self.preview_summary.configure(
            text=(
                (
                    f"可按最高求购价出售 {count} 件 · "
                    if market_price_mode == "highest_buy"
                    else f"可上架 {count} 件 · "
                )
                +
                f"扫描 {preview.get('scannedContexts', 0)} 个库存 · "
                f"检查 {preview.get('scannedAssets', 0)} 件物品"
                + ("\n点击物品仅切换参考行情，不改变出售顺序或范围。"
                   if reference and len(preview["groups"]) > 1 else "")
            )
        )
        self.confirm_var.set(False)
        if market_price_mode == "highest_buy":
            self.price_mode_box.configure(values=(PRICE_MODE_HIGHEST,))
            self.price_mode.set(PRICE_MODE_HIGHEST)
        elif market_price_mode == "lowest":
            self.price_mode_box.configure(values=(PRICE_MODE_LOWEST,))
            self.price_mode.set(PRICE_MODE_LOWEST)
        else:
            self.price_mode_box.configure(
                values=(PRICE_MODE_BUYER, PRICE_MODE_RECEIVE)
            )
            if self.price_mode.get() not in (PRICE_MODE_BUYER, PRICE_MODE_RECEIVE):
                self.price_mode.set(PRICE_MODE_BUYER)
        self.on_price_mode_changed()
        self.update_sell_state()
        if not self.preview_card.winfo_manager():
            self.preview_card.pack(fill="both", expand=True, pady=(0, 12))
        self.items_tree.yview_moveto(0)
        if not refreshed:
            self.reveal_section(self.preview_card)
        warnings = []
        item_kind = preview.get("categoryName") or "商品"
        if preview.get("truncated"):
            warnings.append(f"本次最多处理 {count} 件")
        if preview.get("demandLimited"):
            warnings.append(
                f"部分{item_kind}持有数量超过当前最高价求购数量，"
                "已只保留预计可立即成交的数量"
            )
        if preview.get("errors"):
            warnings.append("部分库存读取失败：" + "；".join(preview["errors"]))
        if preview.get("priceErrors"):
            warnings.append(
                (
                    f"部分{item_kind}没有取得有效求购价："
                    if market_price_mode == "highest_buy"
                    else f"部分{item_kind}没有取得最低在售价："
                )
                + "；".join(preview["priceErrors"])
            )
        if int(preview.get("totalFound", 0)) == 0:
            query_hint = (
                f"（搜索：{preview.get('query')}）"
                if preview.get("query")
                else ""
            )
            warnings.append(f"没有找到可出售的{item_kind}{query_hint}")
        if warnings:
            visible_warnings = warnings[:3]
            self.preview_warning.configure(text="\n".join(
                warning if len(warning) <= 180 else f"{warning[:177]}…"
                for warning in visible_warnings
            ))
            self.preview_warning.pack(fill="x", padx=20, pady=(0, 8), after=self.preview_summary)
        else:
            self.preview_warning.pack_forget()

    def quote_expired(self):
        return self.preview_deadline is not None and time.monotonic() >= self.preview_deadline

    def refresh_expiry(self):
        if self.expiry_after is not None:
            self.root.after_cancel(self.expiry_after)
            self.expiry_after = None
        if not self.preview or self.preview_deadline is None:
            if not self.preview:
                self.clear_reference()
            self.expiry_label.configure(text="")
            return
        remaining = math.ceil(self.preview_deadline - time.monotonic())
        if remaining <= 0:
            self.clear_reference()
            self.expiry_label.configure(text="报价已过期，请重新扫描", fg=self.theme_fg(RED))
            self.confirm_var.set(False)
            self.schedule_quote()
            return
        label = "市场报价" if self.preview.get("marketPriceMode") else "库存预览"
        self.expiry_label.configure(
            text=f"{label} · 剩余 {remaining // 60:02d}:{remaining % 60:02d}",
            fg=self.theme_fg(AMBER if remaining <= 10 else MUTED),
        )
        self.expiry_after = self.root.after(250, self.refresh_expiry)

    def sale_quantity(self):
        quantity = self.quantity_var.get().strip()
        if not quantity.isascii() or not quantity.isdigit():
            return None
        available = int((self.preview or {}).get("usableCount", 0))
        if len(quantity) > 10:
            return None
        value = int(quantity)
        return value if 1 <= value <= available else None

    def select_all_quantity(self):
        if self.preview:
            self.quantity_var.set(self.preview["usableCount"])

    def selected_price_mode(self):
        return {
            PRICE_MODE_HIGHEST: "market_highest_buy",
            PRICE_MODE_LOWEST: "market_lowest",
            PRICE_MODE_RECEIVE: "receive",
        }.get(self.price_mode.get(), "buyer")

    def on_quote_input_changed(self, *_args):
        self.confirm_var.set(False)
        self.schedule_quote()

    def schedule_quote(self):
        if self.quote_after:
            self.root.after_cancel(self.quote_after)
            self.quote_after = None
        self.quote_revision += 1
        self.quote_ready = False
        self.estimated_receive = None
        self.update_sell_state()
        mode = self.selected_price_mode()
        quantity = self.sale_quantity()
        if not self.preview or not self.preview.get("usableCount"):
            message = "扫描后显示金额预估" if not self.preview else "当前没有可出售的物品"
        elif self.quote_expired():
            message = "请重新扫描以更新报价"
        elif quantity is None:
            message = f"请输入 1 到 {self.preview['usableCount']} 件"
        elif not mode.startswith("market_") and not self.price_var.get().strip():
            message = "输入价格后显示手续费和总实收"
        else:
            message = "正在计算预计实收…"
            self.quote_after = self.root.after(250, self.update_quote)
        self.quote_label.configure(text=message, fg=self.theme_fg(MUTED))

    def update_quote(self):
        self.quote_after = None
        if not self.preview or self.quote_expired():
            return
        revision = self.quote_revision
        payload = {
            "price": self.price_var.get().strip(),
            "priceMode": self.selected_price_mode(),
            "previewId": self.preview.get("previewId"),
            "quantity": self.sale_quantity(),
        }

        def shown(result):
            if revision != self.quote_revision or self.quote_expired():
                return
            if result.get("currency"):
                self.show_wallet_currency(result["currency"])
            self.quote_ready = True
            self.estimated_receive = result["sellerTotal"]
            self.quote_label.configure(
                text=(
                    f"{result['quantity']} 件预计总实收 {result['sellerTotal']} · "
                    f"买家合计 {result['buyerTotal']}\n"
                    f"每件实收 {result['sellerReceives']} · 手续费 {result['fees']}"
                    + ("\n部分出售时按上方库存顺序选取。"
                       if result["quantity"] < self.preview["usableCount"] else "")
                ),
                fg=self.theme_fg(TEXT),
            )
            self.update_sell_state()

        def failed(error):
            if revision == self.quote_revision and not self.quote_expired():
                self.quote_label.configure(text=str(error), fg=self.theme_fg(RED))

        self.run_async(
            lambda: self.api("/api/quote", "POST", payload),
            shown,
            failed,
        )

    def on_price_mode_changed(self, _event=None):
        automatic_mode = self.price_mode.get() in (
            PRICE_MODE_LOWEST,
            PRICE_MODE_HIGHEST,
        )
        self.price_entry.configure(state="disabled" if automatic_mode else "normal")
        if automatic_mode:
            self.price_var.set("")
        self.on_quote_input_changed()

    def update_sell_state(self):
        valid = (
            self.controls_enabled
            and self.preview is not None
            and not self.sale_in_progress
            and not self.delist_busy
            and not self.quote_expired()
            and self.sale_quantity() is not None
            and self.confirm_var.get()
            and self.quote_ready
        )
        self.sell_button.configure(state="normal" if valid else "disabled")

    def sell(self):
        if not self.preview or self.sell_button.cget("state") == "disabled":
            return
        selected_mode = self.price_mode.get()
        lowest_mode = selected_mode == PRICE_MODE_LOWEST
        highest_buy_mode = selected_mode == PRICE_MODE_HIGHEST
        quantity = self.sale_quantity()
        if quantity is None or self.quote_expired():
            self.update_sell_state()
            return
        price_description = (
            "扫描时取得的最高求购价"
            if highest_buy_mode
            else "扫描时取得的市场最低在售价"
            if lowest_mode
            else "当前输入的价格"
        )
        action_hint = (
            "提交后会优先与最高求购单立即成交；若市场在提交前发生变化，"
            "Steam 可能会创建同价挂单。"
            if highest_buy_mode
            else "提交后会创建真实的 Steam 社区市场挂单。"
            if lowest_mode
            else (
                "匹配到的不同商品都会使用当前输入的同一价格；"
                "提交后会创建真实的 Steam 社区市场挂单。"
                if len(self.preview.get("groups", [])) > 1
                else "提交后会创建真实的 Steam 社区市场挂单。"
            )
        )
        if not messagebox.askyesno(
            "最终确认",
            f"确认以{price_description}出售 {quantity} 件匹配物品吗？\n"
            f"预计总实收 {self.estimated_receive}\n\n"
            f"{action_hint}",
            icon="warning",
        ):
            return
        if self.quote_expired():
            self.refresh_expiry()
            return
        payload = {
            "previewId": self.preview.get("previewId"),
            "confirmToken": self.preview.get("confirmToken"),
            "quantity": quantity,
            "price": self.price_var.get().strip(),
            "priceMode": self.selected_price_mode(),
        }
        self.refresh_payload = {
            "category": self.preview.get("category") or "specific",
            "name": self.preview.get("query") or "",
            "mode": self.preview.get("mode") or "exact",
        }
        if self.preview.get("marketPriceMode"):
            self.refresh_payload["marketPriceMode"] = self.preview.get(
                "marketPriceMode"
            )
        self.sale_in_progress = True
        self.update_delist_controls()
        for control in (
            self.category_box,
            self.name_entry,
            self.mode_box,
            self.scan_button,
            self.item_lowest_button,
            self.item_highest_button,
            self.rescan_button,
        ):
            control.configure(state="disabled")
        self.sell_button.configure(state="disabled", text="正在创建任务…")
        self.run_async(
            lambda: self.api("/api/sell", "POST", payload),
            self.sell_started,
            self.sell_failed,
        )

    def sell_failed(self, error):
        self.sale_in_progress = False
        self.reset_scan_buttons()
        self.sell_button.configure(text="确认并一键出售")
        self.update_sell_state()
        self.show_error(error)

    def sell_started(self, job):
        self.preview = None
        self.delist_snapshot = None
        self.render_delist_listings()
        self.delist_status.configure(text="上架任务已开始，请稍后刷新在售挂单")
        self.quantity_all_button.configure(state="disabled")
        self.refresh_expiry()
        self.schedule_quote()
        self.result_filter.set("全部结果")
        self.job_result_rows = []
        self.result_list.delete(0, "end")
        self.progress_card.pack(fill="both", expand=True, pady=(0, 12))
        self.job_polling = True
        self.sell_button.configure(text="确认并一键出售", state="disabled")
        self.render_job(job)
        self.reveal_section(self.progress_card)
        self.root.after(800, lambda: self.poll_job(job.get("id")))

    def poll_job(self, job_id):
        if not self.job_polling:
            return

        def received(job):
            self.render_job(job)
            if job.get("state") == "finished":
                self.job_polling = False
                if job.get("preflightFailed"):
                    self.sale_in_progress = False
                    self.reset_scan_buttons()
                    self.sell_button.configure(text="确认并一键出售", state="disabled")
                    messagebox.showwarning(
                        "任务未开始",
                        job.get("fatalError") or "后台校验未通过，请重新扫描后再试。",
                    )
                    return
                message = (
                    "任务完成。"
                    if not (job.get("failed") or job.get("uncertain"))
                    else "任务结束，请查看失败及待核实的物品。"
                )
                if int(job.get("needsConfirmation", 0)):
                    message += "\n请在 Steam 手机令牌或邮箱中完成确认。"
                if job.get("immediateMatchMode"):
                    message += (
                        "\n最终成交状态请以 Steam 市场记录为准。"
                    )
                self.refresh_inventory_after_job(message)
            else:
                self.root.after(900, lambda: self.poll_job(job_id))

        def failed(error):
            if getattr(error, "status", None) == 404:
                self.job_polling = False
                self.sale_in_progress = False
                self.reset_scan_buttons()
                self.progress_text.configure(text="任务记录不可用，请先核对 Steam 市场")
                self.show_error(error)
                return
            self.progress_text.configure(text="暂时无法读取进度，正在重试…")
            self.root.after(1500, lambda: self.poll_job(job_id))

        self.run_async(
            lambda: self.api(f"/api/jobs/{job_id}", timeout=10),
            received,
            failed,
        )

    def refresh_inventory_after_job(self, result_message):
        if not self.refresh_payload:
            self.sale_in_progress = False
            self.reset_scan_buttons()
            messagebox.showinfo("上架结果", result_message)
            return
        self.progress_text.configure(text="任务完成，正在更新库存…")
        self.set_scan_indicator("任务结束，正在更新可上架库存…")
        self.scan_button.configure(state="disabled")
        self.item_lowest_button.configure(state="disabled")
        self.item_highest_button.configure(state="disabled")
        self.category_box.configure(state="disabled")
        self.name_entry.configure(state="disabled")
        self.mode_box.configure(state="disabled")
        payload = dict(self.refresh_payload)

        def refreshed(preview):
            self.sale_in_progress = False
            self.force_refresh_listing_page(preview)
            remaining = int(preview.get("usableCount", 0))
            messagebox.showinfo(
                "上架结果",
                result_message
                + f"\n\n库存已更新，当前实时可上架 {remaining} 件。",
            )

        def refresh_failed(error):
            self.sale_in_progress = False
            self.reset_scan_buttons()
            self.progress_text.configure(text="任务完成，库存更新失败")
            messagebox.showwarning(
                "上架结果",
                result_message + f"\n\n库存自动更新失败：{error}",
            )

        self.run_async(
            lambda: self.api(
                "/api/preview",
                "POST",
                payload,
                timeout=360 if payload.get("marketPriceMode") else 240,
            ),
            refreshed,
            refresh_failed,
        )

    def force_refresh_listing_page(self, preview):
        self.price_var.set("")
        self.confirm_var.set(False)
        self.quote_label.configure(
            text="输入价格后显示手续费预估",
            fg=self.theme_fg(MUTED),
        )
        self.progress_text.configure(text="任务结束 · 库存已更新")
        self.render_preview(preview, refreshed=True)

    def render_job(self, job):
        self.last_job = job
        total = max(1, int(job.get("total", 0)))
        completed = int(job.get("completed", 0))
        self.progress_bar.configure(maximum=total, value=completed)
        self.progress_numbers.configure(text=f"{completed} / {job.get('total', 0)}")
        state = job.get("state")
        if job.get("preflightFailed"):
            progress_text = "任务未开始"
        elif state == "finished":
            progress_text = job.get("statusText") or "任务完成"
        elif job.get("statusText"):
            progress_text = job.get("statusText")
        elif job.get("stabilityMode"):
            progress_text = (
                f"检测到 Steam 限流，已切换单线程稳定模式…  "
                f"{completed} / {total}"
            )
        else:
            progress_text = (
                f"正在 {job.get('concurrency', 1)} 路并发上架…  "
                f"{completed} / {total}"
            )
        self.progress_text.configure(
            text=progress_text
        )
        if job.get("preflightFailed"):
            summary = job.get("fatalError") or "后台校验未通过，请重新扫描后再试。"
        else:
            summary = (
                f"已接受 {job.get('succeeded', 0)} 件 · "
                f"失败 {job.get('failed', 0)} 件 · "
                f"待核实 {job.get('uncertain', 0)} 件 · "
                f"临时重试 {job.get('transientRetries', 0)} 次 · "
                f"每件买家支付 {job.get('buyerPaysFormatted', '')} · "
                f"预计实收 {job.get('sellerReceivesFormatted', '')}"
            )
            if int(job.get("verifiedSucceeded", 0)):
                summary += (
                    f" · 核验确认成功 "
                    f"{job.get('verifiedSucceeded', 0)} 件"
                )
            if job.get("needsConfirmation"):
                summary += f" · 待手机或邮箱确认 {job['needsConfirmation']} 件"
            if job.get("fatalError"):
                summary += f" · {job.get('fatalError')}"
        self.result_summary.configure(text=summary)
        self.render_job_results()

    def job_results(self):
        filter_mode = self.result_filter.get()
        for result in reversed((self.last_job or {}).get("results", [])):
            if filter_mode == "失败及待核实" and result.get("ok"):
                continue
            if filter_mode == "待手机或邮箱确认" and not result.get("needsConfirmation"):
                continue
            amount = int(result.get("amount", 1))
            name = result.get("name", "")
            if amount > 1:
                name += f" × {amount}"
            ok = bool(result.get("ok"))
            mark, color = ("✓", GREEN) if ok else ("✕", RED)
            if result.get("uncertain") or result.get("needsConfirmation"):
                mark, color = "!", AMBER
            yield (f"{mark}  {name} — {result.get('message', '')}", color)

    def render_job_results(self):
        self.update_result_list(list(self.job_results()))

    def copy_results(self):
        lines = [self.progress_text.cget("text"), self.result_summary.cget("text")]
        lines.extend(line for line, _color in self.job_results())
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self.copy_results_button.configure(text="已复制")
        self.root.after(1200, lambda: self.copy_results_button.configure(text="复制结果"))

    def update_result_list(self, rows):
        if rows == self.job_result_rows:
            return
        old_rows = self.job_result_rows
        top_index = self.result_list.nearest(0)
        anchor = old_rows[top_index] if old_rows and top_index > 0 else None
        self.result_list.delete(0, "end")
        for index, (line, color) in enumerate(rows):
            self.result_list.insert("end", line)
            self.result_list.itemconfigure(index, foreground=self.theme_fg(color))
        if anchor is not None:
            # Keep the same row visible as newer results are added above it.
            occurrences = old_rows[top_index:].count(anchor)
            for index in range(len(rows) - 1, -1, -1):
                if rows[index] == anchor:
                    occurrences -= 1
                    if occurrences == 0:
                        self.result_list.yview(index)
                        break
            else:
                self.result_list.yview(max(0, len(rows) - 1))
        self.job_result_rows = rows

    def show_error(self, error):
        messagebox.showerror("操作失败", str(error))

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.clear_reference()
        self.job_polling = False
        if self.scroll_layout_callback is not None:
            self.root.after_cancel(self.scroll_layout_callback)
            self.scroll_layout_callback = None
        if self.status_after is not None:
            self.root.after_cancel(self.status_after)
            self.status_after = None
        try:
            if self.backend and self.backend.poll() is None:
                try:
                    self.api("/api/shutdown", "POST", {}, timeout=3)
                    self.backend.wait(timeout=4)
                except Exception:
                    self.backend.terminate()
        finally:
            if self.backend_log:
                self.backend_log.close()
            self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    app = SteamQuickSellApp(root)
    root.update_idletasks()
    show_main_window(root)
    auto_close_ms = int(os.environ.get("STEAM_QUICK_SELL_UI_AUTOCLOSE_MS", "0"))
    if auto_close_ms > 0:
        root.after(auto_close_ms, app.close)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        try:
            messagebox.showerror(APP_NAME, str(exc))
        except Exception:
            pass
        raise
