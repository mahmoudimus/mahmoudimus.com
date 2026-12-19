// The picture's first source is the reduced-motion fallback, even without JS.
for (const figure of document.querySelectorAll("figure[data-gif]")) {
  const link = figure.querySelector("a:has(picture)");
  const source = link?.querySelector("source[media]");
  if (!source) continue;

  const motion = matchMedia(source.media);
  const frame = document.createElement("div");
  frame.className = "gif-frame";
  const button = document.createElement("button");
  button.type = "button";
  link.before(frame);
  frame.append(link, button);

  function showPoster(still) {
    source.media = still ? "all" : "not all";
    button.setAttribute("aria-label", still ? "Play GIF" : "Show static image");
    const path = still ? "M5 3v14l12-7z" : "M4 3h4v14H4zM12 3h4v14h-4z";
    button.innerHTML = `<svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="${path}"/></svg>`;
  }
  showPoster(motion.matches);
  motion.addEventListener("change", () => showPoster(motion.matches));
  button.addEventListener("click", () => showPoster(source.media !== "all"));

  // First tap reveals controls. Tapping the image again follows its link.
  let touch = false;
  link.addEventListener("pointerdown", event => {
    touch = event.pointerType === "touch";
  });
  link.addEventListener("click", event => {
    if (touch && event.detail && !frame.hasAttribute("data-open")) {
      event.preventDefault();
      frame.setAttribute("data-open", "");
    }
    touch = false;
  });
  document.addEventListener("pointerdown", event => {
    if (!frame.contains(event.target)) frame.removeAttribute("data-open");
  });
}
