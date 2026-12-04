"""Download the public inputs into data/raw (skips files already there).

    python src/fetch_inputs.py
"""
import time

import requests

from common import load_config


RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}   # worth asking again


def download(url, dest, attempts=4):
    """Fetch url to dest unless it is already there. Retries with growing
    pauses on dropped connections, timeouts and temporary server errors
    (5xx, 429): large files over a slow link drop connections, and busy
    servers refuse for a while. Other HTTP errors (404, 403) fail at once."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"have      {dest.name}")
        return
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, attempts + 1):
        print(f"download  {url}" + (f" (attempt {attempt})" if attempt > 1 else ""))
        try:
            with requests.get(url, stream=True, timeout=(30, 300),
                              headers={"User-Agent": "city-connectivity-study"}) as r:
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            tmp.rename(dest)
            return
        except (requests.ConnectionError, requests.Timeout,
                requests.exceptions.ChunkedEncodingError, requests.HTTPError) as exc:
            tmp.unlink(missing_ok=True)
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if isinstance(exc, requests.HTTPError) and status not in RETRY_STATUS:
                raise
            if attempt == attempts:
                raise
            time.sleep(30 * attempt)


def main():
    cfg = load_config()
    raw = cfg["paths"]["raw"]
    raw.mkdir(parents=True, exist_ok=True)
    for key, src in cfg["sources"].items():
        url, name = ((src["url"], src["file"]) if isinstance(src, dict)
                     else (src, src.rsplit("/", 1)[-1]))
        download(url, raw / name)


if __name__ == "__main__":
    main()
