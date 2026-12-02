"""RoboMaster TT desktop operator console."""

from __future__ import annotations

from collections import deque
import ctypes
from datetime import datetime
from io import BytesIO
from math import hypot
import os
import tkinter as tk
from tkinter import messagebox, simpledialog
import time

from PIL import Image, ImageOps, ImageTk

from .geometry import AIRCRAFT_MM, Campus
from .session import Session
from .views import (BG, CYAN, FONT, LINE, LOW, MONO, MUTED, ORANGE, PANEL, RAISED,
                    RED, SCENE_BG, TEXT, AircraftPreview, MapView, button, label, panel)

MODES = {"mock": "데모", "sim": "Unity", "real": "실기 연결"}
STATUS = {"idle": "착지", "taking_off": "이륙 중", "hovering": "호버링", "moving": "이동 중",
          "returning": "귀환 중", "landing": "착륙 중", "emergency": "모터 정지"}
SOURCE = {"vision": "카메라 위치", "estimate": "추정 위치", "sim_truth": "Unity 위치", "mission_pad": "미션 패드"}
COMMANDS = {"takeoff": "이륙", "goto": "목표 이동", "stop": "제자리 정지", "land": "착륙",
            "return_home": "귀환·착륙", "emergency": "모터 정지", "set_vision_mode": "카메라"}


class Desktop:
    def __init__(self, root: tk.Tk, *, start_demo=True):
        self.root = root
        self.campus = Campus()
        self.session: Session | None = None
        self.mode = "mock"
        self.esp_url = os.environ.get("TT_ESP32_URL", "")
        self.config = {}
        self.state = {}
        self.state_at = 0.0
        self.session_failed = False
        self.pending = {}
        self.incidents = {}
        self.events = deque(maxlen=120)
        self.frame_at = 0.0
        self.frame_size = (0, 0)
        self.real_flight_possible = False
        self.launch_requested_at = 0.0
        self.switching = False
        self.selected: dict | None = None

        root.title("RoboMaster TT Digital Twin")
        root.configure(bg=BG)
        width = min(1440, root.winfo_screenwidth()-34)
        height = min(920, root.winfo_screenheight()-78)
        root.geometry(f"{width}x{height}+14+14")
        root.minsize(930, 660)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _: self._clear_target())
        self._build()
        if start_demo:
            self._start("mock")
        self._poll()

    def _build(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=23, pady=(14, 12))
        mark = tk.Canvas(header, width=48, height=46, bg=BG, highlightthickness=0)
        mark.pack(side="left", padx=(0, 11))
        mark.create_polygon(4, 9, 12, 2, 43, 2, 47, 7, 47, 38, 39, 45, 4, 45,
                            fill="#252432", outline="#644b3c", width=1)
        mark.create_line(14, 17, 23, 17, 23, 31, 23, 17, 36, 17, fill=ORANGE, width=2)
        mark.create_line(14, 25, 18, 25, fill=ORANGE, width=2)
        title = tk.Frame(header, bg=BG)
        title.pack(side="left")
        label(title, "ROBOMASTER TT", size=11, bg=BG, fg=ORANGE, bold=True, mono=True).pack(anchor="w")
        label(title, "Digital Twin", size=24, bg=BG, bold=True).pack(anchor="w")
        self.link_label = label(header, "●  대기", size=10, bg=BG, fg=LOW, bold=True)
        self.link_label.pack(side="right", padx=(14, 0))
        self.mode_buttons = {}
        for key, text in reversed(MODES.items()):
            widget = button(header, text, lambda mode=key: self.request_mode(mode))
            widget.pack(side="right", padx=(5, 0))
            self.mode_buttons[key] = widget

        footer = tk.Frame(self.root, bg=BG)
        footer.pack(side="bottom", fill="x", padx=23, pady=(10, 12))
        control = panel(footer)
        control.pack(fill="x")
        self.actions = {}
        for command in ("emergency", "land", "stop", "return_home", "takeoff", "goto"):
            fg, bg = (RED, "#30222d") if command == "emergency" else (TEXT, RAISED)
            if command == "goto":
                fg, bg = "#161920", ORANGE
            widget = button(control, COMMANDS[command], lambda cmd=command: self.dispatch(cmd),
                            fg=fg, bg=bg, xpad=11)
            widget.pack(side="right", padx=(0, 6), pady=9)
            self.actions[command] = widget
        goal = tk.Frame(control, bg=PANEL)
        goal.pack(side="left", fill="x", expand=True, padx=12)
        self.goal_text = label(goal, "지도에서 목표를 선택하세요", size=11, bold=True)
        self.goal_text.pack(fill="x")
        self.goal_geo = label(goal, "목표를 선택한 뒤 목표 이동을 누르세요", size=9, fg=MUTED)
        self.goal_geo.pack(fill="x")
        log_row = tk.Frame(footer, bg=BG)
        log_row.pack(fill="x", pady=(8, 0))
        button(log_row, "비행 기록", self.show_events, xpad=8, ypad=2).pack(side="right")
        self.incident_button = button(log_row, "사건 사진 0", self.show_incidents, xpad=8, ypad=2)
        self.incident_button.pack(side="right", padx=(0, 6))
        label(log_row, "이벤트", fg=CYAN, bg=BG, bold=True, size=9).pack(side="left", padx=(1, 9))
        self.notice = label(log_row, "연결을 준비하고 있습니다", bg=BG, fg=MUTED, size=9)
        self.notice.pack(side="left", fill="x", expand=True)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=23)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, minsize=350)
        body.grid_rowconfigure(0, weight=1)
        map_card = panel(body)
        map_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        row = tk.Frame(map_card, bg=PANEL)
        row.pack(fill="x", padx=13, pady=8)
        label(row, "KAIST 캠퍼스", size=15, bold=True).pack(side="left")
        width, height = self.campus.dimensions
        label(row, f"{width:.2f} × {height:.2f} m", size=10, fg=CYAN, mono=True).pack(side="left", padx=12)
        self.plan_button = button(row, "인쇄 지도", lambda: self._view(True), xpad=9, ypad=2)
        self.plan_button.pack(side="right", padx=(5, 0))
        self.scene_button = button(row, "3D 트윈", lambda: self._view(False), xpad=9, ypad=2)
        self.scene_button.pack(side="right")
        self.map = MapView(map_card, self.campus, self._select)
        self.map.pack(fill="both", expand=True)
        meta = tk.Frame(map_card, bg=PANEL)
        meta.pack(fill="x", padx=13, pady=5)
        label(meta, "© OpenStreetMap contributors · ODbL", size=8, fg=LOW).pack(side="left")
        self.location = label(meta, "X —   Y —   기수 —", size=9, fg=MUTED, mono=True)
        self.location.pack(side="right")
        self._view(False)

        sidebar = tk.Frame(body, bg=BG)
        sidebar.grid(row=0, column=1, sticky="nsew")
        status = panel(sidebar)
        status.pack(fill="x", pady=(0, 10))
        title_row = tk.Frame(status, bg=PANEL)
        title_row.pack(fill="x", padx=13, pady=(9, 3))
        label(title_row, "비행 상태", size=12, bold=True).pack(side="left")
        self.mode_pill = label(title_row, "대기", fg=CYAN, bg=RAISED, size=9, padx=7, pady=2)
        self.mode_pill.pack(side="right")
        metrics = tk.Frame(status, bg=PANEL)
        metrics.pack(fill="x", padx=13, pady=(2, 3))
        self.metrics = {}
        for col, (name, key) in enumerate((("배터리", "battery"), ("고도", "altitude"), ("수평 속도", "speed"))):
            metrics.grid_columnconfigure(col, weight=1, uniform="metrics")
            metric = tk.Frame(metrics, bg=RAISED)
            metric.grid(row=0, column=col, padx=(0, 4 if col < 2 else 0), sticky="ew")
            label(metric, name, size=9, fg=MUTED, bg=RAISED).pack(anchor="w", padx=7, pady=(4, 0))
            value = label(metric, "—", size=16, fg=TEXT, bg=RAISED, mono=True, bold=True)
            value.pack(anchor="w", padx=7, pady=(0, 5))
            self.metrics[key] = value
        self.position_source = label(status, "위치 수신 대기", size=9, fg=MUTED, wraplength=290)
        self.position_source.pack(fill="x", padx=13, pady=(3, 8))

        camera = panel(sidebar)
        camera.pack(fill="both", expand=True, pady=(0, 10))
        head = tk.Frame(camera, bg=PANEL)
        head.pack(fill="x", padx=13, pady=(8, 6))
        label(head, "하단 카메라", size=12, bold=True).pack(side="left")
        self.video_status = label(head, "대기", size=9, fg=LOW, bold=True)
        self.video_status.pack(side="right")
        self.video = tk.Canvas(camera, bg=SCENE_BG, width=1, height=95, highlightthickness=0)
        self.video.pack(fill="both", expand=True, padx=10)
        self.video.bind("<Configure>", lambda _: self._update_video())
        modes = tk.Frame(camera, bg=PANEL)
        modes.pack(fill="x", padx=10, pady=7)
        self.camera_buttons = {}
        for code, text in (("tt_down", "TT 하단"), ("esp32", "ESP32")):
            widget = button(modes, text, lambda key=code: self._camera(key), xpad=9, ypad=2)
            widget.pack(side="left", padx=(0, 5))
            self.camera_buttons[code] = widget
        button(modes, "확대", self.show_camera, xpad=8, ypad=2).pack(side="right")

        aircraft = panel(sidebar)
        aircraft.pack(fill="x")
        title_row = tk.Frame(aircraft, bg=PANEL)
        title_row.pack(fill="x", padx=13, pady=(7, 0))
        label(title_row, "기체 자세", size=12, bold=True).pack(side="left")
        label(title_row, "TT", fg=ORANGE, size=10, mono=True, bold=True).pack(side="right")
        self.aircraft = AircraftPreview(aircraft)
        self.aircraft.pack(fill="x", padx=10)
        self.attitude = label(aircraft, "PITCH —    ROLL —    TOF —", size=9, fg=CYAN, mono=True)
        self.attitude.pack(fill="x", padx=13)
        w, length, h = AIRCRAFT_MM
        label(aircraft, f"{length:g} × {w:g} × {h:g} mm  ·  확장 키트 제외",
              fg=MUTED, size=8).pack(fill="x", padx=13, pady=(1, 8))

    def _view(self, plan):
        self.map.set_plan(plan)
        for key, widget in ((True, self.plan_button), (False, self.scene_button)):
            widget.configure(fg=CYAN if key == plan else MUTED, bg="#173337" if key == plan else RAISED)

    def _select(self, x, y):
        self.selected = {"x_cm": x, "y_cm": y}
        self.map.selection = self.selected
        self.map.redraw()
        lat, lon = self.map.map_coordinate()
        self.goal_text.configure(text=f"목표  X {x/100:.2f} m   Y {y/100:.2f} m", fg=ORANGE)
        self.goal_geo.configure(text=f"KAIST 지도 좌표  {lat:.6f}°, {lon:.6f}°")
        self._update_controls()

    def _clear_target(self):
        if self.selected is not None:
            self.selected = self.map.selection = None
            self.goal_text.configure(text="지도에서 목표를 선택하세요", fg=TEXT)
            self.goal_geo.configure(text="목표를 선택한 뒤 목표 이동을 누르세요")
            self.map.redraw()
            self._update_controls()

    def _start(self, mode):
        self.mode = mode
        self.config = self.map.map_config = {}
        self.state = self.map.state = {}
        self.state_at = 0.0
        self.map.trail.clear()
        self.pending.clear()
        self.incidents.clear()
        self.incident_button.configure(text="사건 사진 0")
        self._clear_target()
        self.session_failed = False
        self.real_flight_possible = False
        self.launch_requested_at = 0.0
        self.session = Session(mode, self.esp_url)
        self._event(f"{MODES[mode]} 모드를 시작합니다.")
        self._update_readouts()

    def _fresh(self):
        return not self.session_failed and time.monotonic() - self.state_at < 1.3

    def _connected(self):
        return self._fresh() and self.state.get("connected", False)

    def _can_leave(self):
        if self.mode != "real" or not self.real_flight_possible:
            return True
        if self._connected():
            self._event("착륙이 확인되면 모드를 바꾸거나 앱을 종료할 수 있습니다.", "warn")
            return False
        return messagebox.askyesno("기체 상태 확인", "기체가 바닥에 있고 모터가 정지한 것을 직접 확인했습니까?",
                                   default="no", parent=self.root)

    def request_mode(self, mode):
        if self.switching or (self.session and self.mode == mode and not self.session_failed):
            return
        if not self._can_leave():
            return
        if mode == "real" and not messagebox.askyesno(
            "RoboMaster TT 실기 연결",
            "PC가 TELLO/RMTT Wi-Fi에 연결되어 있습니까?\n\n"
            "기체를 2.50 × 2.50 m 인쇄 지도의 HOME(정문)에 놓고, 지도 위쪽(+Y)을 보게 한 뒤 전원을 켜세요.",
            default="no", parent=self.root,
        ):
            return
        self._switch(mode)

    def _switch(self, mode):
        old, self.session = self.session, None
        self.switching = True
        if old is not None:
            old.close()

        def ready():
            if old is not None and old.thread.is_alive():
                self.root.after(65, ready)
            else:
                self.switching = False
                self._start(mode)
        ready()

    def _camera(self, mode):
        vision = self.state.get("vision") or {}
        if mode == "esp32" and self.mode == "real" and not self.esp_url:
            url = simpledialog.askstring("ESP32 영상 주소", "XIAO ESP32 MJPEG 주소를 입력하세요.",
                                         initialvalue="http://", parent=self.root)
            if url is None:
                return
            from urllib.parse import urlsplit
            try:
                parts = urlsplit(url.strip())
                if parts.scheme not in ("http", "https") or not parts.hostname:
                    raise ValueError
            except ValueError:
                self._event("ESP32 HTTP 영상 주소를 확인하세요.", "warn")
                return
            if not self._can_leave():
                return
            self.esp_url = url.strip()
            self._switch("real")
            self._event("카메라를 다시 시작합니다. 연결되면 ESP32 버튼을 누르세요.")
        elif vision.get("mode") != mode:
            self._send("set_vision_mode", mode=mode)

    def _controls_allowed(self):
        connected = self._connected() and self.session is not None
        current = self.state.get("mode")
        flying = self.state.get("flying", False)
        ready = connected and current in ("idle", "hovering", "moving", "returning")
        mapped = self.mode != "real" or (flying and self.state.get("pos_source") == "vision")
        return {
            "takeoff": connected and current == "idle" and not flying and
                       time.monotonic()-self.launch_requested_at > 2.0,
            "goto": ready and mapped and self.selected is not None,
            "return_home": ready and mapped and flying,
            "stop": connected and (flying or current in ("taking_off", "moving", "returning")) and current != "landing",
            "land": connected and (flying or current == "taking_off") and current != "landing",
            "emergency": connected and (flying or current in ("taking_off", "landing")),
        }

    def dispatch(self, cmd):
        if not self._controls_allowed()[cmd]:
            return
        fields = {}
        if cmd == "goto":
            fields = dict(self.selected)
        if cmd == "emergency":
            if not messagebox.askyesno("비상 모터 정지", "모터를 즉시 정지하면 기체가 떨어집니다. 실행할까요?",
                                       default="no", parent=self.root):
                return
            fields["confirm"] = True
        elif self.mode == "real" and cmd in ("goto", "takeoff", "return_home"):
            action = COMMANDS[cmd]
            if cmd == "goto":
                action += f"  (X {fields['x_cm']/100:.2f} m, Y {fields['y_cm']/100:.2f} m)"
            if not messagebox.askyesno("실기체 비행 명령", f"RoboMaster TT에 {action} 명령을 전송할까요?",
                                       default="no", parent=self.root):
                return
        if self._controls_allowed()[cmd] and self._send(cmd, **fields) and cmd in ("takeoff", "goto"):
            self.launch_requested_at = time.monotonic()
            if self.mode == "real":
                self.real_flight_possible = True

    def _send(self, cmd, **fields):
        command_id = self.session.send(cmd, **fields) if self.session else None
        if command_id is None:
            self._event("중계 연결을 확인한 뒤 다시 시도하세요.", "warn")
            return False
        self.pending[command_id] = (cmd, time.monotonic())
        self._event(f"{COMMANDS[cmd]} 명령을 보냈습니다.")
        return True

    def _event(self, text, level="info"):
        self.events.appendleft((datetime.now().strftime("%H:%M:%S"), text))
        fg = RED if level == "error" else ORANGE if level == "warn" else MUTED
        self.notice.configure(text=text, fg=fg)

    def _message(self, message):
        kind = message.get("type")
        if kind == "state":
            self.state, self.state_at = message, time.monotonic()
            if self.mode == "real" and message["connected"]:
                if message["flying"] or message["mode"] not in ("idle", "emergency"):
                    self.real_flight_possible = True
                elif self.state_at-self.launch_requested_at > 2.0:
                    self.real_flight_possible = False
        elif kind == "config":
            self.config = self.map.map_config = message
        elif kind == "event":
            self._event(message["message"], message.get("level", "info"))
        elif kind == "ack":
            cmd, _ = self.pending.pop(message["id"], (None, 0))
            if not message.get("ok"):
                self._event(message.get("message") or message.get("error") or "명령이 거절되었습니다.", "warn")
            elif cmd:
                self._event(f"{COMMANDS[cmd]} 명령이 접수되었습니다.")
        elif kind == "session_failed":
            self.session_failed = True
        elif kind in ("incident", "incidents"):
            items = message["items"] if kind == "incidents" else [message["incident"]]
            self.incidents.update((item["id"], item) for item in items)
            self.incident_button.configure(text=f"사건 사진 {len(self.incidents)}")

    def _update_readouts(self):
        online = self._connected()
        state = self.state if online else {}
        pos = state.get("pos")
        si = state.get("sensors", {})
        battery = state.get("battery_pct")
        speed = hypot(si["vx"], si["vy"])/100 if "vx" in si and "vy" in si else None
        link = "중계 오류" if self.session_failed else "전환 중" if self.switching else "기체 연결 대기"
        if online:
            link = {"mock": "데모 연결", "sim": "Unity 연결", "real": "실기 연결됨"}[self.mode]
        self.link_label.configure(text=f"●  {link}", fg=CYAN if online else RED if self.session_failed else LOW)
        self.mode_pill.configure(text=STATUS.get(state.get("mode"), "대기"))
        self.metrics["battery"].configure(text=f"{battery}%" if battery is not None else "—",
                                          fg=ORANGE if battery is not None and battery < 20 else TEXT)
        self.metrics["altitude"].configure(text=f"{pos['z_cm']/100:.2f} m" if pos else "—")
        self.metrics["speed"].configure(text=f"{speed:.2f} m/s" if speed is not None else "—")
        source = state.get("pos_source")
        text = "위치 수신 대기" if not pos else "모의 위치" if self.mode == "mock" else SOURCE.get(source, "위치")
        text += "  ·  이동은 카메라 위치 수신 후" if online and self.mode == "real" and source != "vision" else ""
        self.position_source.configure(text=text, fg=ORANGE if online and source == "estimate" else MUTED)
        self.location.configure(text=(f"X {pos['x_cm']/100:5.2f}m   Y {pos['y_cm']/100:5.2f}m   "
                                      f"YAW {pos.get('yaw_deg', 0):+.0f}°") if pos else "X —   Y —   YAW —")
        pitch = f"{si['pitch_deg']:+.0f}°" if "pitch_deg" in si else "—"
        roll = f"{si['roll_deg']:+.0f}°" if "roll_deg" in si else "—"
        tof = f"{si['tof_cm']:.0f} cm" if "tof_cm" in si else "—"
        self.attitude.configure(text=f"PITCH {pitch}    ROLL {roll}    TOF {tof}")
        self.aircraft.update_attitude(state)
        if pos:
            pt = (pos["x_cm"]/100, pos["y_cm"]/100, 0)
            if not self.map.trail or hypot(pt[0]-self.map.trail[-1][0], pt[1]-self.map.trail[-1][1]) >= 0.025:
                self.map.trail.append(pt)
                del self.map.trail[:-90]
        signature = (state.get("pos"), state.get("target"), si.get("pitch_deg"), si.get("roll_deg"),
                     source, online, self.map.map_config)
        if getattr(self, "_map_signature", None) != signature:
            self._map_signature = signature
            self.map.state = state
            self.map.redraw()
        self._update_controls()

    def _update_controls(self):
        for command, allowed in self._controls_allowed().items():
            self.actions[command].configure(state="normal" if allowed else "disabled")
        for mode, widget in self.mode_buttons.items():
            color = ORANGE if mode == "real" else CYAN
            widget.configure(bg="#38291f" if self.mode == mode == "real" else
                             "#173337" if self.mode == mode else RAISED,
                             fg=color if self.mode == mode else MUTED,
                             state="disabled" if self.switching else "normal")
        vision = self.state.get("vision") or {}
        editable = self._connected() and self.state.get("mode") in ("idle", "hovering", "emergency")
        for mode, widget in self.camera_buttons.items():
            active = vision.get("mode") == mode
            widget.configure(fg=CYAN if active else MUTED, bg="#173337" if active else RAISED,
                             state="normal" if editable else "disabled")

    def _update_video(self):
        frame = self._current_frame()
        size = self.video.winfo_width(), self.video.winfo_height()
        key = frame[0] if frame else 0
        if min(size) < 4 or (size == self.frame_size and key == self.frame_at):
            return
        self.frame_size, self.frame_at = size, key
        self.video.delete("all")
        w, h = size
        if frame:
            try:
                self.video_photo = self._photo_image(frame[1], size)
                self.video.create_image(w/2, h/2, image=self.video_photo)
                self.video_status.configure(text="●  수신 중" if self.mode == "real" else "●  합성 영상",
                                            fg=CYAN)
                return
            except (OSError, ValueError):
                pass
        self.video_status.configure(text="대기", fg=LOW)
        for x in range(16, w, 24):
            self.video.create_line(x, 0, x, h, fill="#182637")
        for y in range(16, h, 24):
            self.video.create_line(0, y, w, y, fill="#182637")
        self.video.create_oval(w/2-25, h/2-25, w/2+25, h/2+25, outline=LINE)
        self.video.create_text(w/2, h/2, text="영상 수신 대기", fill=MUTED, font=(FONT, 10, "bold"))

    def _current_frame(self):
        frame = self.session.frame if self.session else None
        return frame if frame and time.monotonic() - frame[0] < 2.1 else None

    @staticmethod
    def _photo_image(raw, size):
        return ImageTk.PhotoImage(ImageOps.contain(Image.open(BytesIO(raw)).convert("RGB"), size))

    def show_camera(self):
        window = self._window("하단 카메라", "710x600")
        video = label(window, "영상 수신 대기", anchor="center", bg=SCENE_BG)
        video.pack(fill="both", expand=True, padx=8, pady=8)
        last = None

        def render():
            nonlocal last
            frame = self._current_frame()
            size = max(1, video.winfo_width()), max(1, video.winfo_height())
            key = (frame[0] if frame else 0, size)
            if key != last:
                last = key
                if frame:
                    try:
                        video.photo = self._photo_image(frame[1], size)
                        video.configure(image=video.photo, text="")
                    except (OSError, ValueError):
                        video.configure(image="", text="영상 디코딩 오류")
                else:
                    video.configure(image="", text="영상 수신 대기")
            window.after(100, render)

        render()

    def _poll(self):
        session = self.session
        while session is not None and not session.messages.empty():
            self._message(session.messages.get_nowait())
        now = time.monotonic()
        for command_id, (cmd, sent) in tuple(self.pending.items()):
            if now - sent > 8:
                self.pending.pop(command_id)
                self._event(f"{COMMANDS[cmd]} 응답을 기다리는 중 시간이 초과됐습니다.", "warn")
        self._update_readouts()
        self._update_video()
        self.root.after(85, self._poll)

    def show_events(self):
        window = self._window("비행 기록", "630x360")
        items = tk.Listbox(window, bg=PANEL, fg=TEXT, font=(FONT, 10),
                           relief="flat", highlightthickness=1, highlightbackground=LINE)
        items.pack(fill="both", expand=True, padx=12, pady=10)
        for stamp, text in self.events:
            items.insert("end", f"  {stamp}   {text}")

    def show_incidents(self):
        window = self._window("사건 사진", "640x430")
        row = tk.Frame(window, bg=BG)
        row.pack(fill="both", expand=True, padx=12, pady=10)
        items = tk.Listbox(row, bg=PANEL, fg=TEXT, font=(FONT, 10), width=25,
                           relief="flat", highlightthickness=1, highlightbackground=LINE)
        items.pack(side="left", fill="y", padx=(0, 8))
        preview = label(row, "사진을 선택하세요" if self.incidents else "아직 수신한 사진이 없습니다.",
                        anchor="center", bg=PANEL)
        preview.pack(side="right", fill="both", expand=True)
        choices = sorted(self.incidents.values(), key=lambda item: item["ts"], reverse=True)
        for item in choices:
            stamp = datetime.fromtimestamp(item["ts"]).strftime("%H:%M:%S")
            place = f"S{item['slot']}" if item.get("slot") else item.get("place") or "현장 사진"
            items.insert("end", f"  {stamp}  {place}")

        def choose(_event):
            selected = items.curselection()
            if not selected or not self.session:
                return
            index = selected[0]
            preview.configure(text="사진 받는 중…", image="")
            from queue import SimpleQueue
            result = SimpleQueue()
            self.session.photo(choices[index]["photo_url"], result.put)

            def show():
                if not window.winfo_exists() or items.curselection() != (index,):
                    return
                if result.empty():
                    window.after(80, show)
                    return
                raw = result.get_nowait()
                try:
                    if raw is None:
                        raise OSError
                    im = ImageOps.contain(Image.open(BytesIO(raw)).convert("RGB"),
                                          (max(preview.winfo_width()-10, 1), max(preview.winfo_height()-10, 1)))
                    preview.photo = ImageTk.PhotoImage(im)
                    preview.configure(text="", image=preview.photo)
                except (OSError, ValueError):
                    preview.configure(text="사진을 불러올 수 없습니다.", image="")
            show()

        items.bind("<<ListboxSelect>>", choose)

    def _window(self, title, size):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry(size)
        window.configure(bg=BG)
        window.transient(self.root)
        return window

    def close(self):
        if self.switching or not self._can_leave():
            return
        old, self.session = self.session, None
        if old is None:
            self.root.destroy()
            return
        old.close()
        self.switching = True
        self._event("연결을 종료하고 있습니다.")

        def wait_for_close():
            if old.thread.is_alive():
                self.root.after(65, wait_for_close)
            else:
                self.root.destroy()
        wait_for_close()


def main():
    configure_dpi()
    root = tk.Tk()
    try:
        Desktop(root)
    except (OSError, ValueError) as exc:
        messagebox.showerror("Digital Twin 시작 오류", str(exc), parent=root)
        root.destroy()
        return
    root.mainloop()


def configure_dpi():
    if os.name == "nt":
        # Draw at the display's native resolution on Windows with display scaling.
        ctypes.windll.shcore.SetProcessDpiAwareness(1)


if __name__ == "__main__":
    main()
