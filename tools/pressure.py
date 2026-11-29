import json
import os
import sys
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
from scipy.spatial import cKDTree
from scipy.stats import rankdata

API = os.environ.get("REEF_API", "https://hridayahoney--reef-response-api-web.us-east.modal.run")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "pressures"
OUT = ROOT / "web" / "public" / "data" / "pressure.json"
FIELDS = {"fishing": "grav_NC", "coastal": "pop_count", "industry": "num_ports", "tourism": "reef_value", "sediment": "sediment", "nitrogen": "nutrient", "pressure": "cumul_score"}


def percentile(v, ok):
    out = np.full(len(v), -1)
    out[ok] = np.round(100 * (rankdata(v[ok]) - 1) / (ok.sum() - 1))
    return out.tolist()


def main():
    if len(sys.argv) > 1:
        reefs = json.loads(Path(sys.argv[1]).read_text())["reefs"]
    else:
        with urllib.request.urlopen(API + "/layer", timeout=120) as r:
            reefs = json.load(r)["reefs"]
    g = gpd.read_file(DATA / "allreefs_WGS84.gpkg")
    c = g.geometry.centroid
    dist, ix = cKDTree(np.c_[c.y.values, c.x.values]).query([[r["lat"], r["lon"]] for r in reefs])
    ok = dist < 0.06
    out = {}
    for name, col in FIELDS.items():
        v = g[col].values[ix]
        out[name] = np.where(ok & ~np.isnan(v), np.round(v * 100), -1).astype(int).tolist()
    p = np.array(out["pressure"])
    out["pressure"] = percentile(p, p >= 0)
    cn = g["scorecn"].values[ix]
    out["connect"] = percentile(cn, ok & ~np.isnan(cn))
    out["refuge"] = [int(ok[i] and g["is.bcu"].values[ix[i]] == "refugia") for i in range(len(reefs))]
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print("matched", round(float(ok.mean()), 3), "->", OUT)


if __name__ == "__main__":
    main()
