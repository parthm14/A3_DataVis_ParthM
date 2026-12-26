"""Who attacks whom online? An interactive view of the EuRepoC cyber incident data, 2000 to 2024.

Run locally:  python src/app.py   then open http://127.0.0.1:8050
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, ctx, dcc, html
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"

incidents = pd.read_csv(CLEAN / "incidents.csv")
pairs = pd.read_csv(CLEAN / "pairs.csv")

FIRST_YEAR, LAST_YEAR = 2000, 2024
CRITERIA_CHANGE = 2023
TOP_ATTACKERS, TOP_VICTIMS = 12, 13

ATTACK_TYPES = ["Data theft", "Data theft & Doxing", "Disruption",
                "Hijacking with Misuse", "Hijacking without Misuse", "Ransomware"]
ATTACK_LABELS = {
    "Data theft": "Data theft",
    "Data theft & Doxing": "Theft and leaking",
    "Disruption": "Disruption",
    "Hijacking with Misuse": "Hijacking, misused",
    "Hijacking without Misuse": "Hijacking, not misused",
    "Ransomware": "Ransomware",
}
IN_A_SENTENCE = {
    "Data theft": "data theft",
    "Data theft & Doxing": "stealing and leaking data",
    "Disruption": "disruption",
    "Hijacking with Misuse": "taking over systems and misusing them",
    "Hijacking without Misuse": "taking over systems without misusing them",
    "Ransomware": "ransomware",
}
SECTORS = ["All sectors", "State institutions", "Critical infrastructure", "Social groups"]

INK = "#1c2733"
INK_SOFT = "#55606b"
RULE = "#d9dee3"
ACCENT = "#c2185b"
UNKNOWN = "#8a9099"
ACTOR_ORDER = ["State", "State affiliated", "Non state group", "Individual hacker", "Unknown type"]
ACTOR_COLOURS = {
    "State": "#1f3a5f",
    "State affiliated": "#6e8fb5",
    "Non state group": "#c98a1b",
    "Individual hacker": "#3a8d8c",
    "Unknown type": "#c9d1da",
}
MATRIX_SCALE = [[0, "#f6f8fa"], [0.04, "#e3eaf2"], [0.35, "#8aa5c4"], [1, "#1f3a5f"]]
UNKNOWN_SCALE = [[0, "#f6f6f6"], [0.04, "#e4e5e7"], [1, "#5b616a"]]
SANS = "IBM Plex Sans, Helvetica Neue, Arial, sans-serif"
FONT = dict(family=SANS, size=12, color=INK)

# headline figures, worked out from the data rather than typed in
TOTAL = len(incidents)
HIDDEN_SHARE = round((~incidents["attributed"]).mean() * 100)
NAMED = pairs[pairs["attacker"] != "Unattributed"]
TOP_PAIR = NAMED.groupby(["attacker", "victim"])["incident_id"].nunique().idxmax()
TOP_PAIR_N = NAMED.groupby(["attacker", "victim"])["incident_id"].nunique().max()
BIG_FOUR = NAMED["attacker"].value_counts().head(4).index.tolist()


def filter_sector(df, sector):
    if sector == "All sectors":
        return df
    return df[df["sectors"].str.contains(sector, regex=False)]


def filter_years(df, years):
    return df[(df["year"] >= years[0]) & (df["year"] <= years[1])]


def tidy(fig, height, top=8, left=4, right=4, bottom=4):
    fig.update_layout(
        height=height, margin=dict(l=left, r=right, t=top, b=bottom), font=FONT,
        plot_bgcolor="white", paper_bgcolor="white", showlegend=False,
        hoverlabel=dict(bgcolor="white", bordercolor=RULE, font=dict(family=SANS, color=INK)),
    )
    return fig


# --- timeline: how much can be traced, year by year -------------------------------------

def timeline_figure(sector, years):
    df = filter_sector(incidents, sector)
    all_years = list(range(FIRST_YEAR, LAST_YEAR + 1))
    fig = go.Figure()

    known = df[df["attributed"]]
    for actor in ACTOR_ORDER:
        counts = known[known["actor_type"] == actor].groupby("year").size().reindex(all_years, fill_value=0)
        fig.add_bar(x=all_years, y=counts.values, name=actor, marker_color=ACTOR_COLOURS[actor],
                    marker_line_width=0,
                    hovertemplate=f"%{{x}}: %{{y}} by a {actor.lower()} actor<extra></extra>")

    hidden = df[~df["attributed"]].groupby("year").size().reindex(all_years, fill_value=0)
    fig.add_bar(x=all_years, y=-hidden.values, name="No known attacker", customdata=hidden.values,
                marker=dict(color="#eceef0", line=dict(color=UNKNOWN, width=0.6),
                            pattern=dict(shape="/", fgcolor=UNKNOWN, size=5, solidity=0.35)),
                hovertemplate="%{x}: %{customdata} with no known attacker<extra></extra>")

    up = int(known.groupby("year").size().max()) if len(known) else 1
    down = max(int(hidden.max()), 1)
    step = 200 if max(up, down) > 400 else 100 if max(up, down) > 150 else 25
    top, bottom = (up // step + 1) * step, (down // step + 1) * step
    ticks = list(range(-bottom, top + 1, step))

    fig.add_vrect(x0=CRITERIA_CHANGE - 0.5, x1=LAST_YEAR + 0.5, fillcolor="#f3f4f6", line_width=0,
                  layer="below")
    fig.add_annotation(x=CRITERIA_CHANGE - 1.6, y=top * 0.92, xanchor="right", yanchor="top",
                       showarrow=False, align="right", font=dict(size=11, color=INK_SOFT),
                       text="Shaded years: EuRepoC began recording a wider range of<br>"
                            "incidents in 2023, so part of the jump is a change in rules")
    if tuple(years) != (FIRST_YEAR, LAST_YEAR):
        fig.add_vrect(x0=years[0] - 0.5, x1=years[1] + 0.5, fillcolor="rgba(194,24,91,0.06)",
                      line=dict(color=ACCENT, width=1.5))

    fig.add_hline(y=0, line_color=INK, line_width=1)
    fig.add_annotation(x=FIRST_YEAR - 0.5, y=top * 0.85, xanchor="left", showarrow=False,
                       text="Attacker identified", font=dict(size=12, color=INK))
    fig.add_annotation(x=FIRST_YEAR - 0.5, y=-bottom * 0.85, xanchor="left", showarrow=False,
                       text="No known attacker", font=dict(size=12, color=INK_SOFT))

    fig.update_layout(barmode="relative", bargap=0.12, dragmode="select", selectdirection="h",
                      legend=dict(orientation="h", x=1, xanchor="right", y=1.18, font=dict(size=11),
                                  itemclick=False, itemdoubleclick=False))
    fig.update_xaxes(range=[FIRST_YEAR - 0.6, LAST_YEAR + 0.6], dtick=2, showgrid=False,
                     tickfont=dict(size=11), fixedrange=True)
    fig.update_yaxes(tickvals=ticks, ticktext=[str(abs(t)) for t in ticks], range=[-bottom, top],
                     gridcolor="#eef0f2", zeroline=False, tickfont=dict(size=10), fixedrange=True)
    tidy(fig, 175, top=22)
    fig.update_layout(showlegend=True)
    return fig


# --- matrix: who attacks whom, with totals and a trend per attacker -------------------------

def matrix_axes(sector, years):
    df = filter_years(filter_sector(pairs, sector), years)
    named = df[df["attacker"] != "Unattributed"]
    attackers = named["attacker"].value_counts().head(TOP_ATTACKERS).index.tolist()
    victims = df["victim"].value_counts().head(TOP_VICTIMS).index.tolist()
    return df, attackers, victims


def matrix_figure(sector, years, selection):
    df, attackers, victims = matrix_axes(sector, years)
    rows = ["Unattributed"] + attackers
    cols = victims + ["Other"]

    sub = df[df["attacker"].isin(rows)].copy()
    sub["victim"] = sub["victim"].where(sub["victim"].isin(victims), "Other")
    table = (sub.groupby(["attacker", "victim"])["incident_id"].nunique()
             .unstack(fill_value=0).reindex(index=rows, columns=cols, fill_value=0))
    # margins are the sums of the cells, so they read the same way as the grid
    row_totals = table.sum(axis=1)
    col_totals = table.sum(axis=0)

    fig = make_subplots(rows=2, cols=3, shared_xaxes="columns", shared_yaxes="rows",
                        column_widths=[0.76, 0.11, 0.13], row_heights=[0.13, 0.87],
                        horizontal_spacing=0.012, vertical_spacing=0.012)

    # main grid: the unknown row gets its own grey scale so it cannot swamp the named attackers
    def cells(table_part, first_row, scale, cmax, who):
        z = table_part.values.astype(float)
        text = [[str(int(v)) if v else "" for v in r] for r in z]
        return go.Heatmap(z=z, x=list(range(len(cols))), y=list(range(first_row, first_row + len(z))),
                          text=text, texttemplate="%{text}", textfont=dict(size=10),
                          colorscale=scale, zmin=0, zmax=cmax, showscale=False, xgap=1.5, ygap=1.5,
                          customdata=[[(table_part.index[i], c) for c in cols] for i in range(len(z))],
                          hovertemplate=f"{who}%{{customdata[0]}} → %{{customdata[1]}}: "
                                        f"%{{z}} incidents<extra></extra>")

    named_part = table.loc[attackers]
    cap = max(int(named_part.values.max() * 0.6), 5) if len(attackers) else 5
    fig.add_trace(cells(table.loc[["Unattributed"]], 0, UNKNOWN_SCALE,
                        max(int(table.loc["Unattributed"].max()), 1), "No known attacker: "), 2, 1)
    if len(attackers):
        fig.add_trace(cells(named_part, 1, MATRIX_SCALE, cap, ""), 2, 1)

    # totals along the top (attacks received) and right edge (attacks made)
    fig.add_bar(x=list(range(len(cols))), y=col_totals.values, marker_color="#b7c5d6",
                marker_line_width=0, row=1, col=1,
                hovertemplate="%{customdata}: %{y} incidents received from the attackers shown<extra></extra>",
                customdata=cols)
    bar_colours = ["#cfd2d6"] + ["#8aa5c4"] * len(attackers)
    fig.add_bar(y=list(range(len(rows))), x=row_totals.values, orientation="h", marker_color=bar_colours,
                marker_line_width=0, row=2, col=2, text=row_totals.values, textposition="outside",
                textfont=dict(size=10, color=INK_SOFT), cliponaxis=False, customdata=rows,
                hovertemplate="%{customdata}: %{x} incidents across the countries shown<extra></extra>")

    # one small trend line per attacker across the selected years
    span = list(range(years[0], years[1] + 1))
    for r, attacker in enumerate(rows):
        yearly = df[df["attacker"] == attacker].groupby("year")["incident_id"].nunique() \
            .reindex(span, fill_value=0)
        peak = max(yearly.max(), 1)
        ys = [r + 0.38 - 0.76 * v / peak for v in yearly.values]
        fig.add_scatter(x=span, y=ys, mode="lines", row=2, col=3,
                        line=dict(color=UNKNOWN if attacker == "Unattributed" else "#1f3a5f", width=1.3),
                        customdata=yearly.values,
                        hovertemplate=f"{attacker}, %{{x}}: %{{customdata}} incidents<extra></extra>")

    # selection outline
    if selection.get("attacker") in rows:
        r = rows.index(selection["attacker"])
        if selection.get("scope") == "pair" and selection.get("victim") in cols:
            c = cols.index(selection["victim"])
            fig.add_shape(type="rect", x0=c - 0.5, x1=c + 0.5, y0=r - 0.5, y1=r + 0.5,
                          line=dict(color=ACCENT, width=3), row=2, col=1)
        else:
            fig.add_shape(type="rect", x0=-0.5, x1=len(cols) - 0.5, y0=r - 0.5, y1=r + 0.5,
                          line=dict(color=ACCENT, width=2.5), row=2, col=1)

    fig.add_shape(type="line", x0=-0.5, x1=len(cols) - 0.5, y0=0.5, y1=0.5,
                  line=dict(color=INK, width=1.2), row=2, col=1)

    fig.update_yaxes(tickvals=list(range(len(rows))), ticktext=["No known attacker"] + attackers,
                     autorange="reversed", ticks="", showgrid=False, zeroline=False,
                     tickfont=dict(size=11), row=2, col=1, fixedrange=True)
    fig.update_yaxes(autorange="reversed", row=2, col=2, fixedrange=True)
    fig.update_yaxes(autorange="reversed", showticklabels=False, row=2, col=3, fixedrange=True,
                     range=[len(rows) - 0.5, -0.5])
    fig.update_xaxes(tickvals=list(range(len(cols))), ticktext=cols, side="top", tickangle=-38,
                     showticklabels=True, ticks="", showgrid=False, zeroline=False,
                     tickfont=dict(size=11), row=1, col=1, fixedrange=True)
    fig.update_xaxes(showticklabels=False, row=2, col=1, fixedrange=True)
    fig.update_xaxes(showticklabels=False, showgrid=False, zeroline=False, row=2, col=2,
                     range=[0, row_totals.max() * 1.45 if row_totals.max() else 1], fixedrange=True)
    fig.update_xaxes(showticklabels=False, showgrid=False, zeroline=False, row=2, col=3, fixedrange=True)
    fig.update_yaxes(showticklabels=False, showgrid=False, zeroline=False, row=1, col=1, fixedrange=True)
    for col in (2, 3):
        fig.update_xaxes(visible=False, row=1, col=col)
        fig.update_yaxes(visible=False, row=1, col=col)

    fig.add_annotation(text="Total", x=0.5, y=1.02, xref="x5 domain", yref="y5 domain",
                       showarrow=False, font=dict(size=11, color=INK_SOFT))
    fig.add_annotation(text=f"Trend {years[0]}–{years[1]}", x=0.5, y=1.02, xref="x6 domain",
                       yref="y6 domain", showarrow=False, font=dict(size=11, color=INK_SOFT))
    return tidy(fig, 450, top=78, left=4)


# --- profile: what the selected attacker did ---------------------------------------------------

def chosen_rows(df, selection):
    rows = df[df["attacker"] == selection["attacker"]]
    if selection.get("scope") != "pair":
        return rows
    if selection.get("victim") == "Other":
        return rows[~rows["victim"].isin(selection.get("shown_victims", []))]
    return rows[rows["victim"] == selection.get("victim")]


def profile_name(selection):
    who = "No known attacker" if selection["attacker"] == "Unattributed" else selection["attacker"]
    if selection.get("scope") == "pair" and selection.get("victim"):
        target = "other countries" if selection["victim"] == "Other" else selection["victim"]
        return f"{who} → {target}"
    return f"{who} → every target"


def profile_summary(chosen, everyone):
    n = len(chosen)
    if n == 0:
        return "No incidents for this selection. Pick a cell that shows a number."
    state = chosen["actor_type"].isin(["State", "State affiliated"]).mean() * 100
    main_type = max(ATTACK_TYPES, key=lambda t: chosen[t].mean())
    mean_sel, mean_all = chosen["intensity"].mean(), everyone["intensity"].mean()
    tone = "more severe than" if mean_sel > mean_all + 0.2 else "less severe than" \
        if mean_sel < mean_all - 0.2 else "about as severe as"
    parts = [f"{n} incident{'s' if n != 1 else ''}"]
    if chosen["attacker"].iloc[0] != "Unattributed":
        parts.append(f"{state:.0f}% by a state or state affiliated actor")
    return (f"{', '.join(parts)}. The most common form is {IN_A_SENTENCE[main_type]}, "
            f"and on average these attacks were {tone} the rest (intensity {mean_sel:.1f} against "
            f"{mean_all:.1f}).")


def types_figure(chosen, everyone):
    labels = [ATTACK_LABELS[t] for t in ATTACK_TYPES]
    all_share = [everyone[t].mean() * 100 if len(everyone) else 0 for t in ATTACK_TYPES]
    sel_share = [chosen[t].mean() * 100 if len(chosen) else 0 for t in ATTACK_TYPES]
    fig = go.Figure()
    for label, a, s in zip(labels, all_share, sel_share):
        fig.add_scatter(x=[a, s], y=[label, label], mode="lines", line=dict(color=RULE, width=3),
                        hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=all_share, y=labels, mode="markers", name="All incidents",
                    marker=dict(size=10, color="white", line=dict(color=INK_SOFT, width=1.5)),
                    hovertemplate="All incidents: %{x:.0f}%<extra></extra>")
    if len(chosen):
        fig.add_scatter(x=sel_share, y=labels, mode="markers", name="This selection",
                        marker=dict(size=11, color=ACCENT),
                        hovertemplate="This selection: %{x:.0f}%<extra></extra>")
    fig.update_xaxes(range=[-2, 102], ticksuffix="%", gridcolor="#eef0f2", zeroline=False,
                     tickfont=dict(size=10), fixedrange=True)
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=11), fixedrange=True)
    tidy(fig, 190, top=26, left=4)
    fig.update_layout(showlegend=True, legend=dict(orientation="h", x=0, y=1.18, font=dict(size=11)))
    return fig


def severity_figure(chosen, everyone):
    scores = list(range(0, 10))
    def share(rows):
        counts = rows["intensity"].clip(upper=9).value_counts().reindex(scores, fill_value=0)
        return (counts / max(len(rows), 1) * 100).values
    fig = go.Figure()
    fig.add_bar(x=scores, y=share(everyone), marker_color="#d5dae0", marker_line_width=0,
                hovertemplate="All incidents, intensity %{x}: %{y:.0f}%<extra></extra>")
    if len(chosen):
        fig.add_bar(x=scores, y=share(chosen), marker_color=ACCENT, marker_line_width=0,
                    hovertemplate="This selection, intensity %{x}: %{y:.0f}%<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08)
    fig.update_xaxes(tickvals=scores, ticktext=[str(s) for s in scores[:-1]] + ["9+"], tickfont=dict(size=10),
                     title=dict(text="EuRepoC intensity score, from no effect (0) to severe", font=dict(size=11)),
                     fixedrange=True)
    fig.update_yaxes(ticksuffix="%", gridcolor="#eef0f2", tickfont=dict(size=10), fixedrange=True)
    return tidy(fig, 150, top=6, bottom=4)


# --- page -----------------------------------------------------------------------------------------

app = Dash(__name__, title="Who attacks whom online?", external_stylesheets=[
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600"
    "&family=Newsreader:opsz,wght@6..72,400;6..72,600&display=swap"])
server = app.server

DEFAULT = {"years": [FIRST_YEAR, LAST_YEAR], "attacker": "Unattributed", "victim": None,
           "scope": "attacker", "shown_victims": []}

GRAPH = {"displayModeBar": False}

app.layout = html.Div(className="page", children=[
    html.Header(className="masthead", children=[
        html.H1("Half of all recorded cyber attacks have no known attacker", className="headline"),
        html.P(className="standfirst", children=[
            "Of ", html.Strong(f"{TOTAL:,} politically relevant cyber incidents"),
            " recorded between 2000 and 2024, ", html.Strong(f"{HIDDEN_SHARE}% were never traced"),
            " to a country. Where an attacker is known, ", html.Strong(", ".join(BIG_FOUR[:3]) +
            f" and {BIG_FOUR[3]}"), " account for most of it, and the busiest single rivalry is ",
            html.Strong(f"{TOP_PAIR[0]} against {TOP_PAIR[1]}"), f" with {TOP_PAIR_N} incidents.",
        ]),
    ]),

    html.Div(className="selection-bar", children=[
        html.Span("Targets in", className="control-label"),
        dcc.RadioItems(SECTORS, "All sectors", id="sector", className="pills", inline=True),
        html.Span("Focus:", className="focus-label"),
        html.Span(id="years-chip", className="chip", children=[
            html.Span(id="years-text"), html.Button("✕", id="clear-years", title="Show all years")]),
        html.Span(id="pair-chip", className="chip", children=[
            html.Span(id="pair-text"), html.Button("✕", id="clear-pair", title="Clear selection")]),
        html.Span(id="focus-empty", children="all years, every attacker"),
        html.Button("Start again", id="reset", className="reset"),
    ]),

    html.Section(className="timeline-block", children=[
        html.Div(className="section-head", children=[
            html.H2("Each year, how many attacks could be traced?"),
            html.Span("Drag across the years to focus everything below", className="hint"),
        ]),
        dcc.Graph(id="timeline", config=GRAPH),
    ]),

    html.Div(className="main-grid", children=[
        html.Section(children=[
            html.Div(className="section-head", children=[
                html.H2("Who attacks whom?"),
                html.Span("Each cell counts incidents from the attacker on the left against the country "
                          "on top. Click a cell to see what happened", className="hint"),
            ]),
            dcc.Graph(id="matrix", config=GRAPH),
        ]),
        html.Aside(className="profile", children=[
            html.Div(className="section-head", children=[html.H2("What did they do?")]),
            html.Div(id="profile-title", className="profile-title"),
            html.P(id="profile-summary", className="profile-summary"),
            dcc.RadioItems([{"label": "Only this pair", "value": "pair"},
                            {"label": "Everything this attacker did", "value": "attacker"}],
                           "attacker", id="scope", className="scope", inline=True),
            dcc.Graph(id="types", config=GRAPH),
            dcc.Graph(id="severity", config=GRAPH),
        ]),
    ]),

    html.Footer(className="notes", children=[
        html.P([html.Strong("Reading the colours. "),
                "Blue cells grow darker with more incidents; the scale stops at 60% of the largest named "
                "pair so smaller rivalries stay visible, and every cell prints its exact count. Hatched grey "
                "always means no known attacker."]),
        html.P([html.Strong("About the data. "),
                "European Repository of Cyber Incidents (EuRepoC), Global Dataset v1.3, CC BY-NC 4.0. "
                "Only incidents with a political dimension are included. 92 incidents have no start date "
                "and are placed in the year of the nearest later date EuRepoC recorded."]),
        html.P([html.Strong("Counting. "),
                "An incident hitting several countries is counted once for each victim country in the "
                "matrix, but only once in the timeline. One incident can involve several forms of attack."]),
    ]),
    dcc.Store(id="selection", data=DEFAULT),
])


@app.callback(
    Output("selection", "data"),
    Output("scope", "value"),
    Input("timeline", "selectedData"),
    Input("matrix", "clickData"),
    Input("scope", "value"),
    Input("clear-years", "n_clicks"),
    Input("clear-pair", "n_clicks"),
    Input("reset", "n_clicks"),
    State("selection", "data"),
    State("sector", "value"),
    prevent_initial_call=True,
)
def update_selection(selected, clicked, scope, _cy, _cp, _reset, current, sector):
    sel = dict(current)
    trigger = ctx.triggered_id
    if trigger == "reset":
        return dict(DEFAULT), "attacker"
    if trigger == "clear-years":
        sel["years"] = [FIRST_YEAR, LAST_YEAR]
    if trigger == "clear-pair":
        sel.update(attacker="Unattributed", victim=None, scope="attacker")
    if trigger == "timeline":
        # redrawing the chart sends an empty selection; only a double click (None) clears the years
        if selected is None:
            sel["years"] = [FIRST_YEAR, LAST_YEAR]
        elif selected.get("range"):
            lo, hi = selected["range"]["x"]
            lo, hi = max(FIRST_YEAR, round(lo)), min(LAST_YEAR, round(hi))
            sel["years"] = [lo, max(lo, hi)]
    if trigger == "matrix" and clicked:
        point = clicked["points"][0]
        if point.get("curveNumber", 0) <= 1 and isinstance(point.get("x"), (int, float)):
            _, attackers, victims = matrix_axes(sector, sel["years"])
            rows, cols = ["Unattributed"] + attackers, victims + ["Other"]
            r, c = int(round(point["y"])), int(round(point["x"]))
            if 0 <= r < len(rows) and 0 <= c < len(cols):
                sel.update(attacker=rows[r], victim=cols[c], scope="pair", shown_victims=victims)
    if trigger == "scope":
        sel["scope"] = scope if (scope == "attacker" or sel.get("victim")) else "attacker"
    return sel, sel["scope"]


@app.callback(
    Output("timeline", "figure"),
    Output("matrix", "figure"),
    Output("types", "figure"),
    Output("severity", "figure"),
    Output("profile-title", "children"),
    Output("profile-summary", "children"),
    Output("years-text", "children"),
    Output("years-chip", "style"),
    Output("pair-text", "children"),
    Output("pair-chip", "style"),
    Output("focus-empty", "style"),
    Input("selection", "data"),
    Input("sector", "value"),
)
def redraw(sel, sector):
    years = sel["years"]
    df = filter_years(filter_sector(pairs, sector), years)
    chosen = chosen_rows(df, sel).drop_duplicates("incident_id")
    everyone = df.drop_duplicates("incident_id")

    years_on = tuple(years) != (FIRST_YEAR, LAST_YEAR)
    pair_on = not (sel["attacker"] == "Unattributed" and sel.get("scope") == "attacker")
    show, hide = {}, {"display": "none"}
    return (
        timeline_figure(sector, years),
        matrix_figure(sector, years, sel),
        types_figure(chosen, everyone),
        severity_figure(chosen, everyone),
        profile_name(sel),
        profile_summary(chosen, everyone),
        f"{years[0]} to {years[1]}", show if years_on else hide,
        profile_name(sel), show if pair_on else hide,
        hide if (years_on or pair_on) else show,
    )


if __name__ == "__main__":
    app.run(debug=False)