import json
import random
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import Menu, messagebox
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener, getproxies, urlopen


APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / "config.json"
LOG_FILE = APP_DIR / "stock_pet.log"
TRANSPARENT = "#ff00ff"


@dataclass
class Quote:
    code: str
    name: str
    price: float
    previous_close: float
    change: float
    percent: float
    updated_at: str


def load_config():
    default_config = {
        "symbols": ["sh600114"],
        "refresh_seconds": 8,
        "always_on_top": True,
        "proxy": "",
        "pet_speed": 2,
        "alerts": {
            "sh600114": {
                "above": None,
                "below": None
            }
        }
    }
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(default_config, indent=2, ensure_ascii=False), encoding="utf-8")
        return default_config

    with CONFIG_FILE.open("r", encoding="utf-8-sig") as f:
        config = json.load(f)

    for key, value in default_config.items():
        config.setdefault(key, value)
    return config


def log(message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {message}\n")


def parse_sina_quote(symbol, text):
    marker = f"var hq_str_{symbol}="
    if marker not in text:
        raise ValueError(f"\u884c\u60c5\u8fd4\u56de\u683c\u5f0f\u5f02\u5e38: {symbol}")
    payload = text.split("=", 1)[1].strip().strip(";").strip('"')
    fields = payload.split(",")
    if len(fields) < 32 or not fields[0]:
        raise ValueError(f"\u672a\u53d6\u5230\u884c\u60c5: {symbol}")

    name = fields[0]
    price = float(fields[3])
    previous_close = float(fields[2])
    change = price - previous_close
    percent = change / previous_close * 100 if previous_close else 0.0
    updated_at = f"{fields[30]} {fields[31]}" if len(fields) > 31 else time.strftime("%H:%M:%S")
    return Quote(symbol, name, price, previous_close, change, percent, updated_at)


def fetch_quote(symbol, proxy=""):
    url = f"https://hq.sinajs.cn/list={symbol}"
    headers = {"Referer": "https://finance.sina.com.cn/"}
    req = Request(url, headers=headers)
    proxy = (proxy or "").strip()

    if proxy:
        opener = build_opener(ProxyHandler({"http": proxy, "https": proxy}))
        response_context = opener.open(req, timeout=6)
    else:
        opener = build_opener(ProxyHandler({}))
        response_context = opener.open(req, timeout=6)

    with response_context as response:
        raw = response.read()
    return parse_sina_quote(symbol, raw.decode("gbk", errors="replace"))


class StockPet:
    def __init__(self):
        self.config = load_config()
        self.symbols = list(self.config.get("symbols") or ["sh600114"])
        self.symbol_index = 0
        self.current_quote = None
        self.alerted = set()
        self.drag_offset = (0, 0)
        self.running = True
        self.dragging = False
        self.last_drag_at = 0
        self.frame_no = 0
        self.direction = 1
        self.speed = max(1, int(self.config.get("pet_speed", 2)))
        self.mood = "flat"
        self.message = "\u5c0f\u732b\u76ef\u76d8\u4e2d..."

        self.root = tk.Tk()
        self.root.title("Stock Pet")
        self.root.geometry("270x190+900+580")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", bool(self.config.get("always_on_top", True)))
        self.root.configure(bg=TRANSPARENT)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT)

        self.canvas = tk.Canvas(self.root, width=270, height=190, bg=TRANSPARENT, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.menu = Menu(self.root, tearoff=0)
        self.menu.add_command(label="\u5237\u65b0\u884c\u60c5", command=self.refresh_now)
        self.menu.add_command(label="\u6362\u4e00\u4e2a", command=self.next_symbol)
        self.menu.add_separator()
        self.menu.add_command(label="\u9000\u51fa", command=self.close)

        self.bind_events()
        self.place_near_bottom()
        self.draw()

    def bind_events(self):
        self.root.bind("<ButtonPress-1>", self.start_drag)
        self.root.bind("<B1-Motion>", self.drag)
        self.root.bind("<ButtonRelease-1>", self.end_drag)
        self.root.bind("<Double-Button-1>", lambda _event: self.refresh_now())
        self.root.bind("<Button-3>", self.open_menu)
        self.root.bind("<Escape>", lambda _event: self.close())
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def place_near_bottom(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(20, sw - 340)
        y = max(20, sh - 260)
        self.root.geometry(f"+{x}+{y}")

    def open_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)

    def start_drag(self, event):
        self.dragging = True
        self.drag_offset = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def drag(self, event):
        x = event.x_root - self.drag_offset[0]
        y = event.y_root - self.drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def end_drag(self, _event):
        self.dragging = False
        self.last_drag_at = time.time()

    def active_symbol(self):
        return self.symbols[self.symbol_index % len(self.symbols)]

    def next_symbol(self):
        self.symbol_index = (self.symbol_index + 1) % len(self.symbols)
        self.refresh_now()

    def refresh_now(self):
        threading.Thread(target=self.update_quote, daemon=True).start()

    def update_quote(self):
        symbol = self.active_symbol()
        try:
            quote = fetch_quote(symbol, self.config.get("proxy", ""))
            self.current_quote = quote
            self.root.after(0, lambda: self.apply_quote(quote))
        except (ValueError, URLError, TimeoutError, OSError) as exc:
            self.root.after(0, lambda: self.show_error(str(exc)))

    def apply_quote(self, quote):
        self.mood = "up" if quote.change > 0 else "down" if quote.change < 0 else "flat"
        self.message = f"{quote.name} {quote.price:.2f}  {quote.change:+.2f}  {quote.percent:+.2f}%"
        log(f"quote ok {quote.code} {quote.name} {quote.price:.2f} {quote.change:+.2f} {quote.percent:+.2f}%")
        self.check_alerts(quote)

    def show_error(self, error):
        self.mood = "error"
        self.message = f"{self.active_symbol()}  \u884c\u60c5\u83b7\u53d6\u5931\u8d25"
        self.error_detail = error[:64]
        log(f"quote error {self.active_symbol()} {error}")

    def check_alerts(self, quote):
        alert = (self.config.get("alerts") or {}).get(quote.code) or {}
        above = alert.get("above")
        below = alert.get("below")

        if above is not None and quote.price >= float(above):
            self.notify_once(quote, f"\u4ef7\u683c\u5df2\u5230 {above}")
        if below is not None and quote.price <= float(below):
            self.notify_once(quote, f"\u4ef7\u683c\u5df2\u5230 {below}")

    def notify_once(self, quote, message):
        key = (quote.code, message)
        if key in self.alerted:
            return
        self.alerted.add(key)
        self.root.bell()
        messagebox.showinfo("Stock Pet \u63d0\u9192", f"{quote.name} {quote.price:.2f}\n{message}")

    def move_pet_window(self):
        if self.dragging or time.time() - self.last_drag_at < 2:
            return

        x = self.root.winfo_x()
        y = self.root.winfo_y()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        width = self.root.winfo_width()
        height = self.root.winfo_height()

        x += self.direction * self.speed
        if x < 8:
            x = 8
            self.direction = 1
        elif x > sw - width - 8:
            x = sw - width - 8
            self.direction = -1

        if random.random() < 0.006:
            self.direction *= -1

        y = min(max(8, y), sh - height - 40)
        self.root.geometry(f"+{x}+{y}")

    def loop_fetch(self):
        def worker():
            while self.running:
                self.update_quote()
                delay = max(3, int(self.config.get("refresh_seconds", 8)))
                for _ in range(delay):
                    if not self.running:
                        return
                    time.sleep(1)

        threading.Thread(target=worker, daemon=True).start()

    def animate(self):
        if not self.running:
            return
        self.frame_no += 1
        self.move_pet_window()
        self.draw()
        self.root.after(80, self.animate)

    def draw(self):
        self.canvas.delete("all")
        step = 1 if self.frame_no % 10 < 5 else -1
        bounce = 2 if self.frame_no % 12 < 6 else 0
        face = self.direction
        body_color = {
            "up": "#ff8a80",
            "down": "#7fd48b",
            "flat": "#f7c948",
            "error": "#aeb4bd",
        }.get(self.mood, "#f7c948")
        outline = "#3b2f2f"
        dark = "#241f1f"

        self.draw_bubble()

        ox = 126
        oy = 110 - bounce
        tail_dir = -face
        tail_x = ox - face * 56
        self.canvas.create_line(
            tail_x,
            oy + 8,
            tail_x + tail_dir * (22 + step * 2),
            oy - 20 + step * 3,
            tail_x + tail_dir * 42,
            oy - 8,
            fill=outline,
            width=9,
            smooth=True,
            capstyle="round",
        )
        self.canvas.create_line(
            tail_x,
            oy + 8,
            tail_x + tail_dir * (22 + step * 2),
            oy - 20 + step * 3,
            tail_x + tail_dir * 42,
            oy - 8,
            fill=body_color,
            width=6,
            smooth=True,
            capstyle="round",
        )

        self.canvas.create_oval(ox - 58, oy - 28, ox + 42, oy + 36, fill=body_color, outline=outline, width=2)
        head_x = ox + face * 54
        self.canvas.create_oval(head_x - 36, oy - 54, head_x + 34, oy + 12, fill=body_color, outline=outline, width=2)

        self.canvas.create_polygon(
            head_x - face * 25, oy - 42,
            head_x - face * 18, oy - 70,
            head_x - face * 5, oy - 45,
            fill=body_color,
            outline=outline,
            width=2,
        )
        self.canvas.create_polygon(
            head_x + face * 13, oy - 45,
            head_x + face * 26, oy - 70,
            head_x + face * 29, oy - 39,
            fill=body_color,
            outline=outline,
            width=2,
        )

        front_leg = ox + face * 22
        back_leg = ox - face * 30
        self.draw_leg(front_leg, oy + 25, step, body_color, outline)
        self.draw_leg(back_leg, oy + 26, -step, body_color, outline)

        eye_y = oy - 30
        self.canvas.create_oval(head_x - face * 17 - 4, eye_y - 4, head_x - face * 17 + 4, eye_y + 5, fill=dark, outline="")
        self.canvas.create_oval(head_x + face * 10 - 4, eye_y - 4, head_x + face * 10 + 4, eye_y + 5, fill=dark, outline="")
        self.canvas.create_polygon(head_x + face * 26, oy - 16, head_x + face * 36, oy - 12, head_x + face * 26, oy - 8, fill="#d66b6b", outline="")

        mouth_y = oy - 13
        if self.mood == "up":
            self.canvas.create_arc(head_x - 10, mouth_y - 4, head_x + 14, mouth_y + 14, start=200, extent=140, style="arc", outline=dark, width=2)
        elif self.mood == "down":
            self.canvas.create_arc(head_x - 10, mouth_y + 2, head_x + 14, mouth_y + 20, start=20, extent=140, style="arc", outline=dark, width=2)
        else:
            self.canvas.create_line(head_x - 5, mouth_y + 5, head_x + 10, mouth_y + 5, fill=dark, width=2)

        for dy in (-3, 5):
            self.canvas.create_line(head_x + face * 22, oy - 18 + dy, head_x + face * 52, oy - 26 + dy, fill=outline, width=1)
            self.canvas.create_line(head_x + face * 22, oy - 18 + dy, head_x + face * 52, oy - 11 + dy, fill=outline, width=1)

    def draw_leg(self, x, y, step, fill, outline):
        foot_x = x + self.direction * step * 6
        self.canvas.create_line(x, y - 10, foot_x, y + 20, fill=outline, width=9, capstyle="round")
        self.canvas.create_line(x, y - 10, foot_x, y + 20, fill=fill, width=6, capstyle="round")
        self.canvas.create_oval(foot_x - 11, y + 14, foot_x + 13, y + 25, fill=fill, outline=outline, width=2)

    def draw_bubble(self):
        text = self.message
        if len(text) > 28:
            text = text[:27] + "..."
        color = "#d93025" if self.mood == "up" else "#188038" if self.mood == "down" else "#3c4043"
        self.canvas.create_round_rectangle = self._round_rectangle
        self.canvas.create_round_rectangle(15, 8, 255, 52, radius=14, fill="#ffffff", outline="#dadce0", width=1)
        self.canvas.create_polygon(118, 52, 132, 52, 124, 64, fill="#ffffff", outline="#dadce0")
        self.canvas.create_text(135, 30, text=text, fill=color, font=("Microsoft YaHei UI", 10, "bold"), width=220)

    def _round_rectangle(self, x1, y1, x2, y2, radius=10, **kwargs):
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kwargs)

    def close(self):
        self.running = False
        self.root.destroy()

    def run(self):
        self.loop_fetch()
        self.animate()
        self.root.mainloop()


if __name__ == "__main__":
    StockPet().run()
