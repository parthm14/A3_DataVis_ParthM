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
incidents["named_by"] = incidents["named_by"].fillna("")
pairs = pd.read_csv(CLEAN / "pairs.csv")

FIRST_YEAR, LAST_YEAR = 2000, 2024
CRITERIA_CHANGE = 2023
TOP_ATTACKERS, TOP_VICTIMS = 10, 10

ATTACK_TYPES = ["Data theft", "Data theft & Doxing", "Disruption",
                "Hijacking with Misuse", "Hijacking without Misuse", "Ransomware"]
ATTACK_LABELS = {
    "Data theft": "Data stolen",
    "Data theft & Doxing": "Data stolen and leaked",
    "Disruption": "Services disrupted",
    "Hijacking with Misuse": "Systems hijacked and misused",
    "Hijacking without Misuse": "Systems hijacked, not misused",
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
ACTOR_NAMES = {
    "State": "A state",
    "State affiliated": "State backed",
    "Non state group": "Independent group",
    "Individual hacker": "Lone hacker",
    "Unknown type": "Unclear",
}
ACTOR_COLOURS = {
    "State": "#1f3a5f",
    "State affiliated": "#6e8fb5",
    "Non state group": "#c98a1b",
    "Individual hacker": "#3a8d8c",
    "Unknown type": "#c9d1da",
}
# matrix cells are coloured in fixed bins so the key can be read as numbers
BINS = [(1, 5), (6, 20), (21, 50), (51, None)]
BIN_LABELS = ["1 to 5", "6 to 20", "21 to 50", "more than 50"]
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
# the name ends in a digit, so it has to be quoted or browsers ignore the whole setting
SANS = '"Source Serif 4", Georgia, "Times New Roman", serif'
FONT = dict(family=SANS, size=12, color=INK)

TOTAL = len(incidents)


def filter_sector(df, sector):
    if sector == "All sectors":
        return df
    return df[df["sectors"].str.contains(sector, regex=False)]


def filter_years(df, years):
    return df[(df["year"] >= years[0]) & (df["year"] <= years[1])]


def tidy(fig, height=None, top=8, left=4, right=4, bottom=4):
    """Shared styling. Height is left to the panel, so each chart fills the space it is given."""
    fig.update_layout(
        autosize=True, margin=dict(l=left, r=right, t=top, b=bottom, autoexpand=False), font=FONT,
        plot_bgcolor="white", paper_bgcolor="white", showlegend=False,
        hoverlabel=dict(bgcolor="white", bordercolor=RULE, font=dict(family=SANS, color=INK)),
    )
    return fig


# --- timeline ----------------------------------------------------------------------------

def timeline_figure(sector, years, selection=None):
    df = filter_sector(incidents, sector)
    all_years = list(range(FIRST_YEAR, LAST_YEAR + 1))
    fig = go.Figure()

    line, sign, name = None, 1, ""
    if selection and not (selection["attacker"] == "Unattributed" and selection.get("scope") == "attacker"):
        chosen = chosen_rows(filter_sector(pairs, sector), selection).drop_duplicates("incident_id")
        line = chosen.groupby("year").size().reindex(all_years, fill_value=0)
        if line.max() == 0:
            line = None
        else:
            sign = -1 if selection["attacker"] == "Unattributed" else 1
            name = profile_name(selection)
    fade = 0.45 if line is not None else 1

    known = df[df["attributed"]]
    for actor in ACTOR_ORDER:
        counts = known[known["actor_type"] == actor].groupby("year").size().reindex(all_years, fill_value=0)
        fig.add_bar(x=all_years, y=counts.values, name=ACTOR_NAMES[actor], marker_color=ACTOR_COLOURS[actor],
                    marker_line_width=0, opacity=fade,
                    hovertemplate=f"%{{x}}: %{{y}} by {ACTOR_NAMES[actor].lower()}<extra></extra>")

    hidden = df[~df["attributed"]].groupby("year").size().reindex(all_years, fill_value=0)
    fig.add_bar(x=all_years, y=-hidden.values, name="Nobody identified", customdata=hidden.values,
                showlegend=False, opacity=fade,
                marker=dict(color="#eceef0", line=dict(color=UNKNOWN, width=0.6),
                            pattern=dict(shape="/", fgcolor=UNKNOWN, size=5, solidity=0.35)),
                hovertemplate="%{x}: %{customdata} with nobody identified<extra></extra>")

    up = int(known.groupby("year").size().max()) if len(known) else 1
    down = max(int(hidden.max()), 1)


    step = 200 if max(up, down) > 400 else 100 if max(up, down) > 150 else 25
    top, bottom = (up // step + 1) * step, (down // step + 1) * step
    ticks = list(range(-bottom, top + 1, step))

    # the selection is far smaller than the yearly totals, so it gets its own scale on the right,
    # with its zero lined up with the main zero line and drawn on the side its incidents belong to
    if line is not None:
        peak_count = int(line.max())
        reach = peak_count * 1.15
        span = [-bottom / top * reach, reach] if sign > 0 else [-reach, top / bottom * reach]
        fig.add_scatter(x=all_years, y=sign * line.values, customdata=line.values, mode="lines+markers",
                        name=name, line=dict(color=ACCENT, width=2.5), marker=dict(size=6, color=ACCENT),
                        yaxis="y2", showlegend=False,
                        hovertemplate=f"%{{x}}: %{{customdata}} for {name}<extra></extra>")

    fig.add_vrect(x0=CRITERIA_CHANGE - 0.5, x1=LAST_YEAR + 0.5, fillcolor="#f1f2f4", line_width=0,
                  layer="below")
    fig.add_annotation(x=LAST_YEAR + 0.5, y=top, xanchor="right", yanchor="top", showarrow=False,
                       text="Rules widened", align="right", font=dict(size=10, color=INK_SOFT))
    if tuple(years) != (FIRST_YEAR, LAST_YEAR):
        fig.add_vrect(x0=years[0] - 0.5, x1=years[1] + 0.5, fillcolor="rgba(194,24,91,0.06)",
                      line=dict(color=ACCENT, width=1.5))

    fig.add_hline(y=0, line_color=INK, line_width=1)
    if line is not None:
        peak = int(line.idxmax())
        fig.add_annotation(x=peak, y=sign * peak_count, yref="y2", text=name, showarrow=False,
                           xanchor="right" if peak >= 2016 else "left", xshift=-8 if peak >= 2016 else 8,
                           yanchor="middle", font=dict(size=11, color=ACCENT), bgcolor="rgba(255,255,255,0.85)")
    fig.add_annotation(x=FIRST_YEAR - 0.2, y=top * 0.75, xanchor="left", showarrow=False,
                       text="↑ attacker named", font=dict(size=11, color=INK_SOFT))
    fig.add_annotation(x=FIRST_YEAR - 0.2, y=-bottom * 0.75, xanchor="left", showarrow=False,
                       text="↓ nobody identified", font=dict(size=11, color=INK_SOFT))

    fig.update_layout(barmode="relative", bargap=0.12, dragmode="select", selectdirection="h",
                      legend=dict(orientation="h", x=0.12, xanchor="left", y=1.0, yanchor="bottom",
                                  font=dict(size=11),
                                  itemclick=False, itemdoubleclick=False))
    # the colour key sits in the panel heading, so the chart keeps all its height for the bars
    fig.update_xaxes(range=[FIRST_YEAR - 0.6, LAST_YEAR + 0.6], dtick=2, showgrid=False,
                     tickfont=dict(size=11), fixedrange=True)
    fig.update_yaxes(tickvals=ticks, ticktext=[str(abs(t)) for t in ticks], range=[-bottom, top],
                     gridcolor="#eef0f2", zeroline=False, tickfont=dict(size=10), fixedrange=True)
    if line is not None:
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=span, tickvals=[0, sign * peak_count],
                                      ticktext=["0", str(peak_count)], tickfont=dict(size=10, color=ACCENT),
                                      showgrid=False, zeroline=False, fixedrange=True))
    return tidy(fig, top=6, left=40, right=34, bottom=24)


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

    fig.add_trace(cells(table.iloc[:1], 0, GREYS, "Unidentified attackers: "), 1, 1)
    if len(table) > 1:
        fig.add_trace(cells(table.iloc[1:], 1, BLUES, ""), 1, 1)

    colours = ["#cfd2d6"] + ["#8aa5c4"] * (len(rows) - 1)
    if selection.get("attacker") in rows and selection.get("scope") == "attacker":
        colours[rows.index(selection["attacker"])] = ACCENT
    fig.add_bar(y=list(range(len(rows))), x=totals.values, orientation="h", marker_color=colours,
                marker_line_width=0, customdata=rows,
                hovertemplate="%{customdata}: %{x} in this row (an attack on several countries is counted "
                              "once for each). Click to look at all of them<extra></extra>",
                row=1, col=2)
    # totals printed beside the bars as their own layer (labels on the bars stop clicks reaching them);
    # the numbers can be clicked too, which gives short bars a bigger target
    fig.add_scatter(x=totals.values, y=list(range(len(rows))), mode="text",
                    text=["\u00a0" + str(t) for t in totals.values], textposition="middle right",
                    textfont=dict(size=11, color=INK_SOFT), cliponaxis=False, customdata=rows,
                    hovertemplate="%{customdata}: %{x} in this row (an attack on several countries is counted "
                                  "once for each). Click to look at all of them<extra></extra>",
                    showlegend=False, row=1, col=2)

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

    fig.update_yaxes(tickvals=list(range(len(rows))), ticktext=["Nobody identified"] + rows[1:],
                     autorange="reversed", ticks="", showgrid=False, zeroline=False,
                     tickfont=dict(size=12), fixedrange=True, row=1, col=1)
    fig.update_xaxes(tickvals=list(range(len(cols))),
                     ticktext=["Unspecified" if c == "Unspecified victim" else c for c in cols],
                     side="top", tickangle=-30,
                     ticks="", showgrid=False, zeroline=False, tickfont=dict(size=12),
                     fixedrange=True, row=1, col=1)
    fig.update_xaxes(visible=False, range=[0, max(totals.max(), 1) * 1.5], fixedrange=True, row=1, col=2)
    fig.add_annotation(text="Total", x=0.02, y=1.0, xref="x2 domain", yref="y2 domain", xanchor="left",
                       yanchor="bottom", showarrow=False, font=dict(size=11, color=INK_SOFT))
    return tidy(fig, top=60, left=128)


# --- profile -----------------------------------------------------------------------------

def chosen_rows(df, selection):
    rows = df[df["attacker"] == selection["attacker"]]
    if selection.get("scope") != "pair":
        return rows
    if selection.get("victim") == "Other":
        return rows[~rows["victim"].isin(selection.get("shown_victims", []))]
    return rows[rows["victim"] == selection.get("victim")]


def profile_name(selection):
    who = "Unidentified attackers" if selection["attacker"] == "Unattributed" else selection["attacker"]
    if selection.get("scope") == "pair" and selection.get("victim"):
        target = "other countries" if selection["victim"] == "Other" else \
            "unnamed targets" if selection["victim"] == "Unspecified victim" else selection["victim"]
        return f"{who} → {target}"
    return f"{who} → every country"


NAMED_ORDER = ["the attackers themselves", "security researchers", "the target", "the media", "a third party"]


def blame_sentence(chosen):
    if len(chosen) == 0:
        return ""
    if chosen["attacker"].iloc[0] == "Unattributed":
        return "Nobody has been publicly named for these incidents."
    rows = incidents[incidents["incident_id"].isin(chosen["incident_id"])]
    known = rows[rows["named_by"] != ""]
    if len(known) == 0:
        return "Who named the attacker is not recorded here."
    counts = [known["named_by"].str.split("|").map(lambda names: label in names).sum() for label in NAMED_ORDER]
    best = max(range(len(NAMED_ORDER)), key=lambda i: counts[i])
    text = f"Most often named by {NAMED_ORDER[best]} ({counts[best] / len(known) * 100:.0f}%)"
    days = rows["days_to_name"].dropna()
    if len(days) == 0:
        return text + "."
    middle = days.median()
    if middle >= 60:
        wait = f"about {middle / 30.44:.0f} months"
    else:
        wait = f"{middle:.0f} day" + ("" if f"{middle:.0f}" == "1" else "s")
    return text + f"; half were named within {wait} of the attack starting."


def profile_summary(chosen, everyone):
    n = len(chosen)
    if n == 0:
        return "Nothing recorded here. Try a cell that shows a number."
    count = f"{n:,} incident{'s' if n != 1 else ''}"
    diff = chosen["intensity"].mean() - everyone["intensity"].mean()
    severity = ("more severe than the average attack" if diff > 0.2 else
                "less severe than the average attack" if diff < -0.2 else "about as severe as the average attack")
    if chosen["attacker"].iloc[0] == "Unattributed":
        return f"{count}, {severity}."
    state = chosen["actor_type"].isin(["State", "State affiliated"]).mean() * 100
    return f"{count}, {state:.0f}% of them by a state or a group it backs, {severity}."


def dumbbell(labels, all_share, sel_share, show_selection, height, legend, left=4, bottom=4):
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
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=labels, tickfont=dict(size=12),
                     fixedrange=True)
    tidy(fig, top=26 if legend else 4, left=left, bottom=bottom)
    if legend:
        fig.update_layout(showlegend=True, legend=dict(orientation="h", x=0, y=1.2, font=dict(size=11)))
    return fig


def types_figure(chosen, everyone):
    labels = [ATTACK_LABELS[t] for t in ATTACK_TYPES]
    all_share = [everyone[t].mean() * 100 if len(everyone) else 0 for t in ATTACK_TYPES]
    sel_share = [chosen[t].mean() * 100 if len(chosen) else 0 for t in ATTACK_TYPES]
    return dumbbell(labels, all_share, sel_share, len(chosen) > 0, 180, legend=False, left=190, bottom=22)


def sectors_figure(chosen, everyone):
    def share(rows, sector):
        return rows["sectors"].str.contains(sector, regex=False).mean() * 100 if len(rows) else 0
    all_share = [share(everyone, s) for s in SECTORS]
    sel_share = [share(chosen, s) for s in SECTORS]
    fig = dumbbell(SECTORS, all_share, sel_share, len(chosen) > 0, 92, legend=False, left=190)
    fig.update_xaxes(showticklabels=False)
    return fig


def severity_figure(chosen, everyone):
    mean_all = everyone["intensity"].mean() if len(everyone) else 0
    mean_sel = chosen["intensity"].mean() if len(chosen) else 0
    fig = go.Figure()
    fig.add_bar(y=["This selection", "All incidents"], x=[mean_sel, mean_all], orientation="h",
                marker_color=[ACCENT, "#d5dae0"], marker_line_width=0, width=0.55,
                text=[f"{mean_sel:.1f}", f"{mean_all:.1f}"], textposition="outside",
                textfont=dict(size=12), cliponaxis=False,
                hovertemplate="%{y}: %{x:.1f} on average<extra></extra>")
    fig.update_xaxes(range=[0, 6.5], visible=False, fixedrange=True)
    fig.update_layout(uniformtext=dict(minsize=12, mode="show"))
    fig.update_yaxes(tickfont=dict(size=12), fixedrange=True, autorange="reversed")
    return tidy(fig, top=2, left=110)


# --- page --------------------------------------------------------------------------------

app = Dash(__name__, title="Cyber conflict between countries, 2000 to 2024", external_stylesheets=[
    "https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap"])
server = app.server

DEFAULT = {"years": [FIRST_YEAR, LAST_YEAR], "attacker": "Unattributed", "victim": None,
           "scope": "attacker", "shown_victims": []}
PRESETS = ["Russia and Ukraine", "Untraced attacks, 2023 to 2024", "China"]
GRAPH = {"displayModeBar": False, "responsive": True}
FILL = {"height": "100%", "width": "100%"}

app.layout = html.Div(className="page", children=[
    html.Header(className="masthead", children=[
        html.Div([
            html.H1("Cyber conflict between countries, 2000 to 2024", className="headline"),
            html.P(f"Which countries attack which online, and how often can anyone be blamed? Based on {TOTAL:,} "
                   "politically motivated incidents recorded by the European Repository of Cyber Incidents.",
                   className="subline"),
            html.Div(className="presets", children=[html.Span("Start with", className="presets-label")] + [
                html.Button(name, id=f"preset-{i}", className="preset") for i, name in enumerate(PRESETS)] + [
                html.Button("Start again", id="reset", className="reset")]),
        ]),
    ]),

    html.Section(className="panel timeline-panel", children=[
        html.Div(className="section-head", children=[
            html.H2("How many attacks could be traced each year?"),
            html.Div(className="head-right", children=[
                html.Div(className="legend", children=[
                    html.Span([html.I(className="swatch", style={"background": ACTOR_COLOURS[a]}), ACTOR_NAMES[a]])
                    for a in ACTOR_ORDER]),
                html.Span(id="years-chip", className="chip", children=[
                    html.Span(id="years-text"), html.Button("✕", id="clear-years", title="Show all years")]),
            ]),
        ]),
        html.P("Bars above the line are attacks with a named attacker, coloured by who they were. Hatched bars "
               "below are attacks nobody has been linked to. Drag across some years to look at that period.",
               className="encoding"),
        html.Div(dcc.Graph(id="timeline", config=GRAPH, style=FILL), className="chart-box"),
    ]),

    html.Div(className="main-grid", children=[
        html.Section(className="panel", children=[
            html.Div(className="section-head", children=[html.H2("Who attacks whom?")]),
            html.P("Read along a row to see where one country's attacks landed. The grey row holds attacks with "
                   "no named attacker. Click any number to look closer.", className="encoding"),
            html.Div(dcc.Graph(id="matrix", config=GRAPH, style=FILL), className="chart-box"),
            html.Div(className="bin-key", children=[html.Span("Attacks in a cell", className="key-label")] + [
                html.Span([html.I(style={"background": colour}), label])
                for colour, label in zip(BLUES[1:], BIN_LABELS)]),
        ]),
        html.Aside(className="panel profile", children=[
            html.Div(className="profile-head", children=[
                html.Div(id="profile-title", className="profile-title"),
                html.Button("✕", id="clear-pair", className="clear", title="Clear your selection"),
            ]),
            html.P(id="profile-summary", className="profile-summary"),
            html.P(id="profile-blame", className="profile-blame"),
            html.P(id="profile-scope", className="profile-scope"),
            html.Div(className="sub sub-types", children=[
                html.Div(className="sub-head", children=[
                    html.H3("What kind of attack", className="minor"),
                    html.Div(className="marker-key", children=[
                        html.Span([html.I(className="mk ring"), "All incidents"]),
                        html.Span([html.I(className="mk dot"), "Your selection"]),
                        html.Span([html.I(className="mk line"), "Difference"]),
                    ]),
                ]),
                html.Div(dcc.Graph(id="types", config=GRAPH, style=FILL), className="chart-box")]),
            html.Div(className="sub sub-sectors", children=[
                html.H3("What was targeted", className="minor"),
                html.Div(dcc.Graph(id="sectors", config=GRAPH, style=FILL), className="chart-box")]),
            html.Div(className="sub sub-severity", children=[
                html.H3("How severe, on average (EuRepoC's 0 to 11 scale)", className="minor"),
                html.Div(dcc.Graph(id="severity", config=GRAPH, style=FILL), className="chart-box")]),
        ]),
    ]),

    html.Div(className="key-strip", children=[
        html.Span([html.I(className="swatch hatch"), "Nobody identified"]),
        html.Span([html.I(className="swatch", style={"background": BLUES[4]}), "Darker means more attacks"]),
        html.Span([html.I(className="swatch", style={"background": ACCENT}), "Your selection"]),
        html.Span([html.I(className="swatch", style={"background": "#f1f2f4"}),
                   "Shaded years: EuRepoC started recording more kinds of incident in 2023"]),
    ]),
    html.Details(className="about", children=[
        html.Summary("About this data"),
        html.Div(className="about-body", children=[
            html.P("The data comes from the European Repository of Cyber Incidents (EuRepoC), Global Dataset "
                   "v1.3, shared under CC BY-NC 4.0. It only covers incidents with a political side to them."),
            html.P("In 2023 EuRepoC began recording a wider range of incidents, so some of the jump in the "
                   "shaded years comes from that change and not only from more attacks."),
            html.P("Cells are shaded in four steps (1 to 5, 6 to 20, 21 to 50, more than 50) and show the exact "
                   "number. An attack on several countries appears once for each country in the grid, but only "
                   "once in the timeline and on the right."),
            html.P("92 incidents had no start date. Each one is placed in the year of the next date EuRepoC "
                   "noted for it, such as when it was first blamed on someone."),
        ]),
    ]),
    dcc.Store(id="selection", data=DEFAULT),
])


def preset_selection(i):
    sel = dict(DEFAULT)
    if i == 0:
        _, _, _, victims = matrix_axes(ALL, sel["years"])
        sel.update(attacker="Russia", victim="Ukraine", scope="pair", shown_victims=victims)
    elif i == 1:
        sel["years"] = [CRITERIA_CHANGE, LAST_YEAR]
    else:
        sel.update(attacker="China", scope="attacker")
    return sel


def preset_caption(i):
    if i == 0:
        rows = pairs[(pairs["attacker"] == "Russia") & (pairs["victim"] == "Ukraine")].drop_duplicates("incident_id")
        late = int((rows["year"] >= 2022).sum())
        return (f"{late} of the {len(rows)} recorded Russian attacks on Ukraine began in 2022 or later, "
                "the year of the full scale invasion.")
    if i == 1:
        recent = incidents[incidents["year"] >= CRITERIA_CHANGE]
        before = incidents[incidents["year"] < CRITERIA_CHANGE]
        return (f"{(~recent['attributed']).mean() * 100:.0f}% of incidents in 2023 and 2024 have no named attacker, "
                f"against {(~before['attributed']).mean() * 100:.0f}% before. Part of the jump comes from "
                "EuRepoC recording more kinds of incident from 2023.")
    targets = pairs[(pairs["attacker"] == "China") & ~pairs["victim"].isin(["China", "Unspecified victim"])]
    top = targets.drop_duplicates(["incident_id", "victim"])["victim"].value_counts().head(3).index.tolist()
    named = [f"the {c}" if c in ("USA", "UK") else c for c in top]
    return f"China's most common target is {named[0]}, followed by {named[1]} and {named[2]}."


def matching_preset(sel):
    for i in range(len(PRESETS)):
        want = preset_selection(i)
        if all(want[k] == sel.get(k) for k in ("years", "attacker", "victim", "scope")):
            return i
    return None


def showing_sentence(years):
    if tuple(years) == (FIRST_YEAR, LAST_YEAR):
        return "Covering every year from 2000 to 2024."
    return f"Covering {years[0]} to {years[1]} only."


@app.callback(
    Output("selection", "data"),
    Input("timeline", "selectedData"),
    Input("matrix", "clickData"),
    Input("clear-years", "n_clicks"),
    Input("clear-pair", "n_clicks"),
    Input("reset", "n_clicks"),
    Input("preset-0", "n_clicks"),
    Input("preset-1", "n_clicks"),
    Input("preset-2", "n_clicks"),
    State("selection", "data"),
    prevent_initial_call=True,
)
def update_selection(selected, clicked, _cy, _cp, _reset, _p0, _p1, _p2, current):
    sector = ALL
    sel = dict(current)
    trigger = ctx.triggered_id
    if trigger == "reset":
        return dict(DEFAULT)
    if isinstance(trigger, str) and trigger.startswith("preset-"):
        return preset_selection(int(trigger.split("-")[1]))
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
    Output("profile-blame", "children"),
    Output("profile-scope", "children"),
    Output("years-text", "children"),
    Output("years-chip", "style"),
    Output("clear-pair", "style"),
    Output("preset-0", "className"),
    Output("preset-1", "className"),
    Output("preset-2", "className"),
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
    active = matching_preset(sel)
    return (
        timeline_figure(sector, years, sel),
        matrix_figure(sector, years, sel),
        types_figure(chosen, everyone),
        sectors_figure(chosen, everyone),
        severity_figure(chosen, everyone),
        profile_name(sel),
        profile_summary(chosen, everyone),
        blame_sentence(chosen),
        preset_caption(active) if active is not None else showing_sentence(years),
        f"{years[0]} to {years[1]}", {} if years_on else hide,
        {} if pair_on else hide,
        *["preset active" if i == active else "preset" for i in range(len(PRESETS))],
    )


if __name__ == "__main__":
    app.run(debug=False)