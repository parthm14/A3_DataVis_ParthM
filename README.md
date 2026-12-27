# Cyber conflict between countries, 2000 to 2024

An interactive, single screen visualisation of the European Repository of Cyber Incidents (EuRepoC) data. It asks which countries attack which online, how severe those attacks are, and how often anyone can be blamed for them.

**Live page:** https://parthm14.github.io/A3_DataVis_ParthM/

CS7DS4 / CSU44056 Data Visualisation, Assignment 3, Trinity College Dublin, 2026/27. Parth Maheshwari (22331169).

## What the page shows

The page has three linked views:

1. **Timeline.** Incidents per year. Bars above the line have a named attacker, coloured by the kind of actor. Hatched bars below the line had no attacker identified. Dragging across the timeline filters the rest of the page to those years. When something is selected in the matrix, its yearly count is drawn as a line with its own scale on the right.
2. **Matrix.** The ten most active named attackers (rows) against the ten most targeted countries (columns), plus a row for attacks with no identified attacker. Cells are shaded in four bins and show the exact count. Clicking a cell, or a row total, selects it.
3. **Profile.** Compares the current selection with all incidents in the chosen years: kinds of attack, sectors targeted, and average severity on EuRepoC's 0 to 11 scale. It also says who publicly named the attacker (the attackers themselves, security researchers, the target, the media or a third party) and how long that usually took.

Three starting points under the title (Russia and Ukraine, untraced attacks in 2023 to 2024, China) set the view in one click and add a sentence explaining what it shows. Every number in those sentences is calculated from the data.

## Data

- EuRepoC Global Dataset of Cyber Incidents v1.3 and the EuRepoC dyadic dataset v0.1, both licensed under CC BY-NC 4.0. Source: https://eurepoc.eu
- The raw files are in `data/raw/`. The cleaned files used by the page are in `data/clean/`.
- No incidents are dropped. The 92 incidents with no start date are placed in the year of the next date EuRepoC recorded for them (end date, attribution date, or date added to the database). The partial year 2025 is left out.

## Running it

The live page needs nothing installed. To rebuild or run it yourself:

```
pip install -r requirements.txt
python src/clean_data.py      # raw data -> data/clean/
python src/build_site.py      # data/clean/ -> docs/ (the website)
```

Then open `docs/index.html` in a browser. It works straight from the file, with no server.

The same visualisation also runs as a Python Dash app, which was used to develop and check the design:

```
python src/app.py             # then open http://127.0.0.1:8050
```

The browser version in `docs/figures.js` follows `src/app.py` function by function. Both versions were checked against each other on 380 selections, and produced the same charts and text.

## Files

```
data/raw/            EuRepoC source files
data/clean/          incidents.csv and pairs.csv, made by clean_data.py
src/clean_data.py    cleaning and date estimation
src/app.py           Dash version of the visualisation
src/assets/style.css page styling, shared by both versions
src/build_site.py    exports the data and builds docs/
docs/                the published website (GitHub Pages)
```

## Tools

Python (pandas, Plotly, Dash) for cleaning, analysis and design. Plotly.js runs the published page. The typeface is Source Serif 4 (Adobe, SIL Open Font License), stored in `docs/fonts/`.