"""Build datasets.json from the selection below and the Kaggle API.

The selection (reference, files compared, date column, why) is a manual
decision and lives here. Everything else (title, licence, versions, dates,
notes, per-version file sizes) is read from Kaggle, and a file missing from a
listed version stops the run.

Usage: uv run python src/build_catalog.py
"""

from __future__ import annotations

import json
from pathlib import Path

from kaggle_meta import dataset_info, version_files

# date_column: the column dataprof's date age check is told to watch.
# max_date_age_days: how far behind the publication date its newest value may
# lie, set from the publishing cadence (see policies/README.md).
SELECTION = [
    {
        "ref": "sdelquin/pvpc-es",
        "files": ["pvpc.csv"],
        "date_column": "Timestamp",
        "max_date_age_days": 3,
        "why": "Hourly Spanish regulated electricity price, rebuilt daily; a price series with a fixed start whose end should advance each day.",
    },
    {
        "ref": "yash16jr/s-and-p500-daily-update-dataset",
        "files": ["SnP_daily_update.csv"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Daily prices for the S&P 500 constituents in one wide table (about 2,500 columns, header rows inside the data); the largest file of the set.",
    },
    {
        "ref": "pienik/unemployment-in-canada-by-province-1976-present",
        "files": ["Unemployment_Canada_1976_present.csv"],
        "date_column": "REF_DATE",
        "max_date_age_days": 75,
        "why": "Monthly labour-force statistics by province, sex and age group; a public-sector series with a year-month text date.",
    },
    {
        "ref": "robikscube/zillow-home-value-index",
        "files": ["ZHVI.csv", "ZHVI.parquet"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Monthly home value index by state, published as CSV and Parquet in every version; the same data in two formats.",
    },
    {
        "ref": "bumjunkoo/us-vaccination-progress",
        "files": ["us_state_vaccinations.csv"],
        "date_column": "date",
        "max_date_age_days": 14,
        "why": "State-level US vaccination counts, updated weekly; many numeric columns with gaps.",
    },
    {
        "ref": "davidmarkawad/boston-crime-incident-reports",
        "files": ["boston_crime_all.parquet"],
        "date_column": "OCCURRED_ON_DATE",
        "max_date_age_days": 7,
        "why": "City of Boston incident reports (Parquet, about one million rows), fully refreshed daily; the version note states the row count.",
    },
    {
        "ref": "adamtbradley/massachusetts-unemployment-claims-data",
        "files": ["initial_claims_by_city_or_town.csv"],
        "date_column": "Week-Ending Date",
        "max_date_age_days": 14,
        "why": "Weekly unemployment claims by town in Massachusetts, 66 columns; a public-sector feed that appends each week.",
    },
    {
        "ref": "anthonyylee/seattle-combined-tree-point",
        "files": ["Seattle_Combined_Tree_Point.json"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "City of Seattle tree inventory as a GeoJSON FeatureCollection updated weekly; a JSON input that is not a flat list of records.",
    },
    {
        "ref": "nationaldigitalau/qld-bushfire-incidents-current",
        "files": ["data.csv", "data.json", "data.parquet"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Current Queensland bushfire incidents, a small government feed republished daily in CSV, JSON and Parquet; the row count follows the live incident list.",
    },
    {
        "ref": "compareinflation/inflation-and-cpi-108-countries-19142026",
        "files": ["consumer-price-index-108-countries.csv"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Monthly consumer price indices from national statistics offices; the version note states the row count, and some periods are quarterly text.",
    },
    {
        "ref": "fuelpriceseu/european-fuel-prices",
        "files": ["fp-d1-eu-weekly-panel.parquet"],
        "date_column": "week",
        "max_date_age_days": 21,
        "why": "Weekly EU fuel prices from the European Commission oil bulletin (set D1 only; other sets carry a source without an open licence), rebuilt about daily.",
    },
    {
        "ref": "jeffreytucker701/global-earthquakes-m4-5-1990-present",
        "files": ["earthquakes_m45_1990_present.csv"],
        "date_column": "time",
        "max_date_age_days": 14,
        "why": "USGS earthquake catalogue, magnitude 4.5 and above, refreshed weekly; older events can be revised, so rows change as well as append.",
    },
    {
        "ref": "ricardomattos05/jogos-do-campeonato-brasileiro",
        "files": ["Data/Brasileirao_Matches.csv"],
        "date_column": "datetime",
        "max_date_age_days": 21,
        "why": "Brazilian football league match results, updated by a scheduled job; a sports file with scores that fill in after the match.",
    },
    {
        "ref": "g0dbeast/daily-grid-demand-of-india",
        "files": ["demand_hourly.csv"],
        "date_column": "timestamp",
        "max_date_age_days": 3,
        "why": "Hourly electricity demand of India's national grid, appended by an automated job several times a day.",
    },
]


def main() -> None:
    out = []
    for sel in SELECTION:
        info = dataset_info(sel["ref"])
        versions = []
        for v in sorted(info["versions"], key=lambda v: v["version"]):
            listed = {f["name"]: f["bytes"] for f in version_files(sel["ref"], v["version"])}
            missing = [f for f in sel["files"] if f not in listed]
            if missing:
                raise SystemExit(f"{sel['ref']} v{v['version']}: missing {missing}")
            versions.append(
                {
                    "version": v["version"],
                    "created": v["created"],
                    "notes": v["notes"],
                    "bytes": {f: listed[f] for f in sel["files"]},
                }
            )
        total = max(sum(v["bytes"].values()) for v in versions)
        out.append(
            {
                "ref": sel["ref"],
                "url": f"https://www.kaggle.com/datasets/{sel['ref']}",
                "title": info["title"],
                "licence": info["licence"],
                "files": sel["files"],
                "date_column": sel["date_column"],
                "max_date_age_days": sel["max_date_age_days"],
                "current_version": info["current_version"],
                "versions_listed": len(versions),
                "largest_compared_bytes": total,
                "versions": versions,
                "why": sel["why"],
            }
        )
        print(sel["ref"], len(versions), "versions", total, "bytes", flush=True)
    path = Path(__file__).resolve().parent.parent / "datasets.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
