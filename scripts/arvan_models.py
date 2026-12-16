"""Read model IDs exposed by configured Arvan API routes. No inference calls."""
import argparse
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values

ENDPOINTS = ("ARVAN_LLM_BASE_URL", "ARVAN_GEMMA_BASE_URL", "ARVAN_EMBEDDING_BASE_URL")
METADATA = {"pricing", "input_price", "output_price", "context_length", "capabilities"}


def list_models(client, base, secret):
    try:
        url = urlsplit(base)
        if (url.scheme != "https" or url.hostname != "arvancloudai.ir" or url.username
                or url.password or url.port not in (None, 443) or url.query or url.fragment):
            return {"error": "invalid_arvan_endpoint"}
        response = client.get(base.rstrip("/") + "/models",
                              headers={"Authorization": "Bearer " + secret},
                              follow_redirects=False)
        if response.status_code != 200:
            return {"status": response.status_code}
        rows = response.json().get("data", [])
        ids = sorted({row["id"] for row in rows if isinstance(row, dict)
                      and isinstance(row.get("id"), str) and secret not in row["id"]
                      and re.fullmatch(r"[A-Za-z0-9_. /:+-]{1,90}", row["id"])})
        return {"status": 200, "models": ids, "metadata_keys": sorted(
            {field for row in rows if isinstance(row, dict) for field in row} & METADATA)}
    except (httpx.HTTPError, ValueError, AttributeError, TypeError) as error:
        return {"error": type(error).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, default=Path(".env"))
    args = parser.parse_args()
    settings = {**dotenv_values(args.env, interpolate=False), **os.environ}
    key = settings.get("ARVAN_API_KEY")
    if not key:
        parser.error("ARVAN_API_KEY is missing")
    with httpx.Client(timeout=20) as client:
        results = {name: list_models(client, settings[name], key)
                   for name in ENDPOINTS if settings.get(name)}
    if not results:
        parser.error("No Arvan API endpoint configured")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
