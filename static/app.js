"use strict";
const $ = (id) => document.getElementById(id);
const video = $("video"), canvas = $("canvas"), ctx = canvas.getContext("2d");
const grab = document.createElement("canvas"), gctx = grab.getContext("2d");

const BONES = [[11,12],[11,13],[13,15],[12,14],[14,16],[11,23],[12,24],[23,24],
               [23,25],[25,27],[24,26],[26,28],[27,29],[29,31],[27,31],
               [28,30],[30,32],[28,32],[0,11],[0,12]];
const JOINTS = [0,11,12,13,14,15,16,23,24,25,26,27,28];
const QUAL = { perfect: "parfaite", fix: "à corriger", incomplete: "non complète" };
const COLORS = { duck: "#ff3d81", lane: "#ff5252", handsup: "#ffab00", target: "#ffe600" };

let ws = null, waiting = false, sentAt = 0, last = null, stream = null;
let mode = "coach", flash = null;
let lastRepId = 0, lastTip = null, lastTipAt = 0, prevPhase = "idle";

// ---------- Voix ----------
function say(text) {
  if (!$("voice").checked || !("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "fr-FR";
  speechSynthesis.speak(u);
}

// ---------- WebSocket ----------
function send(obj) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj)); }
function sendConfig() {
  send({ type: "config", mode, exercise: $("exercise").value, game_mode: $("gameMode").value });
}
function connect() {
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  ws.onopen = () => { waiting = false; sendConfig(); $("status").textContent = "Connecté"; };
  ws.onmessage = (e) => {
    waiting = false;
    last = JSON.parse(e.data);
    if (last.coach) updateCoach(last.coach);
    if (last.game) updateGame(last.game);
    $("status").textContent = `Connecté · ${last.ms} ms`;
  };
  ws.onclose = () => { waiting = false; $("status").textContent = "Déconnecté, reconnexion…"; setTimeout(connect, 1500); };
}

// ---------- Caméra ----------
async function listCameras() {
  const devs = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
  const sel = $("camera");
  const current = stream && stream.getVideoTracks()[0].getSettings().deviceId;
  sel.innerHTML = "";
  devs.forEach((d, i) => {
    const o = document.createElement("option");
    o.value = d.deviceId;
    o.textContent = d.label || `Caméra ${i + 1}`;
    if (d.deviceId === current) o.selected = true;
    sel.appendChild(o);
  });
}
async function startCamera(deviceId) {
  if (stream) stream.getTracks().forEach((t) => t.stop());
  stream = await navigator.mediaDevices.getUserMedia({
    video: { deviceId: deviceId ? { exact: deviceId } : undefined, width: { ideal: 640 }, height: { ideal: 480 } },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  grab.width = 480;
  grab.height = Math.round(480 * canvas.height / canvas.width);
  await listCameras();
}

// ---------- Boucle ----------
function sendFrame() {
  gctx.drawImage(video, 0, 0, grab.width, grab.height);
  waiting = true;
  sentAt = performance.now();
  grab.toBlob((b) => {
    if (!b) { waiting = false; return; }
    b.arrayBuffer().then((buf) => {
      if (ws && ws.readyState === 1) ws.send(buf); else waiting = false;
    });
  }, "image/jpeg", 0.6);
}
function loop() {
  if (video.readyState >= 2) {
    draw();
    if (waiting && performance.now() - sentAt > 2000) waiting = false;
    if (ws && ws.readyState === 1 && !waiting) sendFrame();
  }
  requestAnimationFrame(loop);
}

// ---------- Dessin ----------
function draw() {
  const W = canvas.width, H = canvas.height;
  ctx.save();
  ctx.scale(-1, 1);
  ctx.drawImage(video, -W, 0, W, H);
  ctx.restore();
  ctx.fillStyle = "rgba(0,0,0,.25)";
  ctx.fillRect(0, 0, W, H);

  if (last && last.landmarks) drawSkeleton(last.landmarks);
  if (mode === "coach" && last && last.coach) drawAngle(last.coach);
  if (mode === "game" && last && last.game) drawGame(last.game);
  if (flash && performance.now() < flash.until) {
    ctx.lineWidth = 10;
    ctx.strokeStyle = flash.type === "hit" ? "#ff4d6d" : "#2ee59d";
    ctx.strokeRect(5, 5, W - 10, H - 10);
  }
}
function drawSkeleton(lms) {
  const W = canvas.width, H = canvas.height;
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(0,224,255,.9)";
  for (const [a, b] of BONES) {
    const A = lms[a], B = lms[b];
    if (A[2] < 0.4 || B[2] < 0.4) continue;
    ctx.beginPath(); ctx.moveTo(A[0] * W, A[1] * H); ctx.lineTo(B[0] * W, B[1] * H); ctx.stroke();
  }
  ctx.fillStyle = "#fff";
  for (const i of JOINTS) {
    const p = lms[i];
    if (p[2] < 0.4) continue;
    ctx.beginPath(); ctx.arc(p[0] * W, p[1] * H, 4, 0, Math.PI * 2); ctx.fill();
  }
}
function drawAngle(c) {
  if (!c.joint || !last.landmarks) return;
  const W = canvas.width, H = canvas.height;
  const [a, b, d] = c.joint.map((i) => last.landmarks[i]);
  const col = c.depth >= 100 ? "#2ee59d" : "#ffb020";
  ctx.lineWidth = 6; ctx.strokeStyle = col;
  ctx.beginPath();
  ctx.moveTo(a[0] * W, a[1] * H); ctx.lineTo(b[0] * W, b[1] * H); ctx.lineTo(d[0] * W, d[1] * H);
  ctx.stroke();
  ctx.font = "bold 26px system-ui"; ctx.lineWidth = 4;
  ctx.strokeStyle = "#000"; ctx.fillStyle = col;
  const txt = c.angle + "°";
  ctx.strokeText(txt, b[0] * W + 12, b[1] * H - 12);
  ctx.fillText(txt, b[0] * W + 12, b[1] * H - 12);
}

// Projection "tunnel" : même formule que le serveur (game.scale)
const sc = (t) => 0.15 + 0.85 * Math.min(Math.max(t, 0), 1);
function drawGame(g) {
  const W = canvas.width, H = canvas.height;
  const upper = $("gameMode").value === "upper";
  const obs = [...g.obstacles].sort((a, b) => a.t - b.t);
  for (const ob of obs) {
    const s = sc(ob.t);
    const col = COLORS[ob.kind];
    ctx.globalAlpha = 0.25 + 0.5 * Math.min(ob.t, 1);
    if (ob.kind === "target") {
      const px = (0.5 + (ob.x - 0.5) * s) * W, py = (0.5 + (ob.y - 0.5) * s) * H;
      const r = ob.r * s * H;
      ctx.fillStyle = col;
      ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1; ctx.lineWidth = 3; ctx.strokeStyle = "#fff"; ctx.stroke();
      continue;
    }
    const [x0, y0, x1, y1] = ob.rect;
    const ax = (0.5 + (x0 - 0.5) * s) * W, ay = (0.5 + (y0 - 0.5) * s) * H;
    const bx = (0.5 + (x1 - 0.5) * s) * W, by = (0.5 + (y1 - 0.5) * s) * H;
    ctx.fillStyle = col;
    ctx.fillRect(ax, ay, bx - ax, by - ay);
    ctx.globalAlpha = 1; ctx.lineWidth = 3; ctx.strokeStyle = "#fff";
    ctx.strokeRect(ax, ay, bx - ax, by - ay);
    let label = "";
    if (ob.kind === "duck") label = "BAISSE-TOI";
    else if (ob.kind === "handsup") label = "LÈVE LES BRAS";
    else label = (upper ? "PENCHE-TOI " : "ESQUIVE ") + (ob.side === "L" ? "➜" : "⬅");
    ctx.fillStyle = "#fff";
    ctx.font = `bold ${Math.max(10, 34 * s)}px system-ui`;
    ctx.textAlign = "center";
    ctx.fillText(label, (ax + bx) / 2, (ay + by) / 2 + 10 * s);
    ctx.textAlign = "start";
  }
  ctx.globalAlpha = 1;

  ctx.textAlign = "center";
  ctx.lineWidth = 6; ctx.strokeStyle = "#000"; ctx.fillStyle = "#fff";
  if (g.phase === "countdown") {
    ctx.font = "bold 120px system-ui";
    ctx.strokeText(g.countdown, W / 2, H / 2 + 40); ctx.fillText(g.countdown, W / 2, H / 2 + 40);
    ctx.font = "bold 28px system-ui";
    ctx.strokeText("Place-toi au centre, bien droit", W / 2, H - 40);
    ctx.fillText("Place-toi au centre, bien droit", W / 2, H - 40);
  } else if (g.phase === "idle") {
    ctx.font = "bold 36px system-ui";
    ctx.strokeText("Appuie sur « Jouer »", W / 2, H / 2); ctx.fillText("Appuie sur « Jouer »", W / 2, H / 2);
  } else if (g.phase === "over") {
    ctx.font = "bold 48px system-ui";
    ctx.strokeText("TERMINÉ : " + g.score, W / 2, H / 2); ctx.fillText("TERMINÉ : " + g.score, W / 2, H / 2);
  }
  ctx.textAlign = "start";
}

// ---------- Panneaux ----------
function updateCoach(c) {
  $("exLabel").textContent = c.label;
  $("reps").textContent = c.reps;
  $("nPerfect").textContent = c.perfect;
  $("nFix").textContent = c.fix;
  $("nInc").textContent = c.incomplete;
  $("angleTxt").textContent = c.angle == null ? "--°" : c.angle + "°";
  $("gaugeFill").style.width = c.depth + "%";
  $("phase").textContent = c.phase_label;
  $("feedback").textContent = c.feedback;
  $("feedback").className = "card" + (c.tip ? " warn" : "");

  if (!c.last_rep) lastRepId = 0;
  else if (c.last_rep.id !== lastRepId) {
    lastRepId = c.last_rep.id;
    say(`${c.last_rep.n}, ${QUAL[c.last_rep.quality]}`);
  }
  const now = performance.now();
  if (c.tip && c.tip !== lastTip && now - lastTipAt > 6000) { say(c.tip); lastTip = c.tip; lastTipAt = now; }
  if (!c.tip) lastTip = null;
}
function updateGame(g) {
  $("score").textContent = g.score;
  $("timeLeft").textContent = Math.ceil(g.time_left);
  $("combo").textContent = "x" + g.mult;
  g.events.forEach((e) => { flash = { type: e, until: performance.now() + 250 }; });
  $("playBtn").hidden = !(g.phase === "idle" || g.phase === "over");
  if (g.phase === "over" && prevPhase === "playing") {
    $("finalScore").textContent = g.score;
    $("nameBox").hidden = false;
    $("playerName").focus();
  }
  prevPhase = g.phase;
}

// ---------- Classement ----------
function renderLB(rows) {
  const ol = $("lb");
  ol.innerHTML = "";
  if (!rows.length) {
    const li = document.createElement("li");
    li.className = "mut"; li.textContent = "Aucun score aujourd'hui";
    ol.appendChild(li); return;
  }
  rows.forEach((r) => {
    const li = document.createElement("li");
    li.textContent = `${r.name} — ${r.score}`;
    ol.appendChild(li);
  });
}
async function loadLB() { renderLB(await (await fetch("/api/leaderboard")).json()); }
async function saveScore() {
  const r = await fetch("/api/leaderboard", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: $("playerName").value, score: parseInt($("finalScore").textContent, 10),
      mode: $("gameMode").value,
    }),
  });
  renderLB(await r.json());
  $("nameBox").hidden = true;
  $("playerName").value = "";
}

// ---------- Événements UI ----------
document.querySelectorAll("#modeSwitch button").forEach((b) => {
  b.onclick = () => {
    mode = b.dataset.mode;
    document.querySelectorAll("#modeSwitch button").forEach((x) => x.classList.toggle("active", x === b));
    document.body.dataset.mode = mode;
    $("nameBox").hidden = true;
    prevPhase = "idle";
    sendConfig();
  };
});
$("exercise").onchange = sendConfig;
$("gameMode").onchange = () => { prevPhase = "idle"; sendConfig(); };
$("camera").onchange = (e) => startCamera(e.target.value);
$("reset").onclick = () => { send({ type: "reset" }); $("nameBox").hidden = true; prevPhase = "idle"; };
$("playBtn").onclick = () => { $("nameBox").hidden = true; prevPhase = "countdown"; send({ type: "start_game" }); };
$("saveScore").onclick = saveScore;
$("skipScore").onclick = () => { $("nameBox").hidden = true; };

// ---------- Démarrage ----------
(async () => {
  try {
    await startCamera();
  } catch (e) {
    $("status").textContent = "Caméra inaccessible";
    return;
  }
  connect();
  loadLB();
  loop();
})();