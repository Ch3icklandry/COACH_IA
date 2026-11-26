import math
import random
import statistics
import time

DURATION = 40.0
COUNTDOWN = 3.0
KINDS = {
    "full": ["duck", "lane", "handsup", "target", "target"],
    "upper": ["lane", "handsup", "target", "target"],
}
TARGET_SPOTS = [(0.2, 0.3), (0.8, 0.3), (0.5, 0.18), (0.25, 0.5), (0.75, 0.5)]
RECTS = {"duck": (0, 0, 1, 0.45), "handsup": (0.05, 0.5, 0.95, 0.62)}


def scale(t):
    return 0.15 + 0.85 * min(max(t, 0.0), 1.0)


class Game:
    def __init__(self, mode="full"):
        self.mode = mode if mode in KINDS else "full"
        self.phase = "idle"
        self.score = 0
        self.combo = 0
        self.obstacles = []
        self.events = []
        self.t0 = 0.0
        self.tp = 0.0
        self.last = None
        self.next_spawn = 0.0
        self.uid = 0
        self.calib = []
        self.bx = 0.5
        self.by = 0.35
        self.last_kind = None

    @property
    def mult(self):
        return 1 + min(4, self.combo // 3)

    def start(self):
        self.__init__(self.mode)
        self.phase = "countdown"
        self.t0 = time.monotonic()

    # ---------- conditions de réussite ----------
    def _cond(self, ob, f):
        if not f:
            return False
        k = ob["kind"]
        dx = f["sx"] - self.bx
        dy = f["sy"] - self.by
        if k == "duck":
            return dy > 0.12 or (f["knee"] is not None and f["knee"] < 125)
        if k == "lane":
            return dx > 0.07 if ob["side"] == "L" else dx < -0.07
        if k == "handsup":
            return f["wl"][1] < f["sy"] - 0.02 and f["wr"][1] < f["sy"] - 0.02
        return False

    def _hit_target(self, ob, f):
        s = scale(ob["t"])
        px = 0.5 + (ob["x"] - 0.5) * s
        py = 0.5 + (ob["y"] - 0.5) * s
        for w, v in ((f["wl"], f["wlv"]), (f["wr"], f["wrv"])):
            if v and math.hypot((w[0] - px) * f["asp"], w[1] - py) <= ob["r"] * s + 0.04:
                return True
        return False

    def _spawn(self):
        pool = [k for k in KINDS[self.mode] if k != self.last_kind] or KINDS[self.mode]
        kind = random.choice(pool)
        self.last_kind = kind
        self.uid += 1
        ob = {"id": self.uid, "kind": kind, "t": 0.0, "ok": False}
        if kind == "lane":
            side = random.choice("LR")
            ob["side"] = side
            ob["rect"] = (0, 0, 0.5, 1) if side == "L" else (0.5, 0, 1, 1)
        elif kind == "target":
            x, y = random.choice(TARGET_SPOTS)
            ob.update(x=x, y=y, r=0.09)
        else:
            ob["rect"] = RECTS[kind]
        self.obstacles.append(ob)

    def _step(self, f, dt_t):
        keep = []
        for ob in self.obstacles:
            ob["t"] += dt_t
            t = ob["t"]
            if ob["kind"] == "target":
                if f and 0.7 <= t <= 1.15 and self._hit_target(ob, f):
                    self.score += 20 * self.mult
                    self.combo += 1
                    self.events.append("bonus")
                    continue
                if t > 1.15:
                    continue
                keep.append(ob)
                continue
            if 0.88 <= t <= 1.08 and self._cond(ob, f):
                ob["ok"] = True
            if t > 1.08:
                if ob["ok"]:
                    self.score += 10 * self.mult
                    self.combo += 1
                    self.events.append("pass")
                else:
                    self.combo = 0
                    self.events.append("hit")
                continue
            keep.append(ob)
        self.obstacles = keep

    def update(self, f, now):
        self.events = []
        dt = 0.0 if self.last is None else min(now - self.last, 0.1)
        self.last = now

        if self.phase == "countdown":
            el = now - self.t0
            if f and el > COUNTDOWN - 1.5:
                self.calib.append((f["sx"], f["sy"]))
            if el >= COUNTDOWN:
                if self.calib:
                    self.bx = statistics.median(c[0] for c in self.calib)
                    self.by = statistics.median(c[1] for c in self.calib)
                self.phase = "playing"
                self.tp = now
                self.next_spawn = now + 0.6
        elif self.phase == "playing":
            el = now - self.tp
            if el >= DURATION:
                self.phase = "over"
                self.obstacles = []
            else:
                if now >= self.next_spawn:
                    self._spawn()
                    self.next_spawn = now + max(0.9, 1.6 - el * 0.015)
                approach = max(1.5, 2.4 - el * 0.02)
                self._step(f, dt / approach)
        return self.state(now)

    def state(self, now):
        cd = None
        left = DURATION
        if self.phase == "countdown":
            cd = max(1, math.ceil(COUNTDOWN - (now - self.t0)))
        elif self.phase == "playing":
            left = max(0.0, DURATION - (now - self.tp))
        elif self.phase == "over":
            left = 0.0
        obs = [{k: (round(v, 3) if isinstance(v, float) else v)
                for k, v in ob.items()} for ob in self.obstacles]
        return {
            "phase": self.phase, "countdown": cd, "time_left": round(left, 1),
            "score": self.score, "combo": self.combo, "mult": self.mult,
            "events": self.events, "obstacles": obs, "mode": self.mode,
        }