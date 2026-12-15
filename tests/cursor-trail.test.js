// Run with node --test tests/cursor-trail.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const source = fs.readFileSync(require.resolve("../src/themes/zed/static/js/cursor-trail.js"), "utf8");

function mount() {
  let now = 100, frame, lines = 0;
  const events = {};
  const enabled = { matches: true, addEventListener(_, fn) { this.change = fn; } };
  const ink = {
    scale() {}, beginPath() {}, moveTo() {}, stroke() {},
    clearRect() { lines = 0; },
    lineTo(x, y) { assert.ok(Number.isFinite(x + y)); lines++; },
  };
  const canvas = {
    getContext: () => ink, setAttribute() {},
    remove() { this.isConnected = false; },
  };
  const page = { contains: () => true, prepend() { canvas.isConnected = true; } };
  const window = {
    addEventListener(name, fn) { events[name] = fn; },
    removeEventListener(name) { delete events[name]; },
  };
  vm.runInNewContext(source, {
    window, innerWidth: 900, innerHeight: 700, devicePixelRatio: 2,
    document: { ...window, querySelector: () => page, createElement: () => canvas },
    getComputedStyle: () => ({ color: "blue" }), matchMedia: () => enabled,
    performance: { now: () => now },
    requestAnimationFrame(fn) { frame = fn; return 1; },
    cancelAnimationFrame() { frame = null; },
  });
  return {
    canvas, events, enabled,
    move(clientX, pointerType = "mouse", buttons = 0) {
      events.pointermove?.({ clientX, clientY: 50, pointerType, buttons });
    },
    tick(ms) { now += ms; frame(now - 10); return lines; },
    idle() { assert.ok(!frame && !canvas.isConnected); },
  };
}

test("roots grow after motion even when the frame timestamp precedes the event, then stop", () => {
  const t = mount();
  t.move(10); t.move(140);
  const initial = t.tick(0);
  assert.ok(initial > 0);
  assert.ok(t.tick(1500) > initial);
  t.tick(9000);
  t.idle();
});

test("touch, dragging and reduced motion leave no trail, scrolling clears it", () => {
  const t = mount();
  t.move(5, "touch"); t.move(60, "touch");
  t.move(5, "mouse", 1); t.move(60, "mouse", 1);
  t.idle();
  t.move(10); t.move(70);
  assert.ok(t.canvas.isConnected);
  t.events.scroll();
  t.idle();
  t.move(10); t.move(70);
  t.enabled.matches = false; t.enabled.change();
  t.move(10); t.move(70);
  t.idle();
});
