"""Shared helpers: configuration, project paths, and resumable outputs."""
import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_config():
    with open(ROOT / "config" / "config.yaml") as f:
        cfg = yaml.safe_load(f)
    for key, rel in cfg["paths"].items():
        cfg["paths"][key] = (ROOT / rel).resolve()
    cb = cfg.get("cost_benefit", {})
    if "carbon_usd_per_tonne_2020_dollars" in cb:
        # EPA states the carbon value in 2020 dollars; time and driving are in 2024 dollars.
        # The GDP price index carries it to 2024 dollars, rounded to the dollar the article prints.
        idx = cb["gdp_price_index"]
        cb["carbon_usd_per_tonne"] = round(cb["carbon_usd_per_tonne_2020_dollars"] * idx[2024] / idx[2020])
    return cfg


def normalise_name(name):
    """Urban-area names as FHWA and the Census Bureau both write them, minus
    stray whitespace and footnote marks."""
    return " ".join(str(name).replace("*", "").split()).strip()


# ---------------------------------------------------------------------------
# Resumable outputs
#
# Long steps (connectivity.py, transit.py) append one row per unit of work as
# they go, so an interrupted run resumes where it stopped. Every row carries
# a fingerprint: a hash of the settings and method version that produced it.
# On resume, rows with another fingerprint (the method or config changed),
# duplicates and half-written last lines are dropped and recomputed, so a
# file never mixes two methods.
# ---------------------------------------------------------------------------
def fingerprint(cfg, sections, version, exclude=()):
    """Short hash of the config sections a step depends on (dotted paths such
    as "network" or "sample.seed") and the step's method version. `exclude`
    names settings that change how a step runs but not what it computes
    (worker counts), so changing them does not force a recompute."""
    def pick(path):
        node = cfg
        for k in path.split("."):
            node = node[k]
        if isinstance(node, dict):
            node = {k: v for k, v in node.items() if f"{path}.{k}" not in exclude}
        return node
    blob = json.dumps({"version": version, **{s: pick(s) for s in sections}},
                      sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:10]


def write_csv_atomic(df, path, **kw):
    """Write to a temporary file, then rename: a crash never leaves half a file."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    df.to_csv(tmp, index=False, **kw)
    os.replace(tmp, path)


def append_csv(df, path):
    """Append rows (with a header if the file is new or empty). Rows are put
    in the file's column order; a column the file does not have is an error,
    since it means the output changed without a new method version."""
    path = Path(path)
    if path.exists() and path.stat().st_size > 0:
        cols = list(pd.read_csv(path, nrows=0).columns)
        extra = [c for c in df.columns if c not in cols]
        if extra:
            raise ValueError(f"{path.name} has no column(s) {extra}: bump the step's METHOD "
                             f"so resume starts the file afresh")
        df.reindex(columns=cols).to_csv(path, mode="a", header=False, index=False)
    else:
        df.to_csv(path, mode="a", header=True, index=False)


def load_resumable(path, keys, fp, dtype=None, drop_errors=False, keep=None):
    """Rows already computed under fingerprint `fp`, one per key (the last
    written). The file is rewritten without stale, duplicate, failed (with
    drop_errors) or half-written rows, and without rows whose keys fail
    `keep` (a function of the frame returning a boolean mask), so appends
    continue from a clean state. The fingerprint is the last column, so a
    half-written line has none and is dropped."""
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    df = pd.read_csv(path, dtype={**(dtype or {}), "fingerprint": str}, low_memory=False)
    n0 = len(df)
    ok = (df["fingerprint"].astype(str) == fp) if "fingerprint" in df else pd.Series(False, index=df.index)
    if drop_errors and "error" in df:
        ok &= df["error"].fillna("").astype(str).eq("")
    if keep is not None and len(df):
        ok &= keep(df)
    df = df[ok].drop_duplicates(keys, keep="last")
    if len(df) != n0:
        if df.empty:
            path.unlink()           # start afresh, with the current method's columns
        else:
            write_csv_atomic(df, path)
        print(f"resume: {path.name}: kept {len(df)} rows, dropped {n0 - len(df)} "
              f"(stale method, duplicate, failed or half-written)", flush=True)
    return df
