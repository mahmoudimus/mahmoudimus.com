// Run with node --test tests/cursor-trail.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const source = fs.readFileSync(require.resolve("../src/themes/zed/static/js/cursor-trail.js"), "utf8");

function mount(defaultOn = true, storage = new Map()) {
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
  const toggle = {
    "aria-pressed": String(defaultOn),
    getAttribute(name) { return this[name]; },
    setAttribute(name, value) { this[name] = value; },
    addEventListener(name, fn) { this[name] = fn; },
  };
  const window = {
    addEventListener(name, fn) { events[name] = fn; },
    removeEventListener(name) { delete events[name]; },
  };
  vm.runInNewContext(source, {
    window, innerWidth: 900, innerHeight: 700, devicePixelRatio: 2,
    document: { ...window, querySelector: s => s === ".wrapper" ? page : toggle, createElement: () => canvas },
    localStorage: {
      getItem: key => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
    },
    getComputedStyle: () => ({ color: "blue" }), matchMedia: () => enabled,
    performance: { now: () => now },
    requestAnimationFrame(fn) { frame = fn; return 1; },
    cancelAnimationFrame() { frame = null; },
  });
  return {
    canvas, events, enabled, toggle,
    move(clientX, pointerType = "mouse", buttons = 0) {
      events.pointermove?.({ clientX, clientY: 50, pointerType, buttons });
    },
    tick(ms) { now += ms; frame(now - 10); return lines; },
    idle() { assert.ok(!frame && !canvas.isConnected); },
  };
}

test("the toggle clears ink immediately and keeps reading and site preferences separate", () => {
  const storage = new Map();
  const site = mount(true, storage);
  site.move(5); site.move(80);
  assert.ok(site.canvas.isConnected);
  site.toggle.click();
  site.idle();
  assert.equal(site.toggle["aria-pressed"], "false");
  const reading = mount(false, storage);
  assert.equal(reading.events.pointermove, undefined);
  reading.toggle.click();
  assert.ok(mount(false, storage).events.pointermove);
  assert.equal(mount(true, storage).events.pointermove, undefined);
  storage.clear();
  site.events.storage({ key: null });
  assert.ok(site.events.pointermove);
  reading.events.pageshow({ persisted: true });
  assert.equal(reading.events.pointermove, undefined);
});

test("blocked storage still allows changes and reduced motion hides the button", () => {
  const t = mount(false, null);
  t.toggle.click();
  assert.ok(t.events.pointermove);
  t.enabled.matches = false; t.enabled.change();
  assert.equal(t.toggle.hidden, true);
  assert.equal(t.events.pointermove, undefined);
  t.enabled.matches = true; t.enabled.change();
  assert.ok(t.events.pointermove);
});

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
