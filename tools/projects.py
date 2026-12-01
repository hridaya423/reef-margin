import json
from pathlib import Path

import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "data" / "restoration" / "raw" / "Database+-+BostromEinarsson+et+al+2019.xlsx"
OUT = ROOT / "web" / "public" / "data" / "projects.json"


def main():
    reefs = json.loads((ROOT / "web/public/data/layer.json").read_text())["reefs"]
    sheets = pd.read_excel(XLSX, sheet_name=None)
    d = pd.concat([sheets["Peer reviewed literature"], sheets["Grey literature"]], ignore_index=True).rename(columns=lambda c: c.strip())
    d["lat"] = pd.to_numeric(d.Latitude, errors="coerce")
    d["lon"] = pd.to_numeric(d.Longitude, errors="coerce")
    g = d[d.lat.notna() & d.lon.notna()].copy()
    dist, ix = cKDTree([[r["lat"], r["lon"]] for r in reefs]).query(g[["lat", "lon"]].values)
    g["cell"] = ix
    g = g[dist < 0.25]
    out = [[round(r.lat, 4), round(r.lon, 4), int(r.cell), str(r.Location)[:60]] for r in g.itertuples()]
    OUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print(len(out), "projects within 25 km ->", OUT)


if __name__ == "__main__":
    main()
