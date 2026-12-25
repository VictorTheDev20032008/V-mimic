"""
Quay video demo mọi tính năng đang chạy được của V-Mimic Studio (V-Mimic_Full_Demo.mp4)
---------------------------------------------------------------------------------------
Chương trình mở Studio thật bằng Chrome ẩn, bấm nút và gõ chữ thật, rồi ghi lại màn hình. Đoạn cuối về
gói thiết bị quay từ `benchmark_kit_prototype`, là bản thử trong mô phỏng, chưa có trong Studio.
Đoạn chờ lâu được tua nhanh và có ghi rõ trên hình.
Cảnh nói và chỉ tay dùng bàn tay dựng 3D làm webcam và câu nói giả lập (không qua micro), có ghi trên hình.

Nên chạy trong một bản sao của dự án, vì các lượt quay có ghi thêm kỹ năng vào kho và thư viện:
    .\\.venv\\Scripts\\python.exe -m src.record_feature_demo --out V-Mimic_Full_Demo.mp4
    ... --only station,kit      quay riêng vài phần để xem thử
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
import imageio.v2 as imageio
import numpy as np
import websockets
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CHROME = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]
PORT, CDP_PORT = 8791, 8792
FPS = 25
W, H, BAR = 1920, 1080, 132  # khung hình và dải phụ đề phía dưới
VIEW_W, VIEW_H, SCALE = 1280, 632, 1.5  # 1280 x 632 điểm ảnh CSS * 1.5 = 1920 x 948
INK, MINT, SOFT, AMBER = "#0B1221", "#34D399", "#CBD5E1", "#FDE68A"

CURSOR_JS = """
(() => {
  if (window.__cur) return;
  const c = document.createElement('div');
  c.style.cssText = 'position:fixed;left:640px;top:300px;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:rgba(253,230,138,.85);border:2px solid #0B1221;box-shadow:0 0 0 3px rgba(253,230,138,.35);z-index:99999;pointer-events:none;transition:left .45s ease,top .45s ease,transform .12s';
  document.body.appendChild(c); window.__cur = c;
  document.documentElement.style.scrollBehavior = 'smooth';
})()
"""


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf", size)


def bar(img: Image.Image, vi: str, en: str, note: str = "", speed: float = 1.0) -> Image.Image:
    """Dải phụ đề: tiếng Việt, tiếng Anh, nguồn hình và tốc độ tua."""
    d = ImageDraw.Draw(img)
    d.rectangle((0, H - BAR, W, H), fill=INK)
    d.text((40, H - BAR + 18), vi, font=_font(38, True), fill="#FFFFFF")
    d.text((40, H - BAR + 76), en, font=_font(25), fill=SOFT)
    d.text((W - 40, H - BAR + 82), note, font=_font(22), fill=AMBER, anchor="ra")
    if speed > 1:
        d.rounded_rectangle((W - 330, 24, W - 30, 78), 12, fill=AMBER)
        d.text((W - 180, 51), f"Tua nhanh ×{speed:g}", font=_font(28, True), fill=INK, anchor="mm")
    return img


def card(lines: list[tuple[str, int, str]], top: int = 230) -> np.ndarray:
    img = Image.new("RGB", (W, H), INK)
    d, y = ImageDraw.Draw(img), top
    for text, size, color in lines:
        d.multiline_text((150, y), text, font=_font(size, size >= 40), fill=color, spacing=12)
        y += int(size * 1.4) * (text.count("\n") + 1) + 24
    return np.asarray(img)


class Film:
    """Ghi thẳng ra file video, mọi phần nối tiếp nhau."""

    def __init__(self, path: Path) -> None:
        self.out = imageio.get_writer(str(path), fps=FPS, codec="libx264", quality=7, macro_block_size=8)
        self.n = 0
        self.chapters: list[tuple[float, str]] = []

    def add(self, frame: np.ndarray, times: int = 1) -> None:
        for _ in range(times):
            self.out.append_data(frame)
        self.n += times

    def chapter(self, name: str) -> None:
        self.chapters.append((self.n / FPS, name))

    def hold(self, frame: np.ndarray, sec: float) -> None:
        self.add(frame, int(sec * FPS))


class Browser:
    """Điều khiển Chrome qua giao thức gỡ lỗi và giữ lại các khung hình kèm thời điểm."""

    def __init__(self) -> None:
        self.frames: list[tuple[float, bytes]] = []
        # thời điểm, phụ đề Việt, Anh, tốc độ tua, vùng phóng to (điểm ảnh CSS), tên phần mới bắt đầu
        self.marks: list[tuple[float, str, str, float, tuple[float, ...] | None, str | None]] = []
        self._chapter: str | None = None
        self.mat_corners: list[tuple[float, float]] = []  # góc tấm lót trong hình webcam giả
        self._id = 0
        self._wait: dict[int, asyncio.Future[Any]] = {}

    async def open(self, url: str, flags: tuple[str, ...] = (), init_js: str = "") -> None:
        exe = next(p for p in CHROME if p.exists())
        self._profile = tempfile.TemporaryDirectory(prefix="vmimic_rec_", ignore_cleanup_errors=True)
        self.proc = subprocess.Popen(
            [str(exe), "--headless=new", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={self._profile.name}",
             "--no-first-run", "--hide-scrollbars", "--mute-audio", f"--window-size={VIEW_W},{VIEW_H}", *flags, "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        async with httpx.AsyncClient() as http:
            for _ in range(60):
                try:
                    tabs = (await http.get(f"http://127.0.0.1:{CDP_PORT}/json")).json()
                    break
                except httpx.HTTPError:
                    await asyncio.sleep(0.5)
        page = next(t for t in tabs if t["type"] == "page")
        self.ws = await websockets.connect(page["webSocketDebuggerUrl"], max_size=None)
        self._reader = asyncio.create_task(self._read())
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("Emulation.setDeviceMetricsOverride", width=VIEW_W, height=VIEW_H, deviceScaleFactor=SCALE, mobile=False)
        if init_js:
            await self.send("Page.addScriptToEvaluateOnNewDocument", source=init_js)
        await self.send("Page.navigate", url=url)
        await asyncio.sleep(3)
        await self.js(CURSOR_JS)
        await self.send("Page.startScreencast", format="jpeg", quality=92, maxWidth=W, maxHeight=H - BAR, everyNthFrame=1)

    async def _read(self) -> None:
        async for raw in self.ws:
            m = json.loads(raw)
            if "id" in m and m["id"] in self._wait:
                self._wait.pop(m["id"]).set_result(m)
            elif m.get("method") == "Page.screencastFrame":
                self.frames.append((time.monotonic(), base64.b64decode(m["params"]["data"])))
                asyncio.ensure_future(self.send("Page.screencastFrameAck", sessionId=m["params"]["sessionId"]))

    async def send(self, method: str, **params: Any) -> dict[str, Any]:
        self._id += 1
        fut = self._wait[self._id] = asyncio.get_running_loop().create_future()
        await self.ws.send(json.dumps({"id": self._id, "method": method, "params": params}))
        return (await fut).get("result", {})

    async def js(self, code: str) -> Any:
        r = await self.send("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"{code[:80]}: {r['exceptionDetails'].get('exception', {}).get('description', r['exceptionDetails'])}")
        return r["result"].get("value")

    # --- thao tác như người dùng ---
    def chapter(self, name: str) -> None:
        self._chapter = name  # bắt đầu ở câu phụ đề kế tiếp

    def say(self, vi: str, en: str, speed: float = 1.0, zoom: tuple[float, ...] | None = None) -> None:
        self.marks.append((time.monotonic(), vi, en, speed, zoom, self._chapter))
        self._chapter = None

    async def robot_view(self, sel: str = "#v10LiveImg") -> tuple[float, ...]:
        """Vùng cần phóng to để thấy rõ robot: rộng bằng khung hình robot, cùng tỷ lệ với màn hình quay."""
        q = f"document.querySelector({json.dumps(sel)})"
        await self.js(f"{q}.scrollIntoView({{block: 'center'}})")
        x, y, w, h = await self.js(f"(() => {{ const r = {q}.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }})()")
        vh = w * VIEW_H / VIEW_W
        return x, min(max(y + h / 2 - vh / 2, 0.0), VIEW_H - vh), x + w, min(max(y + h / 2 - vh / 2, 0.0), VIEW_H - vh) + vh

    async def point(self, sel: str) -> tuple[float, float]:
        q = json.dumps(sel)
        inside = f"(() => {{ const r = document.querySelector({q}).getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight - 10; }})()"
        if not await self.js(inside):
            await self.js(f"document.querySelector({q}).scrollIntoView({{block: 'center', behavior: 'smooth'}})")
            await asyncio.sleep(0.9)
        x, y = await self.js(
            f"(() => {{ const r = document.querySelector({q}).getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;"
            "__cur.style.left = x + 'px'; __cur.style.top = y + 'px'; return [x, y]; })()"
        )
        await asyncio.sleep(0.6)
        return x, y

    async def click(self, sel: str) -> None:
        x, y = await self.point(sel)
        await self.js("__cur.style.transform = 'scale(.65)'")
        for kind in ("mousePressed", "mouseReleased"):
            await self.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        await asyncio.sleep(0.15)
        await self.js("__cur.style.transform = ''")

    async def choose(self, sel: str, value: str) -> None:
        await self.point(sel)
        await self.js(
            f"(() => {{ const s = document.querySelector({json.dumps(sel)}); s.value = {json.dumps(value)}; if (s.value !== {json.dumps(value)}) throw Error('no option');"
            "s.dispatchEvent(new Event('change', {bubbles: true})); s.style.outline = '3px solid #FDE68A'; setTimeout(() => s.style.outline = '', 900); })()"
        )
        await asyncio.sleep(0.7)

    async def type(self, sel: str, text: str) -> None:
        await self.click(sel)
        await self.js(f"document.querySelector({json.dumps(sel)}).value = ''")
        for ch in text:
            await self.send("Input.insertText", text=ch)
            await asyncio.sleep(0.045)
        await asyncio.sleep(0.5)

    async def until(self, cond: str, limit: float = 120.0) -> None:
        end = time.monotonic() + limit
        while not await self.js(f"!!({cond})"):
            if time.monotonic() > end:
                raise TimeoutError(cond)
            await asyncio.sleep(0.15)

    async def top(self) -> None:
        await self.js("window.scrollTo({top: 0, behavior: 'smooth'})")
        await asyncio.sleep(0.8)

    def render(self, film: Film, note: str) -> None:
        """Dựng các khung hình đã giữ theo đúng thời gian thật, chia cho tốc độ tua của từng đoạn."""
        end = time.monotonic()
        i = 0
        full = (0.0, 0.0, float(VIEW_W), float(VIEW_H))
        box = full
        for k, (t0, vi, en, speed, zoom, chapter) in enumerate(self.marks):
            if chapter:
                film.chapter(chapter)
            start, goal = box, zoom or full
            t1 = self.marks[k + 1][0] if k + 1 < len(self.marks) else end
            last, shown = -1, None
            for j in range(int((t1 - t0) / speed * FPS)):
                t = t0 + j * speed / FPS
                while i + 1 < len(self.frames) and self.frames[i + 1][0] <= t:
                    i += 1
                u = min(1.0, j / (0.4 * FPS))  # phóng to hoặc thu nhỏ trong 0,4 giây
                moving = box != goal
                box = goal if u >= 1.0 else tuple(p + (q - p) * u * u * (3 - 2 * u) for p, q in zip(start, goal))
                if i != last or shown is None or moving:
                    page = Image.open(io.BytesIO(self.frames[i][1])).convert("RGB")
                    img = Image.new("RGB", (W, H), INK)
                    if page.size != (W, H - BAR) or box != full:
                        s = page.width / VIEW_W
                        page = page.resize((W, H - BAR), Image.LANCZOS, box=tuple(min(v * s, m) for v, m in zip(box, page.size * 2)))
                    img.paste(page, (0, 0))
                    shown, last = np.asarray(bar(img, vi, en, note, speed)), i
                film.add(shown)
        self.frames, self.marks = self.frames[-1:], []

    async def close(self) -> None:
        self._reader.cancel()
        await self.ws.close()
        self.proc.terminate()
        self.proc.wait(10)


# ---------------------------------------------------------------------------------------------
# Kịch bản
# ---------------------------------------------------------------------------------------------
MSG = "document.getElementById('v10StatusMsg').textContent"
TRACE = "document.getElementById('v10TraceBox').textContent"


async def _run(b: Browser, vi: str, en: str, want: str, limit: float = 150.0) -> None:
    """Bấm chạy, chờ robot xong, giữ hình kết quả. Sai kết quả thì dừng quay chứ không cắt ghép."""
    await b.js(f"{MSG} = ''")
    b.say(vi, en, zoom=await b.robot_view())
    await asyncio.sleep(0.8)
    await b.js("document.getElementById('btnV10Execute').click()")
    await b.until(f"/Hoàn tất|error|HTTP|Robot đang/.test({MSG})", limit)
    await asyncio.sleep(1.2)
    b.say(vi, en)
    got = await b.js(MSG)
    print("   ", vi, "->", got, flush=True)
    if want not in got:
        raise RuntimeError(f"expected {want!r}, got {got!r}")
    await b.js("document.getElementById('v10StatusMsg').scrollIntoView({block: 'center', behavior: 'smooth'})")
    await asyncio.sleep(2.6)


async def _reset(b: Browser, scenario: str, seed: int, arm: str | None = None) -> None:
    if await b.js("document.getElementById('v10Scenario').value") != scenario:
        await b.choose("#v10Scenario", scenario)
    if arm:
        await b.choose("#v10Embodiment", arm)
    await b.js(f"document.getElementById('v10Seed').value = {seed}")
    await b.click("#btnV10Reset")
    await b.until(f"/Đã reset/.test({MSG})")
    await asyncio.sleep(0.6)


async def station(b: Browser, film: Film) -> None:
    note = "Quay màn hình Studio · mô phỏng"
    b.chapter("Dạy một lần")
    b.say("1. Dạy một lần: chọn món đồ, khay và gõ câu mô tả", "Teach once: pick the item, the tray, and describe it")
    await b.click('[data-view="v10"]')
    await asyncio.sleep(1.5)
    await b.choose("#v10ObjSelect", "vnpt_modem")
    await b.type("#v10Instruction", "Đặt modem Wi-Fi vào khay đỏ bên trái, nhẹ tay")
    await b.click("#btnV10Teach")
    b.say("Studio tạo thao tác mẫu, học kỹ năng và tự kiểm định 5 lượt", "It generates a demo, learns the skill and validates it on 5 runs", 6)
    await b.until(f"/Đã học skill|error|HTTP/.test({MSG})", 240)
    if "5/5" not in await b.js(MSG):
        raise RuntimeError(await b.js(MSG))
    b.say("Đạt 5/5 mới được cấp nhãn VERIFIED và được phép chạy", "Only a skill that passes gets the VERIFIED label and may run")
    await b.top()
    await b.js("document.getElementById('v10StatusMsg').scrollIntoView({block: 'center', behavior: 'smooth'})")
    await asyncio.sleep(3.2)

    b.chapter("Bố cục mới, nhìn bằng camera")
    b.say("2. Đổi vị trí đồ và khay, robot nhìn bằng camera mô phỏng", "Move everything; the robot looks through a simulated camera")
    await _reset(b, "randomized", 3001)
    await _run(b, "2. Vị trí mới, robot tự tìm modem và đặt đúng khay đỏ", "New layout: it finds the modem and uses the red tray", "PASS")

    b.chapter("Đổi việc bằng tiếng Việt")
    b.say("3. Đổi việc bằng một câu tiếng Việt, không viết code", "Re-task it with one Vietnamese sentence, no code")
    await b.type("#v10ClarifyInput", "Từ nay luôn đặt vào khay xanh")
    await b.click("#btnV10ClarifySend")
    await b.until("!document.getElementById('v10ConfirmRow').classList.contains('hidden')")
    b.say("Câu này trái với bài đã dạy: robot hỏi lại, không đoán", "This contradicts the demo, so the robot asks instead of guessing")
    await asyncio.sleep(3.5)
    await b.click("#btnV10UseStated")
    b.say("Nhân viên chọn “Theo lời nói”, robot tự kiểm định lại quy tắc mới", "Staff choose “follow the command”; the new rule is re-validated", 4)
    await b.until(f"/Đã hiểu quy tắc/.test({MSG})", 180)
    await _reset(b, "randomized", 3002)
    await _run(b, "3. Robot đặt vào khay xanh, không cần dạy lại", "The robot now uses the blue tray, with no new demo", "PASS")

    b.chapter("Câu mâu thuẫn")
    b.say("4. Câu tự mâu thuẫn: robot dừng và hỏi", "A self-contradicting command: the robot stops and asks")
    await b.type("#v10ClarifyInput", "Đặt vào khay đỏ và khay xanh")
    await b.click("#btnV10ClarifySend")
    await asyncio.sleep(4.0)
    print("    mau thuan ->", await b.js(MSG), flush=True)
    b.say("Robot chỉ chạy lại khi quy tắc đã rõ và được kiểm định", "It runs again only once the rule is clear and re-validated", 4)
    await b.type("#v10ClarifyInput", "Đặt vào khay đỏ")
    await b.click("#btnV10ClarifySend")
    await b.until(f"/Đã hiểu quy tắc/.test({MSG})", 180)
    await asyncio.sleep(6.0)

    b.chapter("Sự cố giữa chừng")
    for seed, kind, vi, en in (
        (3108, "move_object", "5. Có người dịch modem khi robot đang tới: robot nhìn lại rồi gắp", "The modem is moved mid-approach: it looks again and picks it up"),
        (3004, "place_obstacle", "6. Có vật cản bất ngờ trên đường đi: robot tìm đường khác", "An obstacle appears mid-task: the robot finds another way"),
        (3005, "swap_trays", "7. Hai khay bị đổi chỗ giữa chừng: robot vẫn tìm đúng khay", "The trays are swapped mid-task: it still finds the right one"),
    ):
        b.say(vi, en)
        await _reset(b, "randomized", seed)
        await b.click(f'[data-dist="{kind}"]')
        await asyncio.sleep(0.8)
        await _run(b, vi, en, "PASS")
        await b.js("document.querySelector('[data-dist=\"clear_obstacle\"]').click()")
        await asyncio.sleep(0.3)

    b.chapter("An toàn")
    b.say("8. Tay người vào vùng làm việc: robot không được chạy", "A hand enters the work zone: the robot will not move")
    await _reset(b, "randomized", 3006)
    await b.click('[data-dist="human_on"]')
    await asyncio.sleep(1.2)
    await _run(b, "8. Tay người vào vùng làm việc: robot không được chạy", "A hand enters the work zone: the robot will not move", "SAFE_PAUSE_HUMAN")
    await b.click('[data-dist="human_off"]')
    b.say("9. Bấm dừng khẩn cấp khi robot đang chạy", "Emergency stop while the robot is moving")
    await _reset(b, "randomized", 3007)
    await b.js(f"{MSG} = ''")
    zoom = await b.robot_view()
    b.say("9. Bấm dừng khẩn cấp khi robot đang chạy", "Emergency stop while the robot is moving", zoom=zoom)
    await b.js("document.getElementById('btnV10Execute').click()")
    await asyncio.sleep(4.0)
    await b.js("document.querySelector('[data-dist=\"e_stop\"]').click()")
    b.say("9. Dừng khẩn cấp: robot đứng yên ngay, không nhận lệnh nữa", "Emergency stop: it freezes and accepts no further motion", zoom=zoom)
    await b.until(f"/Hoàn tất|error|HTTP/.test({MSG})", 60)
    print("    e-stop ->", await b.js(MSG), flush=True)
    if "ESTOP" not in await b.js(MSG):
        raise RuntimeError("E-stop did not stop the run")
    await asyncio.sleep(2.0)
    b.say("9. Dừng khẩn cấp: robot đứng yên ngay, không nhận lệnh nữa", "Emergency stop: it freezes and accepts no further motion")
    await b.js("document.getElementById('v10StatusMsg').scrollIntoView({block: 'center', behavior: 'smooth'})")
    await asyncio.sleep(3.0)
    await b.click('[data-dist="clear_estop"]')

    b.chapter("Cánh tay khác")
    b.say("10. Đổi sang cánh tay 6 bậc, dùng lại đúng kỹ năng đã dạy", "Switch to a 6-DOF arm and reuse the same skill")
    await _reset(b, "randomized", 3008, "compact_arm_6dof")
    await _run(b, "10. Cánh tay 6 bậc làm được, không cần dạy lại", "The 6-DOF arm does it with no new teaching", "PASS")
    b.render(film, note)


# Thay cho dịch vụ nhận giọng nói của trình duyệt: từng từ hiện ra như khi có người đang nói.
FAKE_SPEECH_JS = """
window.SpeechRecognition = window.webkitSpeechRecognition = class {
  start() { window.__mic = this; this.words = []; }
  abort() { window.__mic = null; }
  emit(isFinal) {
    const result = Object.assign([{ transcript: this.words.join(' ') }], { isFinal });
    this.onresult({ resultIndex: 0, results: [result] });
    if (isFinal) this.words = [];
  }
};
window.__say = async (text, end) => {
  for (const w of text.split(' ')) {
    window.__mic.words.push(w);
    window.__mic.emit(false);
    await new Promise((r) => setTimeout(r, 280));
  }
  if (end) window.__mic.emit(true);
};
"""
TALK_SEED = 3001


def hand_video(path: Path, seed: int, item: str, tray: str) -> list[tuple[float, float]]:
    """Webcam giả (MJPEG, lặp lại): tay chỉ vào `item`, rồi vào `tray`, trên tấm lót. Trả về 4 góc tấm lót trong hình."""
    import cv2

    from .vmimic_v10 import benchmark_talk_point as T
    from .vmimic_v10.station_commands import item_label, tray_label

    env = T.VNPTStationEnv(T.SceneConfig(seed=seed, randomize=True))
    objects, trays = T._layout(env, seed)
    env.close()
    hand = T.PointingHandScene()
    hand.set_webcam(np.array([0.0, -0.01, 0.62]), 0.05, 0.0)

    mm = 4  # điểm ảnh cho mỗi mm của tờ in
    w, h = int(1000 * T.SHEET_M[0]) * mm, int(1000 * T.SHEET_M[1]) * mm
    sheet = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(sheet)
    spots = [(tray_label(t), v["pos"], {"red": "#c62828", "blue": "#1565c0"}[v["color"]], 170) for t, v in trays.items()]
    spots += [(item_label(o), v["pos_xyz"], "#222222", 60) for o, v in objects.items()]
    for label, pos, colour, rad in spots:
        x, y = T.to_sheet(pos[0], pos[1])
        x, y = w / 2 + x * 1000 * mm, h / 2 - y * 1000 * mm
        d.ellipse((x - rad, y - rad, x + rad, y + rad), outline=colour, width=9)
        d.text((x, y - rad - 34), label, font=_font(44, True), fill=colour, anchor="mm")
    for n, (x, y) in enumerate(((40, 40), (w - 40, 40), (w - 40, h - 40), (40, h - 40)), 1):
        d.text((x, y), str(n), font=_font(60, True), fill="black", anchor="mm")
    corners = T.sheet_corners(hand)
    warp = cv2.getPerspectiveTransform(
        np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32), np.array(corners, np.float32) * np.array([T.W, T.H], np.float32)
    )
    printed = cv2.warpPerspective(np.asarray(sheet), warp, (T.W, T.H), flags=cv2.INTER_AREA, borderValue=(255, 255, 255)) / 255.0
    paper = int(np.flatnonzero(np.isclose(hand.model.geom_size[:, 2], 0.001))[0])

    away = np.array([0.05, -0.42])
    at = [away, np.array(T.to_sheet(*objects[item]["pos_xyz"][:2])), np.array(T.to_sheet(*trays[tray]["pos"][:2])), away]
    with open(path, "wb") as out:
        for a, b, still in zip(at, at[1:], (2.8, 3.0, 1.2)):
            for i in range(int(0.7 * 30) + int(still * 30)):
                u = min(1.0, i / (0.7 * 30))
                rgb = hand.picture(tuple(a + (b - a) * u * u * (3 - 2 * u)), 0.15, 0.6, 0.0)
                hand.renderer.enable_segmentation_rendering()
                hand.renderer.update_scene(hand.data, camera="webcam")
                on_paper = (hand.renderer.render()[:, :, 0] == paper).astype(np.float32)
                hand.renderer.disable_segmentation_rendering()
                m = cv2.GaussianBlur(on_paper, (0, 0), 1.0)[:, :, None]
                rgb = (rgb * (1 - m * (1 - printed))).astype(np.uint8)
                out.write(cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes())
    return corners


async def talk(b: Browser, film: Film) -> None:
    note = "Mô phỏng · bàn tay và giọng nói trong cảnh này là giả lập"
    reply = "document.getElementById('v10CommandReply').textContent"
    hint = "document.getElementById('v10PointHint').textContent"
    speak = lambda text, end=True: b.js(f"__say({json.dumps(text)}, {json.dumps(end)})")  # noqa: E731

    async def planned(want: str) -> None:
        await b.until("!document.getElementById('v10ApproveRow').classList.contains('hidden')", 15)
        got = await b.js(reply)
        print("    hiểu là ->", got, flush=True)
        if want not in got:
            raise RuntimeError(f"expected {want!r}, got {got!r}")
        await asyncio.sleep(2.2)

    async def run(vi: str, en: str) -> None:
        """Đồng ý bằng lời, rồi chờ robot làm xong."""
        await speak("đúng rồi")
        await asyncio.sleep(0.6)
        b.say(vi, en, zoom=await b.robot_view())
        await b.until(f"/Đã xong|chưa làm được|khẩn cấp\\.|[45]\\d\\d/.test({reply})", 150)
        await asyncio.sleep(1.0)
        print("    ->", await b.js(reply), flush=True)
        if "Đã xong" not in await b.js(reply):
            raise RuntimeError(await b.js(reply))
        await b.js("document.getElementById('v10CommandReply').scrollIntoView({block: 'center'})")

    b.chapter("Nói và chỉ tay")
    b.say("11. Dạy thêm một món: cục nguồn. Robot vẫn nhớ các món đã dạy", "Teach one more item: the power adapter", 5)
    await b.click('[data-view="v10"]')
    await asyncio.sleep(1.0)
    arm = await b.js("document.getElementById('v10Embodiment').options[0].value")
    await _reset(b, "randomized", TALK_SEED, arm)
    await b.choose("#v10ObjSelect", "power_adapter")
    await b.type("#v10Instruction", "Đặt cục nguồn vào khay đỏ")
    await b.js(f"{MSG} = ''")
    await b.click("#btnV10Teach")
    await b.until(f"/Đã học skill|error|HTTP/.test({MSG})", 240)
    if "5/5" not in await b.js(MSG):
        raise RuntimeError(await b.js(MSG))
    await _reset(b, "randomized", TALK_SEED)

    b.say("11. Webcam nhìn xuống tấm lót in sẵn: bấm 4 góc một lần", "The webcam looks at a printed mat; click its four corners once")
    await b.choose("#v10PointMode", "mat")
    await b.click("#btnV10Mic")
    await b.click("#btnV10Point")
    await b.until("document.getElementById('v10Webcam').readyState >= 2", 20)
    await b.js("document.getElementById('v10WebcamMarks').scrollIntoView({block: 'center'})")
    await asyncio.sleep(0.5)
    x, y, w, h = await b.js("(() => { const r = document.getElementById('v10WebcamMarks').getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")
    for u, v in b.mat_corners:
        await b.js(f"__cur.style.left = '{x + u * w}px'; __cur.style.top = '{y + v * h}px'")
        await asyncio.sleep(0.5)
        for kind in ("mousePressed", "mouseReleased"):
            await b.send("Input.dispatchMouseEvent", type=kind, x=x + u * w, y=y + v * h, button="left", clickCount=1)
    top, bottom = await b.js("[document.getElementById('v10Heard').getBoundingClientRect().top - 6, document.getElementById('v10Webcam').getBoundingClientRect().bottom + 6]")
    near = (x - 14, top, x - 14 + (bottom - top) * VIEW_W / VIEW_H, bottom)
    b.say("11. Vừa chỉ vừa nói: “Bỏ cái này vào đây”", "Point and say: “Put this one over here”", zoom=near)
    await b.until(f"/Tay đang ở ngoài|Chưa thấy/.test({hint})", 20)
    await b.until(f"/^Đang chỉ: Nguồn/.test({hint})", 20)
    await speak("bỏ cái này", False)
    await b.until(f"/^Đang chỉ: khay/.test({hint})", 20)
    await speak("vào đây")
    b.say("11. Robot nhắc lại điều nó hiểu và chờ đồng ý, chưa chạy", "It repeats what it understood and waits for approval", zoom=near)
    await planned("khay xanh")
    await b.js("document.getElementById('btnV10Point').click()")
    await run("11. Đồng ý xong robot mới chạy", "It only moves after approval")

    b.say("12. “Chuyển nó sang khay đỏ”", "“Move it to the red tray”")
    await speak("chuyển nó sang khay đỏ")
    await planned("khay đỏ")
    await run("12. Đổi việc bằng một câu nói, không viết code", "Re-tasked with one sentence, no code")
    b.say("13. “Làm ngược lại”", "“Now the other way round”")
    await speak("làm ngược lại")
    await planned("khay xanh")
    await run("13. Robot chuyển món vừa rồi về chỗ trước đó", "It moves the item back to where it was")

    b.say("14. Món chưa dạy thì robot từ chối và nói rõ lý do", "It refuses an item it was never taught")
    await speak("chuyển hộp sim sang khay đỏ")
    await b.until(f"/chưa được dạy/.test({reply})", 15)
    await asyncio.sleep(3.0)

    b.say("15. Nói “dừng” khi robot đang chạy", "Say “stop” while the robot is moving")
    await speak("chuyển nó sang khay đỏ")
    await planned("khay đỏ")
    await speak("đúng rồi")
    b.say("15. Nói “dừng” khi robot đang chạy", "Say “stop” while the robot is moving", zoom=await b.robot_view())
    await asyncio.sleep(3.0)
    await speak("dừng lại", False)
    await b.until(f"/khẩn cấp/.test({reply}) && !/Nói/.test({reply})", 15)
    b.say("15. Nghe chữ “dừng” là robot dừng khẩn cấp ngay", "The word “stop” triggers the emergency stop at once", zoom=await b.robot_view())
    await asyncio.sleep(2.5)
    print("    dung ->", await b.js(reply), flush=True)
    b.say("15. Nghe chữ “dừng” là robot dừng khẩn cấp ngay", "The word “stop” triggers the emergency stop at once")
    await b.js("document.getElementById('v10CommandReply').scrollIntoView({block: 'center'})")
    await asyncio.sleep(2.5)
    await b.click('[data-dist="clear_estop"]')
    await b.click("#btnV10Mic")
    b.render(film, note)


async def research(b: Browser, film: Film) -> None:
    note = "Quay màn hình Studio · mô phỏng"
    film.hold(card([
        ("Phần nghiên cứu nền", 60, MINT),
        ("Bàn tay robot 5 ngón và công cụ tạo dữ liệu dạy robot", 40, "#FFFFFF"),
        ("Research base: five-finger robot hands and robot training data", 28, SOFT),
    ], 360), 3.0)
    b.chapter("Bàn tay 5 ngón")
    b.marks.clear()
    b.say("16. Studio Capture: hai bàn tay robot 48 bậc (chế độ demo, không cần camera)", "Two 48-DOF robot hands, demo mode without a camera")
    await b.click('[data-view="capture"]')
    await b.click("#btnDemoLive")
    await b.until("!document.getElementById('btnRecord').disabled", 60)
    zoom = await b.robot_view("#liveStage")
    b.say("16. Studio Capture: hai bàn tay robot 48 bậc (chế độ demo, không cần camera)", "Two 48-DOF robot hands, demo mode without a camera", zoom=zoom)
    await asyncio.sleep(5.0)
    b.say("17. Ghi lại một thao tác", "Record a movement", zoom=zoom)
    await b.js("document.getElementById('btnRecord').click()")
    await asyncio.sleep(5.0)
    await b.js("document.getElementById('btnStopRecord').click()")
    await b.until("!document.getElementById('skillFactoryPanel').classList.contains('hidden')", 60)
    b.say("18. Mô tả bằng một câu, phần mềm sửa thao tác rồi chạy thử 30 lượt", "Describe it in one sentence; the software repairs it and runs 30 trials")
    await b.click('[data-voice^="Vẫy tay"]')
    await asyncio.sleep(1.0)
    await b.click("#btnRunSkillFactory")
    await b.point("#sfProgressWrap")
    b.say("18. Mô tả bằng một câu, phần mềm sửa thao tác rồi chạy thử 30 lượt", "Describe it in one sentence; the software repairs it and runs 30 trials", 4)
    await b.until("!document.getElementById('sfDoneBar').classList.contains('hidden')", 240)
    b.say("Kết quả chạy thử và tệp dữ liệu tải về", "Trial results and a downloadable dataset")
    print("    factory ->", await b.js("document.getElementById('sfDoneSummary').textContent"), flush=True)
    await b.point("#sfDoneBar")
    await asyncio.sleep(3.0)
    b.chapter("Thư viện và dữ liệu")
    b.say("19. Thư viện: so sánh trước và sau khi sửa, kỹ năng đã nhớ", "Library: before and after repair, remembered skills")
    await b.click("#btnSfOpenLib")
    await asyncio.sleep(3.0)
    await b.js("document.getElementById('userLibraryGrid').scrollIntoView({block: 'start', behavior: 'smooth'})")
    await asyncio.sleep(4.0)
    b.say("20. Đóng gói dữ liệu theo chuẩn LeRobot để huấn luyện robot khác", "Export a LeRobot-format dataset for training other robots")
    await b.js("window.scrollTo(0, 0)")
    await b.click('[data-view="export"]')
    await b.click("#btnExportLerobot")
    await b.until("!document.getElementById('btnDownloadZip').classList.contains('hidden')", 120)
    await asyncio.sleep(3.0)
    b.render(film, note)


def kit(film: Film) -> None:
    """Bản thử gói thiết bị: ba món vào một hộp, rồi trả về chỗ cũ. Quay thẳng từ mô phỏng."""
    from .vmimic_v10 import benchmark_kit_prototype as K

    names = {"vnpt_modem": "Modem", "cable_pack": "Hộp cáp", "power_adapter": "Nguồn 12V"}
    note = "Bản thử trong mô phỏng, chưa có trong Studio"
    film.hold(card([
        ("Bản thử cho Vòng 2", 60, MINT),
        ("Xếp nhiều món thành một gói, rồi làm ngược lại", 44, "#FFFFFF"),
        ("Round 2 prototype: pack a kit, then undo it", 28, SOFT),
        ("Phần này mới chạy trong mô phỏng, bằng lệnh có sẵn.\nChưa tạo được gói bằng cách nói và chỉ tay.", 32, AMBER),
        ("Simulation only, scripted. Kits cannot be created by speaking and pointing yet.", 26, SOFT),
    ]), 5.0)
    film.chapter("Gói thiết bị (bản thử)")
    with K.kit_mode():
        # headless: cỡ hình lớn hơn mặc định phải đặt trước khi bộ vẽ hình được tạo ở lần vẽ đầu tiên
        env = K.KitStationEnv(K.kit_scene(7400, headless=True, camera_width=1240, camera_height=930))
        env.model.vis.global_.offwidth, env.model.vis.global_.offheight = 1240, 948
        done: dict[str, bool] = dict.fromkeys(K.KIT_ITEMS, False)
        text = ["", ""]
        real, count = env.step_eef, [0]

        def shot() -> np.ndarray:
            img = Image.new("RGB", (W, H), INK)
            img.paste(Image.fromarray(env.render_rgb("hero_cam")).crop((0, 0, 1240, 930)), (0, 9))
            img.paste(Image.fromarray(env.render_rgb("overhead_cam")).resize((640, 480), Image.LANCZOS), (1260, 9))
            d = ImageDraw.Draw(img)
            d.text((1270, 510), "Nhìn từ trên xuống", font=_font(24), fill=SOFT)
            d.text((1270, 575), "Gói Gia đình", font=_font(40, True), fill="#FFFFFF")
            for i, o in enumerate(K.KIT_ITEMS):
                y = 650 + 62 * i
                d.rounded_rectangle((1272, y, 1312, y + 40), 8, outline=MINT, width=3, fill=MINT if done[o] else INK)
                if done[o]:
                    d.line((1281, y + 21, 1289, y + 30, 1303, y + 11), fill=INK, width=5)
                d.text((1332, y - 3), names[o], font=_font(32), fill="#FFFFFF")
            return np.asarray(bar(img, *text, note, 2))

        def step(*a: Any, **k: Any) -> Any:
            r = real(*a, **k)
            count[0] += 1
            if count[0] % 4 == 0:  # 4 nhịp 0,02 s cho mỗi khung 0,04 s: nhanh gấp đôi
                film.add(shot())
            return r

        env.step_eef = step  # type: ignore[method-assign]
        try:
            seen = K.look(env, "PRIVILEGED_SIM")
            text[:] = ["21. Robot xếp ba món vào một hộp, mỗi món chỉ được dạy riêng một lần", "Three items into one box; each was taught once, on its own"]
            film.hold(shot(), 1.5)
            real_go = K.KitExecutive.go

            def go(self: Any, obj_id: str, name: str, *a: Any) -> Any:
                tr = real_go(self, obj_id, name, *a)
                if not tr.passed:
                    raise RuntimeError(f"kit video failed at {obj_id}: {tr.failures_detected}")
                done[obj_id] = name == "slot"
                film.hold(shot(), 0.4)
                return tr

            K.KitExecutive.go = go  # type: ignore[method-assign]
            try:
                K.pack(env, seen, "PRIVILEGED_SIM")
                film.hold(shot(), 1.5)
                film.chapter("Làm ngược lại (bản thử)")
                text[:] = ["22. Khách hủy gói: robot trả từng món về đúng chỗ cũ", "The customer cancels: every item goes back to its own place"]
                film.hold(shot(), 1.5)
                K.put_back(env, seen, "PRIVILEGED_SIM")
                film.hold(shot(), 1.5)
            finally:
                K.KitExecutive.go = real_go  # type: ignore[method-assign]
        finally:
            env.close()


def intro(film: Film) -> None:
    film.chapter("Mở đầu")
    film.hold(card([
        ("V-Mimic Studio", 84, MINT),
        ("Dạy robot một lần, đổi việc bằng lời nói", 52, "#FFFFFF"),
        ("Teach a robot once, re-task it by talking", 32, SOFT),
        ("Mọi hình ảnh quay từ phần mềm và mô phỏng, chưa phải robot thật.\nAll footage is software and simulation, not a physical robot.", 28, AMBER),
    ]), 4.5)


def outro(film: Film) -> None:
    res = ROOT / "outputs" / "v10_1_benchmarks"
    two = json.loads((res / "two_way_results.json").read_text(encoding="utf-8"))["summary"]
    kits = json.loads((res / "kit_prototype_results.json").read_text(encoding="utf-8"))["summary"]
    upset = json.loads((res / "disturbed_results.json").read_text(encoding="utf-8"))["summary"]
    pointed = json.loads((res / "talk_point_results.json").read_text(encoding="utf-8"))
    aims = [pointed["pointing_at_item"], pointed["pointing_at_tray"]]
    tally = {key: sum(v[key] for v in aims) for key in ("right", "wrong", "not_seen", "n")}
    a, c = two["privileged_7dof"]["all_legs"], two["camera_7dof"]["all_legs"]
    k, kc = kits["privileged_7dof"], kits["camera_7dof"]
    film.chapter("Kết quả")
    row = lambda x: f"{x['ok']}/{x['n']}"  # noqa: E731
    film.hold(card([
        ("Kết quả đo trong mô phỏng", 52, "#FFFFFF"),
        ("Measured in simulation, on layouts never used for tuning. Known positions | simulated camera", 26, SOFT),
        ("Biết trước vị trí  |  nhìn bằng camera", 30, SOFT),
        (f"{row(a)}  |  {row(c)}   chuyển từng món vào đúng khay", 38, MINT),
        (f"{row(upset['privileged']['placed'])}  |  {row(upset['camera']['placed'])}   vẫn xong khi bị quấy giữa chừng; còn lại tự dừng", 38, MINT),
        (f"{row(k['full_kits'])}  |  {row(kc['full_kits'])}   xếp đủ gói ba món (bản thử)", 38, MINT),
        (f"{row(k['full_returns'])}  |  {row(kc['full_returns'])}   trả cả ba món về chỗ cũ (bản thử)", 38, MINT),
        (f"{tally['right']}/{tally['n']}   chỉ tay trúng món, trúng khay; {tally['not_seen']} lần không đọc được tay, {tally['wrong']} lần nhầm (tay dựng 3D)", 38, MINT),
        ("Chưa làm: robot thật, giọng nói và bàn tay người thật, nối API VNPT thật, tạo gói bằng lời và chỉ tay.", 30, AMBER),
        ("Single moves; runs disturbed midway; full kits packed; full kits returned; pointing with a rendered hand.\n"
         "Not done yet: robot hardware, real voices and hands, live VNPT API, creating kits by speaking and pointing.", 24, SOFT),
    ], 70), 11.0)


async def main_async(a: argparse.Namespace) -> None:
    parts = a.only.split(",") if a.only else ["intro", "station", "talk", "research", "kit", "outro"]
    film = Film(Path(a.out))
    server, b = None, None
    try:
        if {"station", "talk", "research"} & set(parts):
            log = open(Path(a.out).with_suffix(".server.log"), "w", encoding="utf-8")
            server = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "src.studio_server:app", "--host", "127.0.0.1", "--port", str(PORT)],
                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            )
            async with httpx.AsyncClient(timeout=60) as http:
                for _ in range(120):
                    try:
                        await http.get(f"http://127.0.0.1:{PORT}/health")
                        await http.get(f"http://127.0.0.1:{PORT}/api/v10/frame.jpg")
                        break
                    except httpx.HTTPError:
                        await asyncio.sleep(1)
            b = Browser()
            flags: tuple[str, ...] = ()
            if "talk" in parts:
                webcam = Path(a.out).resolve().with_suffix(".webcam.mjpeg")
                b.mat_corners = hand_video(webcam, TALK_SEED, "power_adapter", "tray_blue")
                flags = ("--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-video-capture={webcam}")
            await b.open(f"http://127.0.0.1:{PORT}/", flags, FAKE_SPEECH_JS if flags else "")
        for name in parts:
            print("==", name, flush=True)
            if name in ("station", "talk", "research"):
                await globals()[name](b, film)
            else:
                globals()[name](film)
    finally:
        if b is not None:
            await b.close()
        if server is not None:
            server.terminate()
        film.out.close()
    print(f"{a.out}: {film.n / FPS:.0f} s")
    for t, name in film.chapters:
        print(f"  {int(t // 60)}:{int(t % 60):02d}  {name}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="V-Mimic_Full_Demo.mp4")
    p.add_argument("--only", default="")
    asyncio.run(main_async(p.parse_args()))


if __name__ == "__main__":
    main()
