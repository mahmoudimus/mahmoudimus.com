/* Ink follows the mouse, then grows fine roots behind the page content. */
(() => {
  "use strict";
  const page = document.querySelector(".wrapper");
  const enabled = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
  const toggle = document.querySelector(".trail-toggle");
  if (!page || !toggle) return;

  const defaultOn = toggle.getAttribute("aria-pressed") === "true";
  const key = defaultOn ? "cursorTrails.site" : "cursorTrails.reading";
  let active = defaultOn;

  const canvas = document.createElement("canvas");
  canvas.className = "cursor-trail";
  canvas.setAttribute("aria-hidden", "true");
  const ink = canvas.getContext("2d");
  if (!ink) return;

  const random = (a, b) => a + Math.random() * (b - a);
  const strokes = [];
  let last, frame, nextRoot, side;

  function reset() {
    last = null;
    strokes.length = 0;
    cancelAnimationFrame(frame);
    frame = 0;
    canvas.remove(); // release the backing store when the trail is gone
    canvas.width = 0;
  }

  function begin() {
    const scale = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(innerWidth * scale);
    canvas.height = Math.round(innerHeight * scale);
    ink.scale(scale, scale);
    ink.lineCap = ink.lineJoin = "round";
    page.prepend(canvas);
  }

  // Turn gradually toward gravity, with a little curl left from the stroke.
  function root(x, y, angle, time) {
    const points = [[x, y]];
    let curl = random(-0.32, 0.32);
    const length = random(9, 43);
    for (let i = 0; i < length; i++) {
      angle += curl + 0.095 * Math.cos(angle) + random(-0.1, 0.1);
      curl = curl * 0.8 + random(-0.09, 0.09);
      x += 4 * Math.cos(angle);
      y += 4 * Math.sin(angle);
      points.push([x, y]);
    }
    strokes.push({ points, time, speed: random(45, 85), width: random(0.8, 1.5) });
  }

  function draw() {
    // A frame timestamp can predate the latest pointer event. Use the same clock.
    const now = performance.now();
    ink.clearRect(0, 0, innerWidth, innerHeight);
    ink.strokeStyle = getComputedStyle(canvas).color;
    while (strokes.length && now - strokes[0].time >= 8500) strokes.shift();
    if (!strokes.length) return reset();

    for (const { points, time, speed, width } of strokes) {
      const age = now - time;
      ink.globalAlpha = Math.min(1, (8500 - age) / 3000);
      ink.lineWidth = width;
      const end = speed ? Math.min(points.length - 1, age / speed) : points.length - 1;
      ink.beginPath();
      ink.moveTo(...points[0]);
      for (let i = 1; i <= end; i++) ink.lineTo(...points[i]);
      // Interpolate the growing tip between samples.
      const n = Math.floor(end);
      if (n < end) {
        const [x, y] = points[n], [u, v] = points[n + 1];
        ink.lineTo(x + (u - x) * (end - n), y + (v - y) * (end - n));
      }
      ink.stroke();
    }
    frame = requestAnimationFrame(draw);
  }

  function move(event) {
    if (event.pointerType !== "mouse" || event.buttons || !page.contains(event.target)) {
      last = null;
      return;
    }
    const x = event.clientX, y = event.clientY, time = performance.now();
    if (!last || time - last.time > 180) {
      last = { x, y, time };
      nextRoot = 14;
      side = Math.random() < 0.5 ? 1 : -1;
      return;
    }
    const dx = x - last.x, dy = y - last.y;
    const distance = Math.hypot(dx, dy);
    if (distance < 2) return;
    if (!canvas.isConnected) begin();
    strokes.push({ points: [[last.x, last.y], [x, y]], time, width: 1.7 });
    while (nextRoot <= distance) {
      root(last.x + dx * nextRoot / distance, last.y + dy * nextRoot / distance,
           Math.atan2(dy, dx) + side * random(0.85, 1.7), time);
      side *= -1;
      nextRoot += random(14, 35);
    }
    nextRoot -= distance;
    last = { x, y, time };
    if (strokes.length > 600) strokes.splice(0, strokes.length - 600);
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function configure() {
    reset();
    window.removeEventListener("pointermove", move);
    toggle.hidden = !enabled.matches;
    toggle.setAttribute("aria-pressed", String(active));
    toggle.title = active ? "Turn off cursor trails" : "Turn on cursor trails";
    if (active && enabled.matches) window.addEventListener("pointermove", move, { passive: true });
  }
  function loadPreference() {
    try {
      const saved = localStorage.getItem(key);
      active = saved === null ? defaultOn : saved === "true";
    } catch { /* Keep the in-page setting when storage is blocked. */ }
    configure();
  }
  toggle.addEventListener("click", () => {
    active = !active;
    try { localStorage.setItem(key, String(active)); } catch { /* Session only. */ }
    configure();
  });
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) loadPreference();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) loadPreference();
  });
  enabled.addEventListener("change", configure);
  window.addEventListener("resize", reset);
  window.addEventListener("blur", reset);
  window.addEventListener("scroll", () => { if (last || frame) reset(); }, { passive: true });
  document.addEventListener("pointerleave", () => { last = null; });
  loadPreference();
})();
