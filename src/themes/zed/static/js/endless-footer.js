/* Endless footer — a canvas wordmark that scales and loops as you scroll, an
   endless-footer effect in the spirit of stripe.dev's, reconstructed for vanilla JS.

   It is ONE wordmark, not a stack of copies. As you scroll into the tall z-index:-1
   region, the wordmark scales and slides (its size/position are eased toward targets
   derived purely from the scroll geometry, so scrolling up retraces it). Each frame
   clears only the TOP slice of the canvas, so previous frames linger below — that
   leftover trail is the receding "3D tunnel". Each glyph is stroked, then punched out
   with destination-out, so the interiors are transparent and the accent backdrop shows
   through: white outlines on accent. When the region bottoms out it loops by jumping
   scroll back to the top (endless), with the font size modulated by sin() across loops
   so the zoom feels continuous. No audio.

   Easter eggs: the longer you keep scrolling (the more times the region loops, m), the
   wordmark swaps to a sequence of messages. Back off and it resets to the name.

   The scroll→target math is pure (computeTargets) and exported for tests. */
(function () {
  "use strict";

  var TEXT = "mahmoudimus";

  // Wordmark swaps keyed on the loop counter m (how many times you've cycled the
  // region). Reward sustained scrolling; pick the last egg whose `after <= m`.
  var EGGS = [
    { after: 2, text: "still scrolling?" },
    { after: 4, text: "I…am…MAHMOUDIMUS" },
    { after: 6, text: "okay, show off" },
    { after: 9, text: "go outside" },
    { after: 13, text: "we can stop now" },
    { after: 18, text: "fine. you win." },
  ];

  // PURE: which wordmark to show after m loops.
  function textForLoop(m) {
    var t = TEXT;
    for (var i = 0; i < EGGS.length; i++) if (m >= EGGS[i].after) t = EGGS[i].text;
    return t;
  }

  // PURE: scroll geometry -> animation targets.
  //   s = { footerTop, vh, dpr, maxW, m, sizeScale?, linksHeight?, travel? }
  //     footerTop = footer.getBoundingClientRect().top   (CSS px)
  //     vh = innerHeight, dpr = devicePixelRatio, maxW = rendered canvas width
  //     m  = how many times the region has looped (0 on the first pass)
  //     sizeScale = width-fit factor for the current text (1 = the default wordmark)
  // Returns device-pixel targets: fontSize (px), yTarget (baseline), clearHeight, r, p.
  function computeTargets(s) {
    var vh = s.vh, dpr = s.dpr, maxW = s.maxW, m = s.m;
    var sizeScale = s.sizeScale == null ? 1 : s.sizeScale;
    var travel = s.travel || vh; // 200vh minus the visible viewport on mobile
    var space = Math.max(0, vh - (s.linksHeight || 0));
    var p = 1 + m - s.footerTop / travel;
    var t = (maxW / 6.35) * dpr * sizeScale;
    // Keep even the longest messages legible at the narrow end of the tunnel.
    if (m > 0) t *= 1 - 0.5 * Math.sin(p - 2.2);
    var r = t - t / 3.6;
    // The first pass starts when the links have entered the viewport. Later
    // passes start with them pinned. Let the eased trail run into the
    // gradient so the last outline fades behind the bar before wrapping.
    var start = m > 0 ? 0 : space;
    var progress = Math.max(0, (start - s.footerTop) / (start + travel));
    var overlap = Math.min(0.18 * vh, 0.65 * (vh - space));
    var top = (vh - progress * (space + overlap)) * dpr;
    var yTarget = top + r;
    // Clear above the leading edge on entry, then draw over the existing trail.
    return { fontSize: t, yTarget: yTarget, clearHeight: m > 0 ? r : yTarget, r: r, p: p };
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { computeTargets: computeTargets, textForLoop: textForLoop, TEXT: TEXT, EGGS: EGGS };
    return; // running under Node for tests — no DOM below
  }

  var footer = document.querySelector(".site-footer.endless");
  var canvas = footer && footer.querySelector(".ef-canvas");
  if (!footer || !canvas || !canvas.getContext) return;
  var links = footer.querySelector(".ef-links");
  var ctx = canvas.getContext("2d");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");

  // live geometry
  var dpr = 1, maxW = 1728, vh = window.innerHeight;
  // looping + easing state
  var m = 0;
  var v = 0, b = 0;            // eased baseline-y and font-size (device px)
  var jY = 0, kB = 0;          // their easing targets
  var clearH = 0, rOff = 0;    // the partial-clear height pieces
  var curText = TEXT, curScale = 1; // current wordmark + its width-fit factor
  var stroke = "#ffffff", fam = 'Georgia, "Times New Roman", serif';
  var raf = 0;

  function readStyle() {
    var cs = getComputedStyle(canvas);
    if (cs.color) stroke = cs.color;
    if (cs.fontFamily) fam = cs.fontFamily;
  }

  function resize() {
    vh = window.innerHeight;
    dpr = window.devicePixelRatio || 1;
    var rect = canvas.getBoundingClientRect();
    maxW = rect.width;
    var w = Math.round(rect.width * dpr);
    var hgt = Math.round(rect.height * dpr);
    // only resize on a real change (>120px tolerance avoids mobile URL-bar thrash)
    if (canvas.width !== w || Math.abs(canvas.height - hgt) > 120) {
      canvas.width = w; canvas.height = hgt;
    }
    readStyle();
  }

  // Match the individual glyph advances used by drawLine (no pair kerning).
  function lineWidth(text, spacing) {
    var width = spacing * (text.length - 1);
    for (var i = 0; i < text.length; i++) width += ctx.measureText(text.charAt(i)).width;
    return width;
  }

  // Optical sizing changes glyph proportions on phones. Measure at the
  // actual canvas size and leave a small gutter before applying loop zoom.
  function fitScale(text) {
    var size = maxW / 6.35 * dpr;
    ctx.font = "700 " + size + "px " + fam;
    return Math.min(1, 0.96 * canvas.width / lineWidth(text, -size / 20));
  }

  // pick the current wordmark + fit for the loop count, refreshing module state
  function refreshText() {
    curText = textForLoop(m);
    curScale = fitScale(curText);
  }

  // draw one line glyph-by-glyph: stroke, then knock the interior out (transparent).
  function drawLine(text, x, y, ls) {
    ctx.clearRect(0, 0, canvas.width, clearH - rOff); // partial clear -> trailing tunnel
    var cx = x;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      ctx.globalCompositeOperation = "source-over";
      ctx.strokeText(ch, cx, y);
      ctx.globalCompositeOperation = "destination-out";
      ctx.fillText(ch, cx, y);
      cx += ctx.measureText(ch).width + ls;
    }
    ctx.globalCompositeOperation = "source-over";
  }

  function render() {
    ctx.font = "700 " + b + "px " + fam;
    var ls = -b / 20; // tight letter-spacing, proportional to size
    var total = lineWidth(curText, ls);
    ctx.strokeStyle = stroke;
    ctx.fillStyle = "#000"; // colour irrelevant under destination-out
    ctx.lineWidth = Math.min(2.5, Math.max(1, maxW / 480)) * dpr;
    drawLine(curText, (canvas.width - total) / 2, v, ls);
    canvas.dataset.ef = JSON.stringify({ m: m, b: Math.round(b), v: Math.round(v), t: curText });
  }

  function onScroll() {
    if (reduce && reduce.matches) return;
    var rect = footer.getBoundingClientRect();
    var wrapped = rect.bottom < vh + 1;
    if (wrapped) {
      // bottomed out — loop endlessly: jump scroll back to the region top and snap.
      m += 1;
      window.scrollTo(0, footer.offsetTop);
      rect = footer.getBoundingClientRect();
    } else if (rect.top > 1) {
      // Reset only when content reappears. Allow rounding at the loop landing.
      m = 0;
    }
    refreshText();
    var tg = computeTargets({
      footerTop: rect.top, vh: vh, dpr: dpr, maxW: maxW, m: m, sizeScale: curScale,
      linksHeight: links ? links.offsetHeight : 0, travel: rect.bottom - rect.top - vh
    });
    jY = tg.yTarget; kB = tg.fontSize; clearH = tg.clearHeight; rOff = tg.r;
    if (wrapped) { v = jY; b = kB; }
  }

  function loop() {
    v += (jY - v) * 0.2;
    b += (kB - b) * 0.2;
    render();
    raf = window.requestAnimationFrame(loop);
  }

  function onResize() { resize(); onScroll(); }

  function updateMotion() {
    if (reduce && reduce.matches) {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onResize);
      window.cancelAnimationFrame(raf);
      m = 0;
      return;
    }
    onResize();
    v = jY; b = kB; // start snapped to target (no ease-in from zero)
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onResize, { passive: true });
    raf = window.requestAnimationFrame(loop);
  }

  if (reduce && reduce.addEventListener) reduce.addEventListener("change", updateMotion);
  updateMotion();
})();
