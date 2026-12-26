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
TOP_ATTACKERS, TOP_VICTIMS = 10, 10

ATTACK_TYPES = ["Data theft", "Data theft & Doxing", "Disruption",
                "Hijacking with Misuse", "Hijacking without Misuse", "Ransomware"]
ATTACK_LABELS = {
    "Data theft": "Data theft",
    "Data theft & Doxing": "Theft and leaking",
    "Disruption": "Disruption",
    "Hijacking with Misuse": "System takeover, misused",
    "Hijacking without Misuse": "System takeover only",
    "Ransomware": "Ransomware",
}
SECTORS = ["State institutions", "Critical infrastructure", "Social groups"]
ALL = "All sectors"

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
# matrix cells are coloured in fixed bins so the key can be read as numbers
BINS = [(1, 5), (6, 20), (21, 50), (51, None)]
BIN_LABELS = ["1–5", "6–20", "21–50", "more than 50"]
BLUES = ["#f6f8fa", "#dde6f0", "#a9bdd4", "#6e8fb5", "#1f3a5f"]
GREYS = ["#f6f6f6", "#e6e7e9", "#c6c9cd", "#91969d", "#5b616a"]


def stepped(colours):
    """Turn a list of colours into a Plotly colour scale with hard steps, one per bin."""
    scale, n = [], len(colours)
    for i, colour in enumerate(colours):
        scale += [[i / n, colour], [(i + 1) / n, colour]]
    return scale


def bin_of(value):
    for i, (low, high) in enumerate(BINS, start=1):
        if value >= low and (high is None or value <= high):
            return i
    return 0
SANS = "IBM Plex Sans, Helvetica Neue, Arial, sans-serif"
FONT = dict(family=SANS, size=12, color=INK)

TOTAL = len(incidents)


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


# --- timeline ----------------------------------------------------------------------------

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

    fig.add_vrect(x0=CRITERIA_CHANGE - 0.5, x1=LAST_YEAR + 0.5, fillcolor="#f1f2f4", line_width=0,
                  layer="below")
    fig.add_annotation(x=LAST_YEAR + 0.5, y=top, xanchor="right", yanchor="top", showarrow=False,
                       text="New recording<br>rules", align="right", font=dict(size=10, color=INK_SOFT))
    if tuple(years) != (FIRST_YEAR, LAST_YEAR):
        fig.add_vrect(x0=years[0] - 0.5, x1=years[1] + 0.5, fillcolor="rgba(194,24,91,0.06)",
                      line=dict(color=ACCENT, width=1.5))

    fig.add_hline(y=0, line_color=INK, line_width=1)
    fig.add_annotation(x=FIRST_YEAR - 0.5, y=top * 0.8, xanchor="left", showarrow=False,
                       text="Attacker known", font=dict(size=12, color=INK))
    fig.add_annotation(x=FIRST_YEAR - 0.5, y=-bottom * 0.8, xanchor="left", showarrow=False,
                       text="No known attacker", font=dict(size=12, color=INK_SOFT))

    fig.update_layout(barmode="relative", bargap=0.12, dragmode="select", selectdirection="h",
                      legend=dict(orientation="h", x=1, xanchor="right", y=1.2, font=dict(size=11),
                                  itemclick=False, itemdoubleclick=False))
    fig.update_xaxes(range=[FIRST_YEAR - 0.6, LAST_YEAR + 0.6], dtick=2, showgrid=False,
                     tickfont=dict(size=11), fixedrange=True)
    fig.update_yaxes(tickvals=ticks, ticktext=[str(abs(t)) for t in ticks], range=[-bottom, top],
                     gridcolor="#eef0f2", zeroline=False, tickfont=dict(size=10), fixedrange=True)
    tidy(fig, 160, top=24)
    fig.update_layout(showlegend=True)
    return fig


# --- matrix ------------------------------------------------------------------------------

def matrix_axes(sector, years):
    df = filter_years(filter_sector(pairs, sector), years)
    named = df[df["attacker"] != "Unattributed"]
    attackers = named["attacker"].value_counts().head(TOP_ATTACKERS).index.tolist()
    victims = df["victim"].value_counts().head(TOP_VICTIMS).index.tolist()
    return df, ["Unattributed"] + attackers, victims + ["Other"], victims


def matrix_figure(sector, years, selection):
    df, rows, cols, victims = matrix_axes(sector, years)
    sub = df[df["attacker"].isin(rows)].copy()
    sub["victim"] = sub["victim"].where(sub["victim"].isin(victims), "Other")
    table = (sub.groupby(["attacker", "victim"])["incident_id"].nunique()
             .unstack(fill_value=0).reindex(index=rows, columns=cols, fill_value=0))
    totals = table.sum(axis=1)

    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.86, 0.14],
                        horizontal_spacing=0.015)

    def cells(part, first_row, colours, who):
        z = part.values
        text = [[str(int(v)) if v else "" for v in r] for r in z]
        return go.Heatmap(z=[[bin_of(v) for v in r] for r in z], zmin=-0.5, zmax=len(BINS) + 0.5,
                          x=list(range(len(cols))), y=list(range(first_row, first_row + len(z))),
                          text=text, texttemplate="%{text}", textfont=dict(size=12),
                          colorscale=stepped(colours), showscale=False, xgap=2, ygap=2,
                          customdata=[[(part.index[i], c, int(z[i][j])) for j, c in enumerate(cols)]
                                      for i in range(len(z))],
                          hovertemplate=f"{who}%{{customdata[0]}} → %{{customdata[1]}}: "
                                        f"%{{customdata[2]}} incidents<extra></extra>")

    fig.add_trace(cells(table.iloc[:1], 0, GREYS, "No known attacker: "), 1, 1)
    if len(table) > 1:
        fig.add_trace(cells(table.iloc[1:], 1, BLUES, ""), 1, 1)

    colours = ["#cfd2d6"] + ["#8aa5c4"] * (len(rows) - 1)
    if selection.get("attacker") in rows and selection.get("scope") == "attacker":
        colours[rows.index(selection["attacker"])] = ACCENT
    fig.add_bar(y=list(range(len(rows))), x=totals.values, orientation="h", marker_color=colours,
                marker_line_width=0, text=totals.values, textposition="outside",
                textfont=dict(size=11, color=INK_SOFT), cliponaxis=False, customdata=rows,
                hovertemplate="%{customdata}: %{x} across the targets shown (an incident with several "
                              "victims counts once for each). Click to see them all<extra></extra>",
                row=1, col=2)

    if selection.get("attacker") in rows:
        r = rows.index(selection["attacker"])
        if selection.get("scope") == "pair" and selection.get("victim") in cols:
            c = cols.index(selection["victim"])
            fig.add_shape(type="rect", x0=c - 0.5, x1=c + 0.5, y0=r - 0.5, y1=r + 0.5,
                          line=dict(color=ACCENT, width=3), row=1, col=1)
        else:
            fig.add_shape(type="rect", x0=-0.5, x1=len(cols) - 0.5, y0=r - 0.5, y1=r + 0.5,
                          line=dict(color=ACCENT, width=2.5), row=1, col=1)
    fig.add_shape(type="line", x0=-0.5, x1=len(cols) - 0.5, y0=0.5, y1=0.5,
                  line=dict(color=INK, width=1.2), row=1, col=1)

    fig.update_yaxes(tickvals=list(range(len(rows))), ticktext=["No known attacker"] + rows[1:],
                     autorange="reversed", ticks="", showgrid=False, zeroline=False,
                     tickfont=dict(size=12), fixedrange=True, row=1, col=1)
    fig.update_xaxes(tickvals=list(range(len(cols))), ticktext=cols, side="top", tickangle=-35,
                     ticks="", showgrid=False, zeroline=False, tickfont=dict(size=12),
                     fixedrange=True, row=1, col=1)
    fig.update_xaxes(visible=False, range=[0, max(totals.max(), 1) * 1.5], fixedrange=True, row=1, col=2)
    fig.add_annotation(text="Total", x=0.02, y=1.0, xref="x2 domain", yref="y2 domain", xanchor="left",
                       yanchor="bottom", showarrow=False, font=dict(size=11, color=INK_SOFT))
    return tidy(fig, 455, top=66)


# --- profile -----------------------------------------------------------------------------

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
    return f"{who} → all targets"


def profile_summary(chosen, everyone):
    n = len(chosen)
    if n == 0:
        return "No incidents here. Pick a cell with a number."
    parts = [f"{n} incident{'s' if n != 1 else ''}"]
    if chosen["attacker"].iloc[0] != "Unattributed":
        state = chosen["actor_type"].isin(["State", "State affiliated"]).mean() * 100
        parts.append(f"{state:.0f}% state backed")
    diff = chosen["intensity"].mean() - everyone["intensity"].mean()
    parts.append("more severe than average" if diff > 0.2 else
                 "less severe than average" if diff < -0.2 else "average severity")
    return ", ".join(parts)


def dumbbell(labels, all_share, sel_share, show_selection, height, legend):
    """Grey ring = every incident shown, raspberry dot = the selection, joined by a line."""
    fig = go.Figure()
    if show_selection:
        for label, a, s in zip(labels, all_share, sel_share):
            fig.add_scatter(x=[a, s], y=[label, label], mode="lines", line=dict(color=RULE, width=3),
                            hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=all_share, y=labels, mode="markers", name="All incidents",
                    marker=dict(size=10, color="white", line=dict(color=INK_SOFT, width=1.5)),
                    hovertemplate="All incidents: %{x:.0f}%<extra></extra>")
    if show_selection:
        fig.add_scatter(x=sel_share, y=labels, mode="markers", name="This selection",
                        marker=dict(size=11, color=ACCENT),
                        hovertemplate="This selection: %{x:.0f}%<extra></extra>")
    fig.update_xaxes(range=[-2, 102], ticksuffix="%", gridcolor="#eef0f2", zeroline=False,
                     tickfont=dict(size=10), fixedrange=True)
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=12), fixedrange=True)
    tidy(fig, height, top=26 if legend else 4)
    if legend:
        fig.update_layout(showlegend=True, legend=dict(orientation="h", x=0, y=1.2, font=dict(size=11)))
    return fig


def types_figure(chosen, everyone):
    labels = [ATTACK_LABELS[t] for t in ATTACK_TYPES]
    all_share = [everyone[t].mean() * 100 if len(everyone) else 0 for t in ATTACK_TYPES]
    sel_share = [chosen[t].mean() * 100 if len(chosen) else 0 for t in ATTACK_TYPES]
    return dumbbell(labels, all_share, sel_share, len(chosen) > 0, 190, legend=True)


def sectors_figure(chosen, everyone):
    def share(rows, sector):
        return rows["sectors"].str.contains(sector, regex=False).mean() * 100 if len(rows) else 0
    all_share = [share(everyone, s) for s in SECTORS]
    sel_share = [share(chosen, s) for s in SECTORS]
    return dumbbell(SECTORS, all_share, sel_share, len(chosen) > 0, 100, legend=False)


def severity_figure(chosen, everyone):
    mean_all = everyone["intensity"].mean() if len(everyone) else 0
    mean_sel = chosen["intensity"].mean() if len(chosen) else 0
    fig = go.Figure()
    fig.add_bar(y=["This selection", "All incidents"], x=[mean_sel, mean_all], orientation="h",
                marker_color=[ACCENT, "#d5dae0"], marker_line_width=0, width=0.55,
                text=[f"{mean_sel:.1f}", f"{mean_all:.1f}"], textposition="outside",
                textfont=dict(size=12), cliponaxis=False,
                hovertemplate="%{y}: average intensity %{x:.1f}<extra></extra>")
    fig.update_xaxes(range=[0, 6], showgrid=False, zeroline=False, tickvals=[0, 2, 4, 6],
                     tickfont=dict(size=10), fixedrange=True)
    fig.update_yaxes(tickfont=dict(size=12), fixedrange=True, autorange="reversed")
    return tidy(fig, 80, top=2)


# --- page --------------------------------------------------------------------------------

app = Dash(__name__, title="Cyber conflict between countries, 2000 to 2024", external_stylesheets=[
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600"
    "&family=Newsreader:opsz,wght@6..72,400;6..72,600&display=swap"])
server = app.server

DEFAULT = {"years": [FIRST_YEAR, LAST_YEAR], "attacker": "Unattributed", "victim": None,
           "scope": "attacker", "shown_victims": []}
GRAPH = {"displayModeBar": False}

app.layout = html.Div(className="page", children=[
    html.Header(className="masthead", children=[
        html.Div([
            html.H1("Cyber conflict between countries, 2000 to 2024", className="headline"),
            html.P(f"Who attacks whom online, and how much can be traced to an attacker? {TOTAL:,} "
                   "politically relevant incidents recorded by EuRepoC.", className="subline"),
        ]),
        html.Button("Start again", id="reset", className="reset"),
    ]),

    html.Section(className="block", children=[
        html.Div(className="section-head", children=[
            html.H2("How many attacks could be traced each year?"),
            html.Span(id="years-chip", className="chip", children=[
                html.Span(id="years-text"), html.Button("✕", id="clear-years", title="Show all years")]),
        ]),
        html.P("Above the line the attacker is known, coloured by type; below it, hatched, nobody knows. "
               "Drag across years to focus the page.", className="encoding"),
        dcc.Graph(id="timeline", config=GRAPH),
    ]),

    html.Div(className="main-grid", children=[
        html.Section(className="block", children=[
            html.Div(className="section-head", children=[
                html.H2("Who attacks whom?"),
                html.Div(className="bin-key", children=[html.Span("Incidents", className="key-label")] + [
                    html.Span([html.I(style={"background": colour}), label])
                    for colour, label in zip(BLUES[1:], BIN_LABELS)]),
            ]),
            html.P("Attackers down the side, victims along the top; grey row = no known attacker. "
                   "Click a cell or a total.", className="encoding"),
            dcc.Graph(id="matrix", config=GRAPH),
        ]),
        html.Aside(className="profile", children=[
            html.Div(className="profile-head", children=[
                html.Div(id="profile-title", className="profile-title"),
                html.Button("✕", id="clear-pair", className="clear", title="Back to no known attacker"),
            ]),
            html.P(id="profile-summary", className="profile-summary"),
            html.P(id="profile-scope", className="profile-scope"),
            html.H3("Type of attack", className="minor"),
            dcc.Graph(id="types", config=GRAPH),
            html.H3("Which sectors were hit (one incident can hit several)", className="minor"),
            dcc.Graph(id="sectors", config=GRAPH),
            html.H3("Average severity (EuRepoC intensity score)", className="minor"),
            dcc.Graph(id="severity", config=GRAPH),
        ]),
    ]),

    html.Div(className="key-strip", children=[
        html.Span([html.I(className="swatch hatch"), "No known attacker"]),
        html.Span([html.I(className="swatch", style={"background": BLUES[4]}), "More incidents"]),
        html.Span([html.I(className="swatch", style={"background": ACCENT}), "Your selection"]),
        html.Span([html.I(className="swatch", style={"background": "#f1f2f4"}),
                   "Shaded years: new recording rules from 2023"]),
    ]),
    html.Details(className="about", children=[
        html.Summary("About this data"),
        html.Div(className="about-body", children=[
            html.P("Source: European Repository of Cyber Incidents (EuRepoC), Global Dataset v1.3, "
                   "CC BY-NC 4.0. Only incidents with a political dimension are included."),
            html.P("From 2023 EuRepoC widened the kinds of incident it records, so part of the rise in "
                   "the shaded years reflects a change in rules rather than only more attacks."),
            html.P("Matrix cells are coloured in four bins (1–5, 6–20, 21–50, more than 50) and print their "
                   "exact count. An incident hitting several countries counts once per victim in the matrix, "
                   "but once in the timeline and the profile."),
            html.P("92 incidents have no start date and are placed in the year of the nearest later date "
                   "EuRepoC recorded."),
        ]),
    ]),
    dcc.Store(id="selection", data=DEFAULT),
])


def showing_sentence(years):
    if tuple(years) == (FIRST_YEAR, LAST_YEAR):
        return "Showing all years, 2000 to 2024."
    return f"Showing {years[0]} to {years[1]} only."


@app.callback(
    Output("selection", "data"),
    Input("timeline", "selectedData"),
    Input("matrix", "clickData"),
    Input("clear-years", "n_clicks"),
    Input("clear-pair", "n_clicks"),
    Input("reset", "n_clicks"),
    State("selection", "data"),
    prevent_initial_call=True,
)
def update_selection(selected, clicked, _cy, _cp, _reset, current):
    sector = ALL
    sel = dict(current)
    trigger = ctx.triggered_id
    if trigger == "reset":
        return dict(DEFAULT)
    if trigger == "clear-years":
        sel["years"] = [FIRST_YEAR, LAST_YEAR]
    if trigger == "clear-pair":
        sel.update(attacker="Unattributed", victim=None, scope="attacker")
    if trigger == "timeline":
        # redrawing sends an empty selection; only a double click (None) clears the years
        if selected is None:
            sel["years"] = [FIRST_YEAR, LAST_YEAR]
        elif selected.get("range"):
            lo, hi = selected["range"]["x"]
            lo, hi = max(FIRST_YEAR, round(lo)), min(LAST_YEAR, round(hi))
            sel["years"] = [lo, max(lo, hi)]
    if trigger == "matrix" and clicked:
        point = clicked["points"][0]
        _, rows, cols, victims = matrix_axes(sector, sel["years"])
        if point.get("curveNumber", 0) <= 1 and "z" in point:
            r, c = int(round(point["y"])), int(round(point["x"]))
            if 0 <= r < len(rows) and 0 <= c < len(cols):
                sel.update(attacker=rows[r], victim=cols[c], scope="pair", shown_victims=victims)
        else:
            r = int(round(point["y"]))
            if 0 <= r < len(rows):
                sel.update(attacker=rows[r], victim=None, scope="attacker")
    return sel


@app.callback(
    Output("timeline", "figure"),
    Output("matrix", "figure"),
    Output("types", "figure"),
    Output("sectors", "figure"),
    Output("severity", "figure"),
    Output("profile-title", "children"),
    Output("profile-summary", "children"),
    Output("profile-scope", "children"),
    Output("years-text", "children"),
    Output("years-chip", "style"),
    Output("clear-pair", "style"),
    Input("selection", "data"),
)
def redraw(sel):
    sector = ALL
    years = sel["years"]
    df = filter_years(filter_sector(pairs, sector), years)
    chosen = chosen_rows(df, sel).drop_duplicates("incident_id")
    everyone = df.drop_duplicates("incident_id")
    years_on = tuple(years) != (FIRST_YEAR, LAST_YEAR)
    pair_on = not (sel["attacker"] == "Unattributed" and sel.get("scope") == "attacker")
    hide = {"display": "none"}
    return (
        timeline_figure(sector, years),
        matrix_figure(sector, years, sel),
        types_figure(chosen, everyone),
        sectors_figure(chosen, everyone),
        severity_figure(chosen, everyone),
        profile_name(sel),
        profile_summary(chosen, everyone),
        showing_sentence(years),
        f"{years[0]} to {years[1]}", {} if years_on else hide,
        {} if pair_on else hide,
    )


if __name__ == "__main__":
    app.run(debug=False)