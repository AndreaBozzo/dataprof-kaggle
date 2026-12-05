"""Dataset metadata from the Kaggle API: licence, files, versions and notes.

Uses the client that kagglehub builds, so it needs no dependency beyond
kagglehub and the same credentials. Run `uv run python src/kaggle_meta.py
owner/name` to print one dataset as JSON.
"""

from __future__ import annotations

import json
import sys

from kagglehub.clients import build_kaggle_client
from kagglesdk.datasets.types.dataset_api_service import (
    ApiGetDatasetRequest,
    ApiListDatasetFilesRequest,
)


def _split(ref: str) -> tuple[str, str]:
    owner, name = ref.split("/", 1)
    return owner, name


def dataset_info(ref: str) -> dict:
    """Licence, size and the versions the API lists (see README for the cap)."""
    owner, name = _split(ref)
    with build_kaggle_client() as kaggle:
        req = ApiGetDatasetRequest()
        req.owner_slug, req.dataset_slug = owner, name
        d = kaggle.datasets.dataset_api_client.get_dataset(req)
    return {
        "ref": ref,
        "title": d.title,
        "licence": d.license_name,
        "current_version": d.current_version_number,
        "total_bytes": d.total_bytes,
        "last_updated": str(d.last_updated),
        "versions": [
            {
                "version": v.version_number,
                "created": str(v.creation_date),
                "notes": v.version_notes or "",
            }
            for v in d.versions
        ],
    }


def version_files(ref: str, version: int) -> list[dict]:
    """File names and sizes of one version."""
    owner, name = _split(ref)
    out: list[dict] = []
    token = None
    with build_kaggle_client() as kaggle:
        while True:
            req = ApiListDatasetFilesRequest()
            req.owner_slug, req.dataset_slug = owner, name
            req.dataset_version_number = version
            req.page_size = 200
            if token:
                req.page_token = token
            resp = kaggle.datasets.dataset_api_client.list_dataset_files(req)
            out += [{"name": f.name, "bytes": f.total_bytes} for f in resp.dataset_files]
            token = resp.next_page_token
            if not token:
                return out


if __name__ == "__main__":
    info = dataset_info(sys.argv[1])
    cur = info["current_version"]
    info["files_current"] = version_files(sys.argv[1], cur)
    print(json.dumps(info, indent=2))
