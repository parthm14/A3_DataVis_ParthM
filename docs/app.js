// Connects the page to the charts: keeps the current selection and redraws everything when it changes.

(function () {
  Figures.load(window.DATA, window.PLOTLY_TEMPLATE);

  const CONFIG = { displayModeBar: false, responsive: true };
  const $ = id => document.getElementById(id);
  let selection = JSON.parse(JSON.stringify(Figures.DEFAULT));

  $("subline").textContent = "Which countries attack which online, and how often can anyone be blamed? Based on " +
    window.DATA.total.toLocaleString("en-US") +
    " politically motivated incidents recorded by the European Repository of Cyber Incidents.";

  const key = $("bin-key");
  Figures.BIN_LABELS.forEach((label, i) => {
    const item = document.createElement("span");
    const swatch = document.createElement("i");
    swatch.style.background = Figures.BLUES[i + 1];
    item.append(swatch, label);
    key.append(item);
  });

  function draw() {
    const v = Figures.view(selection);
    ["timeline", "matrix", "types", "sectors", "severity"].forEach(id => Plotly.react(id, v[id].data, v[id].layout, CONFIG));
    $("profile-title").textContent = v.title;
    $("profile-summary").textContent = v.summary;
    $("profile-blame").textContent = v.blame;
    Figures.PRESETS.forEach((_, i) => { $("preset-" + i).className = i === v.activePreset ? "preset active" : "preset"; });
    $("profile-scope").textContent = v.scope;
    $("years-text").textContent = v.yearsText;
    $("years-chip").style.display = v.yearsOn ? "" : "none";
    $("clear-pair").style.display = v.pairOn ? "" : "none";
  }

  function act(action) {
    selection = Figures.nextSelection(selection, action);
    draw();
  }

  draw();

  $("timeline").on("plotly_selected", e => { if (e && e.range) act({ kind: "timeline", selected: e }); });
  $("timeline").on("plotly_deselect", () => act({ kind: "timeline", selected: null }));
  $("matrix").on("plotly_click", e => act({ kind: "matrix", point: e.points[0] }));
  $("clear-years").addEventListener("click", () => act({ kind: "clear-years" }));
  $("clear-pair").addEventListener("click", () => act({ kind: "clear-pair" }));
  $("reset").addEventListener("click", () => act({ kind: "reset" }));
  Figures.PRESETS.forEach((_, i) => $("preset-" + i).addEventListener("click", () => act({ kind: "preset", index: i })));
})();