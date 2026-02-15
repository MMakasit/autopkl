import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
import keyboard
import threading
import time
import json
import os
import ctypes
from ctypes import windll, Structure, c_long, byref

# --- Constants & Globals ---
CONFIG_FILE = "config_pk.json"
APP_TITLE = "Auto PK Bot (F1-F10 Cycle)"
DEFAULT_CONFIG = {
    "hp_percent": 50,
    "hp_cooldown": 0.5,
    "window_title": None,
    "offset_hp_y": 56,
    "offset_bar_start_x": 99,
    "offset_bar_end_x": 282
}

class RECT(Structure):
    _fields_ = [
        ("left", c_long),
        ("top", c_long),
        ("right", c_long),
        ("bottom", c_long)
    ]

def get_window_rect(hwnd):
    rect = RECT()
    windll.user32.GetWindowRect(hwnd, byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom

def get_active_window_info():
    hwnd = windll.user32.GetForegroundWindow()
    length = windll.user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    windll.user32.GetWindowTextW(hwnd, buf, length + 1)
    return hwnd, buf.value

class AutoBotApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("400x450")
        self.root.resizable(False, False)
        
        self.running = False
        self.paused = False
        self.config = self.load_config()
        self.target_hwnd = None
        self.window_rect = (0, 0, 0, 0)
        
        # Admin Check
        if not self.is_admin():
            messagebox.showwarning("Admin Rights", "Please Run as Administrator for key presses to work!")

        # Key Cycle State
        self.key_sequence = [f"f{i}" for i in range(1, 11)] # ['f1', 'f2', ... 'f10']
        self.current_key_index = 0

        self.create_widgets()
        self.update_status_loop()

    def is_admin(self):
        try:
            return windll.shell32.IsUserAnAdmin()
        except:
            return False

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except:
                pass
        return DEFAULT_CONFIG.copy()

    def save_config(self):
        # Update config object from UI vars
        self.config["hp_percent"] = self.hp_percent_var.get()
        self.config["hp_cooldown"] = float(self.hp_cd_var.get())
        
        with open(CONFIG_FILE, 'w') as f:
            json.dump(self.config, f, indent=4)
        print("Config Saved.")

    def create_widgets(self):
        # Style
        style = ttk.Style()
        style.configure("TLabel", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10))
        
        # --- Target Window Section ---
        frame_window = ttk.LabelFrame(self.root, text=" Target Window ", padding=10)
        frame_window.pack(fill="x", padx=10, pady=5)
        
        self.lbl_window = ttk.Label(frame_window, text="No Window Selected", foreground="red")
        self.lbl_window.pack(pady=5)
        
        btn_select = ttk.Button(frame_window, text="Select Active Window (3s Delay)", command=self.select_window_delay)
        btn_select.pack(fill="x")
        
        # --- HP Section ---
        frame_hp = ttk.LabelFrame(self.root, text=" HP Settings ", padding=10)
        frame_hp.pack(fill="x", padx=10, pady=5)
        
        # Key Info (Static)
        frame_hp_key = ttk.Frame(frame_hp)
        frame_hp_key.pack(fill="x")
        ttk.Label(frame_hp_key, text="Key Mode:").pack(side="left")
        ttk.Label(frame_hp_key, text="Auto Cycle F1 - F10", foreground="blue").pack(side="right")
        
        # Percent
        ttk.Label(frame_hp, text="Trigger %:").pack(anchor="w", pady=5)
        self.hp_percent_var = tk.IntVar(value=self.config["hp_percent"])
        scale_hp = ttk.Scale(frame_hp, from_=10, to=90, variable=self.hp_percent_var, command=lambda v: self.lbl_hp_val.config(text=f"{int(float(v))}%"))
        scale_hp.pack(fill="x")
        self.lbl_hp_val = ttk.Label(frame_hp, text=f"{self.config['hp_percent']}%")
        self.lbl_hp_val.pack(anchor="e")
        
        # Cooldown
        frame_hp_cd = ttk.Frame(frame_hp)
        frame_hp_cd.pack(fill="x", pady=5)
        ttk.Label(frame_hp_cd, text="Cooldown (s):").pack(side="left")
        self.hp_cd_var = tk.StringVar(value=str(self.config["hp_cooldown"]))
        ttk.Entry(frame_hp_cd, textvariable=self.hp_cd_var, width=10).pack(side="right")

        # --- Control Section ---
        frame_ctrl = ttk.Frame(self.root, padding=10)
        frame_ctrl.pack(fill="both", expand=True)
        
        self.btn_start = ttk.Button(frame_ctrl, text="START Bot", command=self.toggle_bot)
        self.btn_start.pack(fill="x", pady=5)
        
        self.lbl_status = ttk.Label(frame_ctrl, text="Status: STOPPED", font=("Segoe UI", 10, "bold"))
        self.lbl_status.pack(pady=5)
        
        self.lbl_color_debug = ttk.Label(frame_ctrl, text="DEBUG: ---")
        self.lbl_color_debug.pack(pady=2)

    def select_window_delay(self):
        self.lbl_window.config(text="Selecting in 3...", foreground="orange")
        self.root.update()
        time.sleep(1)
        self.lbl_window.config(text="Selecting in 2...", foreground="orange")
        self.root.update()
        time.sleep(1)
        self.lbl_window.config(text="Selecting in 1...", foreground="orange")
        self.root.update()
        time.sleep(1)
        
        hwnd, title = get_active_window_info()
        self.target_hwnd = hwnd
        self.config["window_title"] = title
        
        if title:
            self.lbl_window.config(text=f"Selected: {title[:30]}...", foreground="green")
        else:
             self.lbl_window.config(text=f"Selected: HWND {hwnd}", foreground="green")
        
        # Save immediately
        self.save_config()

    def calculate_pos(self, percent):
        # Calculate X relative to the bar start/end
        min_x = self.config["offset_bar_start_x"]
        max_x = self.config["offset_bar_end_x"]
        total_range = max_x - min_x
        offset_x = int(min_x + (total_range * (percent / 100.0)))
        
        offset_y = self.config["offset_hp_y"]
        
        if self.target_hwnd:
            try:
                l, t, r, b = get_window_rect(self.target_hwnd)
                # Absolute Screen Coords = Window TopLeft + Offsets
                return l + offset_x, t + offset_y
            except:
                pass
        return 0, 0 # Fail safe

    def toggle_bot(self):
        if not self.running:
            # Check target
            if not self.target_hwnd:
                messagebox.showerror("Error", "Please select a Game Window first!")
                return
                
            self.save_config() # Save settings before run
            self.running = True
            self.paused = False
            self.btn_start.config(text="STOP Bot")
            self.lbl_status.config(text="Status: RUNNING", foreground="green")
            
            # Reset Cycle on Start? Or Keep? Let's reset to F1
            self.current_key_index = 0
            
            # Start Thread
            t = threading.Thread(target=self.bot_loop, daemon=True)
            t.start()
        else:
            self.running = False
            self.running_thread_stop_signal = True # It's better to just let the loop flag handle it
            self.btn_start.config(text="START Bot")
            self.lbl_status.config(text="Status: STOPPED", foreground="black")

    def bot_loop(self):
        last_hp = time.time()
        
        # Initial Colors (Auto-detect Target Color when starting)
        # We assume USER is Full HP when starting, or use Fixed Colors
        # Using Fixed Colors as per previous logic
        COLOR_HP = (245, 125, 120)
        
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
                
            # HP Logic
            if time.time() - last_hp > self.config["hp_cooldown"]:
                x, y = self.calculate_pos(self.config["hp_percent"])
                try:
                    pix = pyautogui.pixel(x, y)
                    self.debug_hp_color = pix
                    
                    if not self.colors_match(pix, COLOR_HP):
                        # Triggered! Press current key in sequence
                        key_to_press = self.key_sequence[self.current_key_index]
                        print(f"Low HP Detected! Pressing {key_to_press}")
                        
                        keyboard.press(key_to_press)
                        time.sleep(0.05)
                        keyboard.release(key_to_press)
                        
                        # Cycle to next key
                        self.current_key_index = (self.current_key_index + 1) % len(self.key_sequence)
                        
                        last_hp = time.time()
                except Exception as e:
                    print(f"Scan Error: {e}")
            
            time.sleep(0.05)
            
    def colors_match(self, c1, c2, tolerance=30):
        if not c1 or not c2: return False
        try:
             # Handle cases where pixel might return None or alpha
             r1, g1, b1 = c1[0], c1[1], c1[2]
             r2, g2, b2 = c2[0], c2[1], c2[2]
             return (abs(r1 - r2) <= tolerance and
                     abs(g1 - g2) <= tolerance and
                     abs(b1 - b2) <= tolerance)
        except:
             return False

    def update_status_loop(self):
        # Update Debug Label text safely from main thread
        if self.running and hasattr(self, 'debug_hp_color'):
            current_key = self.key_sequence[self.current_key_index]
            self.lbl_color_debug.config(text=f"See: {self.debug_hp_color} | Next Key: {current_key.upper()}")
        
        # Check Pause Key (P)
        if keyboard.is_pressed('p'):
            if self.running:
                self.paused = not self.paused
                state_text = "PAUSED (Press P)" if self.paused else "RUNNING"
                color = "orange" if self.paused else "green"
                self.lbl_status.config(text=f"Status: {state_text}", foreground=color)
                time.sleep(0.3)
                
        self.root.after(100, self.update_status_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = AutoBotApp(root)
    root.mainloop()

