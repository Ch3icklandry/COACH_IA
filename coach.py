import math
from geometry import angle, dist

DEFAULT_LABELS = {"haut": "Position haute", "descente": "Descente",
                  "bas": "Point bas", "remontee": "Remontée"}

EXERCISES = {
    "squat": {
        "label": "Squats",
        "joints": ((23, 25, 27), (24, 26, 28)),  # hanche-genou-cheville
        "up": 160, "start": 145, "perfect": 100, "fix": 125,
        "fix_msg": "Descends plus bas",
    },
    "pushup": {
        "label": "Pompes",
        "joints": ((11, 13, 15), (12, 14, 16)),  # épaule-coude-poignet
        "up": 155, "start": 140, "perfect": 95, "fix": 120,
        "fix_msg": "Descends la poitrine plus bas",
    },
    "pullup": {
        "label": "Tractions",
        "joints": ((11, 13, 15), (12, 14, 16)),
        "up": 150, "start": 135, "perfect": 70, "fix": 100,
        "fix_msg": "Monte le menton plus haut",
        "labels": {"haut": "Bras tendus", "descente": "Traction",
                   "bas": "Menton en haut", "remontee": "Retour"},
    },
}


def posture_tip(key, pts, vis, side):
    k = 0 if side[0] in (11, 23) else 1
    sh, hp, an = 11 + k, 23 + k, 27 + k
    if key == "squat":
        if vis[sh] > 0.5 and vis[hp] > 0.5:
            torso = dist(pts[sh], pts[hp])
            if torso > 0:
                if abs(pts[11][0] - pts[12][0]) > 0.6 * torso:
                    return "Place-toi de profil"
                lean = math.degrees(math.atan2(abs(pts[sh][0] - pts[hp][0]),
                                               abs(pts[sh][1] - pts[hp][1])))
                if lean > 55:
                    return "Redresse le buste"
    elif key == "pushup":
        if min(vis[sh], vis[hp], vis[an]) > 0.5:
            a = angle(pts[sh], pts[hp], pts[an])
            if a is not None and a < 160:
                return "Aligne le dos et les jambes"
    return None


class Coach:
    def __init__(self, exercise="squat"):
        self.set_exercise(exercise)

    def set_exercise(self, key):
        self.key = key if key in EXERCISES else "squat"
        self.cfg = EXERCISES[self.key]
        self.reset()

    def reset(self):
        self.perfect = self.fix = self.incomplete = 0
        self.phase = "haut"
        self.in_rep = False
        self.min_angle = 180.0
        self.smooth = None
        self.prev = None
        self.rep_frames = 0
        self.rep_id = 0
        self.last_rep = None
        self.msg = None
        self.tip = None
        self.angle = None
        self.joint = None
        self.depth = 0
        self.feedback = "Place-toi face à la caméra"

    @property
    def reps(self):
        return self.perfect + self.fix + self.incomplete

    def _finish(self):
        cfg = self.cfg
        if self.rep_frames < 3 or self.min_angle > cfg["start"] - 10:
            return
        m = self.min_angle
        if m <= cfg["perfect"]:
            q, self.msg = "perfect", "Parfaite !"
            self.perfect += 1
        elif m <= cfg["fix"]:
            q, self.msg = "fix", "À corriger : " + cfg["fix_msg"]
            self.fix += 1
        else:
            q, self.msg = "incomplete", "Non complète : amplitude insuffisante"
            self.incomplete += 1
        self.rep_id += 1
        self.last_rep = {"id": self.rep_id, "n": self.reps, "quality": q}

    def update(self, pts, vis):
        cfg = self.cfg
        v, side = max(((min(vis[i] for i in s), s) for s in cfg["joints"]),
                      key=lambda x: x[0])
        if v < 0.5:
            self.angle = None
            self.joint = None
            self.tip = None
            self.feedback = "Cadre-toi : articulations non visibles"
            return self.snapshot()

        raw = angle(pts[side[0]], pts[side[1]], pts[side[2]])
        if raw is None:
            return self.snapshot()
        self.smooth = raw if self.smooth is None else 0.5 * raw + 0.5 * self.smooth
        a = self.smooth
        prev = self.prev if self.prev is not None else a
        up, start, perfect, fix = cfg["up"], cfg["start"], cfg["perfect"], cfg["fix"]

        if not self.in_rep:
            if a >= up:
                self.phase = "haut"
            elif a < start:
                self.in_rep = True
                self.min_angle = a
                self.rep_frames = 0
                self.phase = "descente"
                self.msg = None
        else:
            self.rep_frames += 1
            self.min_angle = min(self.min_angle, a)
            if a >= up:
                self._finish()
                self.in_rep = False
                self.phase = "haut"
            elif (self.min_angle <= fix and a <= self.min_angle + 8
                  and abs(a - prev) <= 1.5):
                self.phase = "bas"
            elif a > prev + 1.5:
                self.phase = "remontee"
            elif a < prev - 1.5:
                self.phase = "descente"
        self.prev = a

        self.angle = round(a)
        self.joint = list(side)
        self.depth = int(max(0, min(100, (up - a) / (up - perfect) * 100)))
        self.tip = posture_tip(self.key, pts, vis, side)
        self.feedback = self.tip or self.msg or "Prêt : lance l'exercice"
        return self.snapshot()

    def no_person(self):
        self.angle = None
        self.joint = None
        self.tip = None
        self.feedback = "Aucune personne détectée"
        return self.snapshot()

    def snapshot(self):
        labels = self.cfg.get("labels", DEFAULT_LABELS)
        return {
            "exercise": self.key, "label": self.cfg["label"],
            "reps": self.reps, "perfect": self.perfect,
            "fix": self.fix, "incomplete": self.incomplete,
            "phase": self.phase, "phase_label": labels[self.phase],
            "angle": self.angle, "joint": self.joint, "depth": self.depth,
            "feedback": self.feedback, "tip": self.tip,
            "last_rep": self.last_rep,
        }