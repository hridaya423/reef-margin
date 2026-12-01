import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "web" / "public" / "data"


def main():
    src = Path(sys.argv[1])
    for f in ("layer.json", "years.json"):
        shutil.copyfile(src / f, OUT / f)
    cid_to_i = {int(c): k for k, c in enumerate(np.load(src / "serve.npz")["cids"])}
    sv = pd.read_parquet(src / "surveys.parquet")
    surveys = {cid_to_i[int(c)]: json.loads(s) for c, s in zip(sv.cell_id, sv.s) if int(c) in cid_to_i}
    (OUT / "surveys.json").write_text(json.dumps({str(i): surveys[i] for i in sorted(surveys)}, separators=(",", ":")))
    print(len(surveys), "reefs with surveys")


if __name__ == "__main__":
    main()
