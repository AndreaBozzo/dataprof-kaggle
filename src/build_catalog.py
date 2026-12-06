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
        "ref": "dsfoxx/humans-top",
        "files": ["humans-rank-history.jsonl"],
        "date_column": "date",
        "max_date_age_days": 3,
        "why": "Daily rank history of a public ranking of notable people, published as JSON Lines (the only JSONL file of the set); a refreshed ranking that is rewritten each day.",
    },
    {
        "ref": "robikscube/zillow-home-value-index",
        "files": ["ZHVI.csv", "ZHVI.parquet"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Monthly home value index by state, published as CSV and Parquet in every version; the same data in two formats.",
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
        "ref": "jeffreytucker701/global-earthquakes-m4-5-1990-present",
        "files": ["earthquakes_m45_1990_present.csv"],
        "date_column": "time",
        "max_date_age_days": 14,
        "why": "USGS earthquake catalogue, magnitude 4.5 and above, refreshed weekly; older events can be revised, so rows change as well as append.",
    },
    {
        "ref": "g0dbeast/daily-grid-demand-of-india",
        "files": ["demand_hourly.csv"],
        "date_column": "timestamp",
        "max_date_age_days": 3,
        "why": "Hourly electricity demand of India's national grid, appended by an automated job several times a day.",
    },
    {
        "ref": "nationaldigitalau/act-air-quality",
        "files": ["data.parquet"],
        "date_column": "datetime",
        "max_date_age_days": 21,
        "why": "Air-quality readings from monitoring stations of the Australian Capital Territory government, republished weekly; the file grows by appended readings.",
    },
    {
        "ref": "belbino/global-financial-markets-dataset-2010-present",
        "files": ["global_financial_markets_2000_Now.csv"],
        "date_column": "date",
        "max_date_age_days": 3,
        "why": "Daily open, high, low, close and volume for 34 indices, cryptocurrencies, commodities and currency pairs, rebuilt daily.",
    },
    {
        "ref": "canerkonuk/steam-current-player-counts",
        "files": ["steam_current_player_counts.parquet"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Snapshots of current player counts for the most played Steam games, one added per version; every column is stored as text.",
    },
    {
        "ref": "sumitrodatta/nba-aba-baa-stats",
        "files": ["Advanced.csv"],
        "date_column": None,
        "max_date_age_days": None,
        "why": "Advanced player statistics per season for the NBA and its predecessors, updated monthly during a season; a sports table whose current-season rows are revised in place.",
    },
]


def main() -> None:
    target = Path(__file__).resolve().parent.parent / "datasets.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else []
    kept = {(d["ref"], v["version"]): v["sha256"] for d in previous for v in d["versions"] if "sha256" in v}
    earlier = {d["ref"]: d["versions"] for d in previous}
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
            sha = kept.get((sel["ref"], v["version"]))
            if sha and set(sha) == set(sel["files"]):
                versions[-1]["sha256"] = sha
        # The API lists the 10 newest versions only. A version listed by an
        # earlier run and now older than that window stays in the catalog, so
        # a pair already profiled can be rerun on another dataprof release.
        listed_now = {v["version"] for v in versions}
        versions += [v for v in earlier.get(sel["ref"], []) if v["version"] not in listed_now]
        versions.sort(key=lambda v: v["version"])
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
