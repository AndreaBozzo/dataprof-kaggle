"""Find candidate datasets: search Kaggle, keep those with several versions.

Prints one JSON line per candidate (ref, licence, version count, size, last
update). Selection from this list is by hand; see datasets.json.
Usage: uv run python src/discover.py "query one" "query two" ...
"""

from __future__ import annotations

import json
import sys

from kagglehub.clients import build_kaggle_client
from kagglesdk.datasets.types.dataset_api_service import ApiListDatasetsRequest
from kagglesdk.datasets.types.dataset_enums import DatasetSortBy


def search(query: str, pages: int = 2, sort=DatasetSortBy.DATASET_SORT_BY_UPDATED, file_type=None):
    seen = []
    with build_kaggle_client() as kaggle:
        for page in range(1, pages + 1):
            req = ApiListDatasetsRequest()
            req.search = query
            req.sort_by = sort
            req.page = page
            req.max_size = 500 * 1024 * 1024
            if file_type is not None:
                req.file_type = file_type
            resp = kaggle.datasets.dataset_api_client.list_datasets(req)
            seen += list(resp.datasets)
    return seen


if __name__ == "__main__":
    done = set()
    for q in sys.argv[1:]:
        for d in search(q):
            if d.ref in done:
                continue
            done.add(d.ref)
            if (d.current_version_number or 0) < 3:
                continue
            print(
                json.dumps(
                    {
                        "ref": d.ref,
                        "title": d.title,
                        "licence": d.license_name,
                        "versions": d.current_version_number,
                        "bytes": d.total_bytes,
                        "updated": str(d.last_updated),
                        "query": q,
                    }
                ),
                flush=True,
            )
