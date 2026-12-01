import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import reef_app  # noqa: E402

OUT = ROOT / "web" / "public" / "data" / "depth.json"
KEEP = ("source", "res_m", "on_coral", "median", "p10", "p90")


def covered(lat, lon):
    if -29 <= lat <= -10 and 142 <= lon <= 156:
        return True
    q = {"geometry": json.dumps({"x": lon, "y": lat}), "geometryType": "esriGeometryPoint", "returnCatalogItems": "true", "returnGeometry": "false", "f": "json"}
    items = requests.get(f"{reef_app.NOAA_DEM}/identify", params=q, headers=reef_app.UA, timeout=60).json().get("catalogItems", {}).get("features", [])
    if any((f["attributes"].get("LowPS") or 1) < 0.0002 for f in items):
        return True
    body = {"collections": ["dep_s2_sdb"], "intersects": {"type": "Point", "coordinates": [lon, lat]}, "limit": 1}
    return bool(requests.post(reef_app.DEP_STAC, data=json.dumps(body), headers={**reef_app.UA, "Content-Type": "application/json"}, timeout=60).json().get("features"))


def init(gbr):
    os.environ.update(GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="2")
    reef_app.GBR_DIR = gbr
    reef_app.coral_points = lambda lat, lon: []


def one(r):
    try:
        if not covered(r["lat"], r["lon"]):
            return r["i"], {"source": None}
        d = reef_app.reef_depth(round(r["lat"], 3), round(r["lon"], 3))
    except Exception as e:
        print("failed", r["i"], repr(e)[:200], flush=True)
        return None
    return r["i"], d if d.get("source") else {"source": None, "covered": True}


def main():
    layer, gbr, cache = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    reefs = json.loads(layer.read_text())["reefs"]
    done = {}
    if cache.exists():
        for line in cache.read_text().splitlines():
            row = json.loads(line)
            done[row["i"]] = row["d"]
    todo = [r for r in reefs if r["i"] not in done or done[r["i"]].get("covered")]
    print(len(done), "cached,", len(todo), "to do", flush=True)

    with ProcessPoolExecutor(8, initializer=init, initargs=(gbr,)) as pool, cache.open("a") as fh:
        jobs = [pool.submit(one, r) for r in todo]
        for n, job in enumerate(as_completed(jobs), 1):
            res = job.result()
            if res:
                fh.write(json.dumps({"i": res[0], "d": res[1]}) + "\n")
                fh.flush()
                done[res[0]] = res[1]
            if n % 500 == 0:
                print(n, "of", len(todo), flush=True)

    out = {str(i): {k: d[k] for k in KEEP} for i, d in sorted(done.items()) if d.get("source")}
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(len(out), "reefs with depth of", len(reefs), flush=True)


if __name__ == "__main__":
    main()
