"""Clean the EuRepoC files into the tables used by the dashboard.

Inputs  (data/raw):  eurepoc_global_dataset_1_3.csv, eurepoc_dyadic_dataset_0_1.csv
Outputs (data/clean): incidents.csv  one row per incident, for the attribution timeline and who named the attacker
                      pairs.csv      one row per attacker country, victim country and incident,
                                     for the matrix and the attacker profile
"""

import ast
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"

LAST_YEAR = 2024

UNATTRIBUTED = {"Unknown", "Not attributed", "Not available", ""}

SHORT_NAMES = {
    "Korea, Democratic People's Republic of": "North Korea",
    "Korea, Republic of": "South Korea",
    "Iran, Islamic Republic of": "Iran",
    "Russian Federation": "Russia",
    "Viet Nam": "Vietnam",
    "Syrian Arab Republic": "Syria",
    "Taiwan, Province of China": "Taiwan",
    "United States": "USA",
    "United Kingdom": "UK",
}

ACTOR_TYPES = {
    "State": "State",
    "State affiliated actor": "State affiliated",
    "Non-state-group": "Non state group",
    "Individual hacker(s)": "Individual hacker",
}

ATTACK_TYPES = ["Data theft", "Data theft & Doxing", "Disruption",
                "Hijacking with Misuse", "Hijacking without Misuse", "Ransomware"]

# who publicly named the attacker, grouped into five plain labels
NAMED_BY = {
    "Attacker confirms": "the attackers themselves",
    "IT-security community attributes attacker": "security researchers",
    "Attribution by receiver government / state entity": "the target",
    "Receiver attributes attacker": "the target",
    "Media-based attribution": "the media",
    "Attribution by third-party": "a third party",
    "Attribution by EU institution/agency": "a third party",
    "Attribution by international organization": "a third party",
}

SECTORS = {
    "Critical infrastructure": "Critical infrastructure",
    "State institutions / political system": "State institutions",
    "Media": "Media",
    "Social groups": "Social groups",
    "Education": "Education",
    "Science": "Science",
    "End user(s) / specially protected groups": "End users",
    "International / supranational organization": "International organisations",
}


def split_codes(value):
    """EuRepoC stores several codes in one cell, either 'a;b' or "['a', 'b']"."""
    if pd.isna(value):
        return []
    text = str(value).strip()
    if text.startswith("["):
        try:
            items = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            items = [text.strip("[]")]
    else:
        items = text.split(";")
    return [str(i).strip() for i in items if str(i).strip()]


def short_country(name):
    name = name.strip()
    if name in UNATTRIBUTED:
        return "Unattributed"
    return SHORT_NAMES.get(name, name)


def sector_list(value):
    found = []
    for code in split_codes(value):
        label = "Corporate" if code.startswith("Corporate Targets") else SECTORS.get(code)
        if label and label not in found:
            found.append(label)
    return found or ["Other or unknown"]


def actor_type(value):
    for code in split_codes(value):
        if code in ACTOR_TYPES:
            return ACTOR_TYPES[code]
    return "Unknown type"


def first_date(series, fmt=None):
    """Take the first date in a cell that may hold several, separated by semicolons."""
    first = series.astype(str).str.split(";").str[0].str.strip()
    return pd.to_datetime(first, format=fmt, errors="coerce")


def estimate_dates(g):
    """Use the start date where it exists, otherwise the closest later date EuRepoC recorded.
    Every fallback is a date the attack must have started on or before."""
    candidates = [
        ("start date", first_date(g["start_date"], "%d.%m.%Y")),
        ("end date", first_date(g["end_date"], "%d.%m.%Y")),
        ("attribution date", first_date(g["attribution_date"], "%d.%m.%Y")),
        ("date added to database", first_date(g["added_to_db"])),
    ]
    date = pd.Series(pd.NaT, index=g.index)
    source = pd.Series("", index=g.index)
    for label, values in candidates:
        fill = date.isna() & values.notna()
        date[fill] = values[fill]
        source[fill] = label
    return date, source


def build_incidents():
    g = pd.read_csv(RAW / "eurepoc_global_dataset_1_3.csv", low_memory=False)
    g["start"], g["date_source"] = estimate_dates(g)

    countries = g["initiator_country"].map(split_codes)
    known = countries.map(lambda cs: [short_country(c) for c in cs if c not in UNATTRIBUTED])

    # days from the real start date to the first public attribution; left empty when either is missing
    days = (first_date(g["attribution_date"], "%d.%m.%Y") - first_date(g["start_date"], "%d.%m.%Y")).dt.days
    days = days.where(days >= 0)
    named_by = g["attribution_basis"].map(
        lambda v: "|".join(dict.fromkeys(NAMED_BY[c] for c in split_codes(v) if c in NAMED_BY)))

    out = pd.DataFrame({
        "incident_id": g["incident_id"],
        "year": g["start"].dt.year,
        "date_estimated": g["date_source"] != "start date",
        "date_source": g["date_source"],
        "attributed": known.map(bool),
        "attacker": known.map(lambda cs: cs[0] if cs else "Unattributed"),
        "actor_type": g["initiator_category"].map(actor_type),
        "intensity": pd.to_numeric(g["weighted_intensity"], errors="coerce"),
        "sectors": g["receiver_category"].map(lambda v: "|".join(sector_list(v))),
        "named_by": named_by,
        "days_to_name": days.astype("Int64"),
    })
    out.loc[~out["attributed"], "actor_type"] = "Unattributed"
    return out


def build_pairs(incidents):
    d = pd.read_csv(RAW / "eurepoc_dyadic_dataset_0_1.csv", low_memory=False)
    year = pd.to_datetime(d["start_date"], errors="coerce").dt.year.astype("Float64")
    estimated = year.isna()

    # undated pairs take the estimated year of the same incident
    lookup = incidents.set_index("incident_id")["year"]
    year.loc[estimated] = d.loc[estimated, "incident_id"].map(lookup).astype("Float64")
    added = pd.to_datetime(d["added_to_db"], errors="coerce").dt.year
    year = year.fillna(added)

    victim = d["receiver_country"].map(short_country).replace("Unattributed", "Unspecified victim")

    out = pd.DataFrame({
        "incident_id": d["incident_id"],
        "year": year.astype(int),
        "date_estimated": estimated,
        "attacker": d["initiator_country"].map(short_country),
        "victim": victim,
        "actor_type": d["initiator_category"].map(actor_type),
        "intensity": pd.to_numeric(d["weighted_intensity"], errors="coerce"),
        "sectors": d["receiver_category"].map(lambda v: "|".join(sector_list(v))),
    })
    for col in ATTACK_TYPES:
        out[col] = d[col].astype(int)

    # joint attributions such as "China, Russia" are kept as their own row label
    out.loc[out["attacker"] == "Unattributed", "actor_type"] = "Unattributed"
    # the dyadic file repeats a pair when one incident has several attributions
    out = out.drop_duplicates(subset=["incident_id", "attacker", "victim"])

    # the dyadic file was extracted later and already holds part of 2025;
    # keep the same 2000 to 2024 window as the main dataset so years compare fairly
    out = out[out["year"] <= LAST_YEAR]
    return out


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    incidents = build_incidents()
    pairs = build_pairs(incidents)
    incidents.to_csv(CLEAN / "incidents.csv", index=False)
    pairs.to_csv(CLEAN / "pairs.csv", index=False)

    print(f"incidents.csv: {len(incidents)} rows, "
          f"{incidents['date_estimated'].sum()} with an estimated year")
    print(incidents["date_source"].value_counts().to_string())
    print(f"pairs.csv:     {len(pairs)} rows, {pairs['date_estimated'].sum()} with an estimated year "
          f"(partial year 2025 left out)")
    print(f"unattributed share of incidents: {(~incidents['attributed']).mean():.0%}")


if __name__ == "__main__":
    main()