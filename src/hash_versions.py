"""Download each listed version's compared files and record their SHA-256 in
datasets.json (`versions[].sha256`), so static feeds can be told from live ones.
The files stay in data/ (git-ignored). Usage: uv run python src/hash_versions.py
"""

from __future__ import annotations

import json

from run import DATASETS, fetch, sha256


def main() -> None:
    datasets = json.loads(DATASETS.read_text(encoding="utf-8"))
    for ds in datasets:
        for v in ds["versions"]:
            if "sha256" in v and set(v["sha256"]) == set(ds["files"]):
                continue
            v["sha256"] = {f: sha256(fetch(ds["ref"], v["version"], f)) for f in ds["files"]}
        for f in ds["files"]:
            hashes = [v["sha256"][f] for v in ds["versions"]]
            changes = sum(a != b for a, b in zip(hashes, hashes[1:]))
            print(f"{ds['ref']} {f}: {changes} changed pairs of {len(hashes) - 1}", flush=True)
        DATASETS.write_text(
            json.dumps(datasets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )


if __name__ == "__main__":
    main()
