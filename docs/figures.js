// Chart building for the static site. Each function mirrors the one with the same name in src/app.py,
// so the browser draws exactly what the Dash version draws.

(function (root) {
  const FIRST_YEAR = 2000, LAST_YEAR = 2024, CRITERIA_CHANGE = 2023;
  const TOP_ATTACKERS = 10, TOP_VICTIMS = 10;

  const ATTACK_LABELS = ["Data stolen", "Data stolen and leaked", "Services disrupted",
    "Systems hijacked and misused", "Systems hijacked, not misused", "Ransomware"];
  const SECTORS = ["State institutions", "Critical infrastructure", "Social groups"];

  const INK = "#1c2733", INK_SOFT = "#55606b", RULE = "#d9dee3", ACCENT = "#c2185b", UNKNOWN = "#8a9099";
  const ACTOR_ORDER = ["State", "State affiliated", "Non state group", "Individual hacker", "Unknown type"];
  const ACTOR_NAMES = {
    "State": "A state", "State affiliated": "State backed", "Non state group": "Independent group",
    "Individual hacker": "Lone hacker", "Unknown type": "Unclear",
  };
  const ACTOR_COLOURS = {
    "State": "#1f3a5f", "State affiliated": "#6e8fb5", "Non state group": "#c98a1b",
    "Individual hacker": "#3a8d8c", "Unknown type": "#c9d1da",
  };
  const BINS = [[1, 5], [6, 20], [21, 50], [51, null]];
  const BIN_LABELS = ["1 to 5", "6 to 20", "21 to 50", "more than 50"];
  const BLUES = ["#f6f8fa", "#dde6f0", "#a9bdd4", "#6e8fb5", "#1f3a5f"];
  const GREYS = ["#f6f6f6", "#e6e7e9", "#c6c9cd", "#91969d", "#5b616a"];
  // the name ends in a digit, so it has to be quoted or browsers ignore the whole setting
  const SANS = '"Source Serif 4", Georgia, "Times New Roman", serif';
  const FONT = { family: SANS, size: 12, color: INK };
  const DEFAULT = { years: [FIRST_YEAR, LAST_YEAR], attacker: "Unattributed", victim: null,
    scope: "attacker", shown_victims: [] };

  const PRESETS = ["Russia and Ukraine", "Untraced attacks, 2023 to 2024", "China"];

  let TEMPLATE = null, incidents = [], pairs = [], NAMED_ORDER = [];

  function load(data, template) {
    TEMPLATE = template;
    const c = data.countries, a = data.actors, I = data.incidents, P = data.pairs;
    NAMED_ORDER = data.named_order;
    incidents = I.year.map((y, i) => ({
      id: I.id[i], year: y, attributed: !!I.attributed[i], actor: a[I.actor[i]],
      namedBy: I.named_by[i].map(k => NAMED_ORDER[k]), days: I.days[i],
    }));
    pairs = P.id.map((id, i) => ({
      id, year: P.year[i], attacker: c[P.attacker[i]], victim: c[P.victim[i]], actor: a[P.actor[i]],
      intensity: P.intensity[i], sectors: P.sectors[i], types: P.types[i],
    }));
  }

  // Python rounds exact halves to the even neighbour; this copies that so labels match to the digit
  function pyFixed(x, digits) {
    const negative = x < 0;
    const exact = Math.abs(x).toFixed(60);
    const [whole, frac] = exact.split(".");
    let keep = whole + frac.slice(0, digits);
    const next = frac[digits], rest = frac.slice(digits + 1);
    const last = Number(keep[keep.length - 1]);
    const up = next > "5" || (next === "5" && (/[1-9]/.test(rest) || last % 2 === 1));
    let n = BigInt(keep) + (up ? 1n : 0n);
    let s = n.toString().padStart(digits + 1, "0");
    s = digits ? s.slice(0, -digits) + "." + s.slice(-digits) : s;
    return (negative && /[1-9]/.test(s) ? "-" : "") + s;
  }

  function pyRound(x) {
    return Number(pyFixed(x, 0));
  }

  function stepped(colours) {
    const scale = [], n = colours.length;
    colours.forEach((colour, i) => { scale.push([i / n, colour], [(i + 1) / n, colour]); });
    return scale;
  }

  function binOf(value) {
    for (let i = 0; i < BINS.length; i++) {
      const [low, high] = BINS[i];
      if (value >= low && (high === null || value <= high)) return i + 1;
    }
    return 0;
  }

  function filterYears(rows, years) {
    return rows.filter(r => r.year >= years[0] && r.year <= years[1]);
  }

  function topCounts(values, n) {
    const counts = new Map();
    values.forEach(v => counts.set(v, (counts.get(v) || 0) + 1));
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, n).map(e => e[0]);
  }

  function firstOfEach(rows) {
    const seen = new Set();
    return rows.filter(r => (seen.has(r.id) ? false : (seen.add(r.id), true)));
  }

  function mean(values) {
    return values.reduce((s, v) => s + v, 0) / values.length;
  }

  function tidy(layout, { top = 8, left = 4, right = 4, bottom = 4 } = {}) {
    return Object.assign(layout, {
      autosize: true, margin: { l: left, r: right, t: top, b: bottom, autoexpand: false }, font: FONT,
      plot_bgcolor: "white", paper_bgcolor: "white", showlegend: false,
      hoverlabel: { bgcolor: "white", bordercolor: RULE, font: { family: SANS, color: INK } },
      template: TEMPLATE,
    });
  }

  // --- timeline ------------------------------------------------------------------------------

  function timelineFigure(years, selection) {
    const allYears = [];
    for (let y = FIRST_YEAR; y <= LAST_YEAR; y++) allYears.push(y);
    const byYear = rows => allYears.map(y => rows.filter(r => r.year === y).length);
    const data = [];

    let line = null, sign = 1, name = "";
    if (selection && !(selection.attacker === "Unattributed" && selection.scope === "attacker")) {
      line = byYear(firstOfEach(chosenRows(pairs, selection)));
      if (Math.max(...line) === 0) {
        line = null;
      } else {
        sign = selection.attacker === "Unattributed" ? -1 : 1;
        name = profileName(selection);
      }
    }
    const fade = line ? 0.45 : 1;

    const known = incidents.filter(r => r.attributed);
    ACTOR_ORDER.forEach(actor => {
      data.push({
        type: "bar", x: allYears, y: byYear(known.filter(r => r.actor === actor)), name: ACTOR_NAMES[actor],
        marker: { color: ACTOR_COLOURS[actor], line: { width: 0 } }, opacity: fade,
        hovertemplate: `%{x}: %{y} by ${ACTOR_NAMES[actor].toLowerCase()}<extra></extra>`,
      });
    });

    const hidden = byYear(incidents.filter(r => !r.attributed));
    data.push({
      type: "bar", x: allYears, y: hidden.map(v => -v), name: "Nobody identified", customdata: hidden,
      showlegend: false, opacity: fade,
      marker: { color: "#eceef0", line: { color: UNKNOWN, width: 0.6 },
        pattern: { shape: "/", fgcolor: UNKNOWN, size: 5, solidity: 0.35 } },
      hovertemplate: "%{x}: %{customdata} with nobody identified<extra></extra>",
    });

    const knownTotals = byYear(known);
    const up = known.length ? Math.max(...knownTotals) : 1;
    const down = Math.max(Math.max(...hidden), 1);
    const step = Math.max(up, down) > 400 ? 200 : Math.max(up, down) > 150 ? 100 : 25;
    const top = (Math.floor(up / step) + 1) * step, bottom = (Math.floor(down / step) + 1) * step;
    const ticks = [];
    for (let t = -bottom; t < top + 1; t += step) ticks.push(t);

    // the selection is far smaller than the yearly totals, so it gets its own scale on the right,
    // with its zero lined up with the main zero line and drawn on the side its incidents belong to
    let yaxis2 = null, peakCount = 0;
    if (line) {
      peakCount = Math.max(...line);
      const reach = peakCount * 1.15;
      const span = sign > 0 ? [-bottom / top * reach, reach] : [-reach, top / bottom * reach];
      data.push({
        type: "scatter", x: allYears, y: line.map(v => sign * v), customdata: line, mode: "lines+markers",
        name, line: { color: ACCENT, width: 2.5 }, marker: { size: 6, color: ACCENT }, yaxis: "y2",
        showlegend: false, hovertemplate: `%{x}: %{customdata} for ${name}<extra></extra>`,
      });
      yaxis2 = { overlaying: "y", side: "right", range: span, tickvals: [0, sign * peakCount],
        ticktext: ["0", String(peakCount)], tickfont: { size: 10, color: ACCENT }, showgrid: false,
        zeroline: false, fixedrange: true };
    }

    const shapes = [{ type: "rect", x0: CRITERIA_CHANGE - 0.5, x1: LAST_YEAR + 0.5, xref: "x", y0: 0, y1: 1,
      yref: "y domain", fillcolor: "#f1f2f4", line: { width: 0 }, layer: "below" }];
    const annotations = [{ x: LAST_YEAR + 0.5, y: top, xanchor: "right", yanchor: "top", showarrow: false,
      text: "Rules widened", align: "right", font: { size: 10, color: INK_SOFT } }];
    if (years[0] !== FIRST_YEAR || years[1] !== LAST_YEAR) {
      shapes.push({ type: "rect", x0: years[0] - 0.5, x1: years[1] + 0.5, xref: "x", y0: 0, y1: 1,
        yref: "y domain", fillcolor: "rgba(194,24,91,0.06)", line: { color: ACCENT, width: 1.5 } });
    }
    shapes.push({ type: "line", x0: 0, x1: 1, xref: "x domain", y0: 0, y1: 0, yref: "y",
      line: { color: INK, width: 1 } });
    if (line) {
      const peak = allYears[line.indexOf(peakCount)];
      annotations.push({ x: peak, y: sign * peakCount, yref: "y2", text: name, showarrow: false,
        xanchor: peak >= 2016 ? "right" : "left", xshift: peak >= 2016 ? -8 : 8, yanchor: "middle",
        font: { size: 11, color: ACCENT }, bgcolor: "rgba(255,255,255,0.85)" });
    }
    annotations.push(
      { x: FIRST_YEAR - 0.2, y: top * 0.75, xanchor: "left", showarrow: false, text: "↑ attacker named",
        font: { size: 11, color: INK_SOFT } },
      { x: FIRST_YEAR - 0.2, y: -bottom * 0.75, xanchor: "left", showarrow: false, text: "↓ nobody identified",
        font: { size: 11, color: INK_SOFT } });

    const layout = {
      shapes, annotations, barmode: "relative", bargap: 0.12, dragmode: "select", selectdirection: "h",
      legend: { orientation: "h", x: 0.12, xanchor: "left", y: 1.0, yanchor: "bottom", font: { size: 11 },
        itemclick: false, itemdoubleclick: false },
      xaxis: { range: [FIRST_YEAR - 0.6, LAST_YEAR + 0.6], dtick: 2, showgrid: false, tickfont: { size: 11 },
        fixedrange: true },
      yaxis: { tickvals: ticks, ticktext: ticks.map(t => String(Math.abs(t))), range: [-bottom, top],
        gridcolor: "#eef0f2", zeroline: false, tickfont: { size: 10 }, fixedrange: true },
    };
    // the colour key sits in the panel heading, so the chart keeps all its height for the bars
    if (yaxis2) layout.yaxis2 = yaxis2;
    return { data, layout: tidy(layout, { top: 6, left: 40, right: 34, bottom: 24 }) };
  }

  // --- matrix --------------------------------------------------------------------------------

  function matrixAxes(years) {
    const df = filterYears(pairs, years);
    const attackers = topCounts(df.filter(r => r.attacker !== "Unattributed").map(r => r.attacker), TOP_ATTACKERS);
    const victims = topCounts(df.map(r => r.victim), TOP_VICTIMS);
    return { df, rows: ["Unattributed", ...attackers], cols: [...victims, "Other"], victims };
  }

  function matrixFigure(years, selection) {
    const { df, rows, cols, victims } = matrixAxes(years);
    const ids = rows.map(() => cols.map(() => new Set()));
    df.forEach(r => {
      const i = rows.indexOf(r.attacker);
      if (i < 0) return;
      const j = cols.indexOf(victims.includes(r.victim) ? r.victim : "Other");
      ids[i][j].add(r.id);
    });
    const table = ids.map(row => row.map(s => s.size));
    const totals = table.map(row => row.reduce((s, v) => s + v, 0));

    function cells(part, firstRow, names, colours, who) {
      return {
        type: "heatmap", z: part.map(r => r.map(binOf)), zmin: -0.5, zmax: BINS.length + 0.5,
        x: cols.map((_, j) => j), y: part.map((_, i) => firstRow + i),
        text: part.map(r => r.map(v => (v ? String(v) : ""))), texttemplate: "%{text}", textfont: { size: 12 },
        colorscale: stepped(colours), showscale: false, xgap: 2, ygap: 2,
        customdata: part.map((r, i) => cols.map((c, j) => [names[i], c, r[j]])),
        hovertemplate: `${who}%{customdata[0]} → %{customdata[1]}: %{customdata[2]} incidents<extra></extra>`,
        xaxis: "x", yaxis: "y",
      };
    }

    const data = [cells(table.slice(0, 1), 0, rows.slice(0, 1), GREYS, "Unidentified attackers: ")];
    if (table.length > 1) data.push(cells(table.slice(1), 1, rows.slice(1), BLUES, ""));

    const colours = ["#cfd2d6", ...rows.slice(1).map(() => "#8aa5c4")];
    if (rows.includes(selection.attacker) && selection.scope === "attacker") {
      colours[rows.indexOf(selection.attacker)] = ACCENT;
    }
    data.push({
      type: "bar", y: rows.map((_, i) => i), x: totals, orientation: "h",
      marker: { color: colours, line: { width: 0 } }, customdata: rows,
      hovertemplate: "%{customdata}: %{x} in this row (an attack on several countries is counted " +
        "once for each). Click to look at all of them<extra></extra>",
      xaxis: "x2", yaxis: "y2",
    });
    // totals printed beside the bars as their own layer (labels on the bars stop clicks reaching them);
    // the numbers can be clicked too, which gives short bars a bigger target
    data.push({
      type: "scatter", x: totals, y: rows.map((_, i) => i), mode: "text", text: totals.map(t => "\u00a0" + t),
      textposition: "middle right", textfont: { size: 11, color: INK_SOFT }, cliponaxis: false, customdata: rows,
      hovertemplate: "%{customdata}: %{x} in this row (an attack on several countries is counted " +
        "once for each). Click to look at all of them<extra></extra>",
      showlegend: false, xaxis: "x2", yaxis: "y2",
    });

    const shapes = [];
    if (rows.includes(selection.attacker)) {
      const r = rows.indexOf(selection.attacker);
      if (selection.scope === "pair" && cols.includes(selection.victim)) {
        const c = cols.indexOf(selection.victim);
        shapes.push({ type: "rect", x0: c - 0.5, x1: c + 0.5, y0: r - 0.5, y1: r + 0.5, xref: "x", yref: "y",
          line: { color: ACCENT, width: 3 } });
      } else {
        shapes.push({ type: "rect", x0: -0.5, x1: cols.length - 0.5, y0: r - 0.5, y1: r + 0.5, xref: "x",
          yref: "y", line: { color: ACCENT, width: 2.5 } });
      }
    }
    shapes.push({ type: "line", x0: -0.5, x1: cols.length - 0.5, y0: 0.5, y1: 0.5, xref: "x", yref: "y",
      line: { color: INK, width: 1.2 } });

    const layout = {
      xaxis: { anchor: "y", domain: [0.0, 0.8471], tickvals: cols.map((_, j) => j),
        ticktext: cols.map(c => (c === "Unspecified victim" ? "Unspecified" : c)), side: "top", tickangle: -30,
        ticks: "", showgrid: false, zeroline: false, tickfont: { size: 12 }, fixedrange: true },
      yaxis: { anchor: "x", domain: [0.0, 1.0], tickvals: rows.map((_, i) => i),
        ticktext: ["Nobody identified", ...rows.slice(1)], autorange: "reversed", ticks: "", showgrid: false,
        zeroline: false, tickfont: { size: 12 }, fixedrange: true },
      xaxis2: { anchor: "y2", domain: [0.8621, 1.0], visible: false,
        range: [0, Math.max(Math.max(...totals), 1) * 1.5], fixedrange: true },
      yaxis2: { anchor: "x2", domain: [0.0, 1.0], matches: "y", showticklabels: false },
      shapes,
      annotations: [{ text: "Total", x: 0.02, y: 1.0, xref: "x2 domain", yref: "y2 domain", xanchor: "left",
        yanchor: "bottom", showarrow: false, font: { size: 11, color: INK_SOFT } }],
    };
    return { data, layout: tidy(layout, { top: 60, left: 128 }) };
  }

  // --- profile -------------------------------------------------------------------------------

  function chosenRows(df, selection) {
    const rows = df.filter(r => r.attacker === selection.attacker);
    if (selection.scope !== "pair") return rows;
    if (selection.victim === "Other") return rows.filter(r => !(selection.shown_victims || []).includes(r.victim));
    return rows.filter(r => r.victim === selection.victim);
  }

  function profileName(selection) {
    const who = selection.attacker === "Unattributed" ? "Unidentified attackers" : selection.attacker;
    if (selection.scope === "pair" && selection.victim) {
      const target = selection.victim === "Other" ? "other countries"
        : selection.victim === "Unspecified victim" ? "unnamed targets" : selection.victim;
      return `${who} → ${target}`;
    }
    return `${who} → every country`;
  }

  function median(values) {
    const v = [...values].sort((x, y) => x - y), m = Math.floor(v.length / 2);
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }

  function blameSentence(chosen) {
    if (chosen.length === 0) return "";
    if (chosen[0].attacker === "Unattributed") return "Nobody has been publicly named for these incidents.";
    const ids = new Set(chosen.map(r => r.id));
    const rows = incidents.filter(r => ids.has(r.id));
    const known = rows.filter(r => r.namedBy.length);
    if (known.length === 0) return "Who named the attacker is not recorded here.";
    const counts = NAMED_ORDER.map(label => known.filter(r => r.namedBy.includes(label)).length);
    let best = 0;
    counts.forEach((c, i) => { if (c > counts[best]) best = i; });
    const text = `Most often named by ${NAMED_ORDER[best]} (${pyFixed(counts[best] / known.length * 100, 0)}%)`;
    const days = rows.map(r => r.days).filter(d => d !== null);
    if (days.length === 0) return text + ".";
    const middle = median(days);
    const wait = middle >= 60 ? `about ${pyFixed(middle / 30.44, 0)} months`
      : `${pyFixed(middle, 0)} day` + (pyFixed(middle, 0) === "1" ? "" : "s");
    return text + `; half were named within ${wait} of the attack starting.`;
  }

  function profileSummary(chosen, everyone) {
    const n = chosen.length;
    if (n === 0) return "Nothing recorded here. Try a cell that shows a number.";
    const count = `${n.toLocaleString("en-US")} incident${n !== 1 ? "s" : ""}`;
    const diff = mean(chosen.map(r => r.intensity)) - mean(everyone.map(r => r.intensity));
    const severity = diff > 0.2 ? "more severe than the average attack"
      : diff < -0.2 ? "less severe than the average attack" : "about as severe as the average attack";
    if (chosen[0].attacker === "Unattributed") return `${count}, ${severity}.`;
    const state = mean(chosen.map(r => (r.actor === "State" || r.actor === "State affiliated" ? 1 : 0))) * 100;
    return `${count}, ${pyFixed(state, 0)}% of them by a state or a group it backs, ${severity}.`;
  }

  function dumbbell(labels, allShare, selShare, showSelection, { left = 4, bottom = 4 } = {}) {
    const data = [];
    if (showSelection) {
      labels.forEach((label, i) => data.push({
        type: "scatter", x: [allShare[i], selShare[i]], y: [label, label], mode: "lines",
        line: { color: RULE, width: 3 }, hoverinfo: "skip", showlegend: false,
      }));
    }
    data.push({ type: "scatter", x: allShare, y: labels, mode: "markers", name: "All incidents",
      marker: { size: 10, color: "white", line: { color: INK_SOFT, width: 1.5 } },
      hovertemplate: "All incidents: %{x:.0f}%<extra></extra>" });
    if (showSelection) {
      data.push({ type: "scatter", x: selShare, y: labels, mode: "markers", name: "This selection",
        marker: { size: 11, color: ACCENT }, hovertemplate: "This selection: %{x:.0f}%<extra></extra>" });
    }
    const layout = {
      xaxis: { range: [-2, 102], ticksuffix: "%", gridcolor: "#eef0f2", zeroline: false, tickfont: { size: 10 },
        fixedrange: true },
      yaxis: { autorange: "reversed", tickmode: "array", tickvals: labels, tickfont: { size: 12 }, fixedrange: true },
    };
    return { data, layout: tidy(layout, { top: 4, left, bottom }) };
  }

  function typesFigure(chosen, everyone) {
    const share = (rows, t) => (rows.length ? mean(rows.map(r => r.types[t])) * 100 : 0);
    const allShare = ATTACK_LABELS.map((_, t) => share(everyone, t));
    const selShare = ATTACK_LABELS.map((_, t) => share(chosen, t));
    return dumbbell(ATTACK_LABELS, allShare, selShare, chosen.length > 0, { left: 190, bottom: 22 });
  }

  function sectorsFigure(chosen, everyone) {
    const share = (rows, s) => (rows.length ? mean(rows.map(r => r.sectors[s])) * 100 : 0);
    const fig = dumbbell(SECTORS, SECTORS.map((_, s) => share(everyone, s)), SECTORS.map((_, s) => share(chosen, s)),
      chosen.length > 0, { left: 190 });
    fig.layout.xaxis.showticklabels = false;
    return fig;
  }

  function severityFigure(chosen, everyone) {
    const meanAll = everyone.length ? mean(everyone.map(r => r.intensity)) : 0;
    const meanSel = chosen.length ? mean(chosen.map(r => r.intensity)) : 0;
    const data = [{
      type: "bar", y: ["This selection", "All incidents"], x: [meanSel, meanAll], orientation: "h",
      marker: { color: [ACCENT, "#d5dae0"], line: { width: 0 } }, width: 0.55,
      text: [pyFixed(meanSel, 1), pyFixed(meanAll, 1)], textposition: "outside", textfont: { size: 12 },
      cliponaxis: false, hovertemplate: "%{y}: %{x:.1f} on average<extra></extra>",
    }];
    const layout = {
      xaxis: { range: [0, 6.5], visible: false, fixedrange: true },
      uniformtext: { minsize: 12, mode: "show" },
      yaxis: { tickfont: { size: 12 }, fixedrange: true, autorange: "reversed" },
    };
    return { data, layout: tidy(layout, { top: 2, left: 110 }) };
  }

  // --- selection and the whole view ---------------------------------------------------------

  function showingSentence(years) {
    if (years[0] === FIRST_YEAR && years[1] === LAST_YEAR) return "Covering every year from 2000 to 2024.";
    return `Covering ${years[0]} to ${years[1]} only.`;
  }

  function presetSelection(i) {
    const sel = JSON.parse(JSON.stringify(DEFAULT));
    if (i === 0) {
      Object.assign(sel, { attacker: "Russia", victim: "Ukraine", scope: "pair", shown_victims: matrixAxes(sel.years).victims });
    } else if (i === 1) {
      sel.years = [CRITERIA_CHANGE, LAST_YEAR];
    } else {
      Object.assign(sel, { attacker: "China", scope: "attacker" });
    }
    return sel;
  }

  function presetCaption(i) {
    if (i === 0) {
      const rows = firstOfEach(pairs.filter(r => r.attacker === "Russia" && r.victim === "Ukraine"));
      const late = rows.filter(r => r.year >= 2022).length;
      return `${late} of the ${rows.length} recorded Russian attacks on Ukraine began in 2022 or later, ` +
        "the year of the full scale invasion.";
    }
    if (i === 1) {
      const untraced = rows => pyFixed(mean(rows.map(r => (r.attributed ? 0 : 1))) * 100, 0);
      return `${untraced(incidents.filter(r => r.year >= CRITERIA_CHANGE))}% of incidents in 2023 and 2024 have no ` +
        `named attacker, against ${untraced(incidents.filter(r => r.year < CRITERIA_CHANGE))}% before. Part of the ` +
        "jump comes from EuRepoC recording more kinds of incident from 2023.";
    }
    const seen = new Set();
    const targets = pairs.filter(r => r.attacker === "China" && r.victim !== "China" && r.victim !== "Unspecified victim")
      .filter(r => { const k = r.id + "|" + r.victim; return seen.has(k) ? false : (seen.add(k), true); });
    const named = topCounts(targets.map(r => r.victim), 3).map(c => (c === "USA" || c === "UK" ? `the ${c}` : c));
    return `China's most common target is ${named[0]}, followed by ${named[1]} and ${named[2]}.`;
  }

  function matchingPreset(sel) {
    for (let i = 0; i < PRESETS.length; i++) {
      const want = presetSelection(i);
      if (["years", "attacker", "victim", "scope"].every(k => JSON.stringify(want[k]) === JSON.stringify(sel[k] ?? null))) return i;
    }
    return null;
  }

  // mirrors update_selection in app.py: returns the new selection after one user action
  function nextSelection(current, action) {
    const sel = JSON.parse(JSON.stringify(current));
    if (action.kind === "reset") return JSON.parse(JSON.stringify(DEFAULT));
    if (action.kind === "preset") return presetSelection(action.index);
    if (action.kind === "clear-years") sel.years = [FIRST_YEAR, LAST_YEAR];
    if (action.kind === "clear-pair") Object.assign(sel, { attacker: "Unattributed", victim: null, scope: "attacker" });
    if (action.kind === "timeline") {
      const selected = action.selected;
      if (selected === null) {
        sel.years = [FIRST_YEAR, LAST_YEAR];
      } else if (selected && selected.range) {
        let [lo, hi] = selected.range.x;
        lo = Math.max(FIRST_YEAR, pyRound(lo));
        hi = Math.min(LAST_YEAR, pyRound(hi));
        sel.years = [lo, Math.max(lo, hi)];
      }
    }
    if (action.kind === "matrix" && action.point) {
      const point = action.point;
      const { rows, cols, victims } = matrixAxes(sel.years);
      if ((point.curveNumber || 0) <= 1 && point.z !== undefined) {
        const r = pyRound(point.y), c = pyRound(point.x);
        if (r >= 0 && r < rows.length && c >= 0 && c < cols.length) {
          Object.assign(sel, { attacker: rows[r], victim: cols[c], scope: "pair", shown_victims: victims });
        }
      } else {
        const r = pyRound(point.y);
        if (r >= 0 && r < rows.length) Object.assign(sel, { attacker: rows[r], victim: null, scope: "attacker" });
      }
    }
    return sel;
  }

  // mirrors redraw in app.py
  function view(sel) {
    const years = sel.years;
    const df = filterYears(pairs, years);
    const chosen = firstOfEach(chosenRows(df, sel));
    const everyone = firstOfEach(df);
    const yearsOn = years[0] !== FIRST_YEAR || years[1] !== LAST_YEAR;
    const pairOn = !(sel.attacker === "Unattributed" && sel.scope === "attacker");
    const active = matchingPreset(sel);
    return {
      timeline: timelineFigure(years, sel),
      matrix: matrixFigure(years, sel),
      types: typesFigure(chosen, everyone),
      sectors: sectorsFigure(chosen, everyone),
      severity: severityFigure(chosen, everyone),
      title: profileName(sel),
      summary: profileSummary(chosen, everyone),
      blame: blameSentence(chosen),
      scope: active !== null ? presetCaption(active) : showingSentence(years),
      activePreset: active,
      yearsText: `${years[0]} to ${years[1]}`,
      yearsOn, pairOn,
    };
  }

  const api = { load, view, nextSelection, DEFAULT, PRESETS, BLUES, BIN_LABELS, ACCENT, pyFixed };
  if (typeof module !== "undefined") module.exports = api; else root.Figures = api;
})(this);