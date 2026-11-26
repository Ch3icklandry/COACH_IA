import asyncio
import json
import threading
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from pydantic import BaseModel

from coach import Coach
from game import Game
from geometry import angle

BASE = Path(__file__).parent
MODEL_PATH = BASE / "pose_landmarker_lite.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task")
LB_PATH = BASE / "leaderboard.json"
lb_lock = threading.Lock()

if not MODEL_PATH.exists():
    print("Téléchargement du modèle MediaPipe...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

app = FastAPI()
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


# ---------------- Leaderboard ----------------
def load_lb():
    try:
        return json.loads(LB_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def today():
    return time.strftime("%Y-%m-%d")


class ScoreIn(BaseModel):
    name: str
    score: int
    mode: str = "full"


@app.get("/api/leaderboard")
def get_lb():
    rows = [e for e in load_lb() if e.get("date") == today()]
    rows.sort(key=lambda e: -e["score"])
    return rows[:10]


@app.post("/api/leaderboard")
def post_lb(s: ScoreIn):
    entry = {
        "name": s.name.strip()[:16] or "Anonyme",
        "score": max(0, min(s.score, 99999)),
        "mode": s.mode,
        "date": today(),
    }
    with lb_lock:
        data = load_lb()
        data.append(entry)
        LB_PATH.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return get_lb()


# ---------------- Session temps réel ----------------
def game_feats(norm, vis, pts, asp):
    if vis[11] < 0.5 or vis[12] < 0.5:
        return None
    knees = []
    for hip, kn, an in ((23, 25, 27), (24, 26, 28)):
        if min(vis[hip], vis[kn], vis[an]) > 0.5:
            a = angle(pts[hip], pts[kn], pts[an])
            if a is not None:
                knees.append(a)
    return {
        "ok": True,
        "sx": (norm[11][0] + norm[12][0]) / 2,
        "sy": (norm[11][1] + norm[12][1]) / 2,
        "knee": min(knees) if knees else None,
        "wl": norm[15], "wr": norm[16],
        "wlv": vis[15] > 0.3, "wrv": vis[16] > 0.3,
        "asp": asp,
    }


class Session:
    def __init__(self):
        opts = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.PoseLandmarker.create_from_options(opts)
        self.mode = "coach"
        self.coach = Coach("squat")
        self.game = Game("full")
        self.t0 = time.monotonic()
        self.last_ts = -1

    def close(self):
        try:
            self.landmarker.close()
        except Exception:
            pass

    def handle(self, m):
        t = m.get("type")
        if t == "config":
            new_mode = m.get("mode", "coach")
            gm = m.get("game_mode", "full")
            if new_mode != self.mode or gm != self.game.mode:
                self.game = Game(gm)
            self.mode = new_mode
            ex = m.get("exercise", "squat")
            if ex != self.coach.key:
                self.coach.set_exercise(ex)
        elif t == "reset":
            self.coach.reset()
            self.game = Game(self.game.mode)
        elif t == "start_game":
            self.game.start()

    def process(self, jpg: bytes):
        out = {"landmarks": None}
        img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return out
        img = cv2.flip(img, 1)  # effet miroir
        h, w = img.shape[:2]
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        ts = int((time.monotonic() - self.t0) * 1000)
        if ts <= self.last_ts:
            ts = self.last_ts + 1
        self.last_ts = ts
        res = self.landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)

        norm = vis = pts = None
        if res.pose_landmarks:
            lms = res.pose_landmarks[0]
            norm = [(l.x, l.y) for l in lms]
            vis = [l.visibility for l in lms]
            pts = [(x * w, y * h) for x, y in norm]
            out["landmarks"] = [[round(x, 4), round(y, 4), round(v, 2)]
                                for (x, y), v in zip(norm, vis)]

        if self.mode == "coach":
            out["coach"] = (self.coach.update(pts, vis) if pts
                            else self.coach.no_person())
        else:
            feats = game_feats(norm, vis, pts, w / h) if pts else None
            out["game"] = self.game.update(feats, time.monotonic())
        return out


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    s = Session()
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                t = time.perf_counter()
                out = await asyncio.to_thread(s.process, msg["bytes"])
                out["ms"] = round((time.perf_counter() - t) * 1000)
                await ws.send_text(json.dumps(out))
            elif msg.get("text"):
                s.handle(json.loads(msg["text"]))
    except WebSocketDisconnect:
        pass
    finally:
        s.close()