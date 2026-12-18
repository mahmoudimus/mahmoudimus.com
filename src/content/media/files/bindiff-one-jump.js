// Each tick is one run of bindiff-one-jump.py with the 8.2.0 wheel.
for (const figure of document.querySelectorAll("[data-bindiff-jump]")) {
  const scores = [null, .182426, .268941, .377541, .500000, .622459, .731059,
                  .817574, .880797, .924142, .952574, .970688];
  const slider = figure.querySelector("input");
  const update = () => {
    const i = slider.valueAsNumber;
    const weight = i ? ((i - 1) / 10).toFixed(1) : "Off";
    slider.setAttribute("aria-valuetext", weight);
    figure.querySelector("[data-weight]").textContent = weight;
    figure.querySelector("[data-pair]").textContent = i
      ? "1 of 1 blocks matched · similarity 1.00"
      : "No match between these functions";
    figure.querySelector("[data-score]").textContent = i ? scores[i].toFixed(6) : "—";
    figure.querySelector("[data-counts]").textContent = i
      ? "108 pairs · 86 of 99 known pairs recovered"
      : "97 pairs · 91 of 99 known pairs recovered";
  };
  slider.addEventListener("input", update);
  update();
  slider.disabled = false;
}

// Keep a still frame handy when the reader wants to check the numbers.
for (const figure of document.querySelectorAll("[data-bindiff-demo]")) {
  const picture = figure.querySelector("picture");
  const source = picture.querySelector("source");
  const button = figure.querySelector("button");
  const reduced = window.matchMedia(source.media);
  function showStill(still) {
    source.media = still ? "all" : "not all";
    button.textContent = still ? "Play GIF" : "Show still";
  }
  showStill(reduced.matches);
  button.hidden = false;
  button.addEventListener("click", () => showStill(source.media !== "all"));
  reduced.addEventListener("change", () => showStill(reduced.matches));
}
