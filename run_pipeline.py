"""End-to-end pipeline: generate -> clean -> warehouse -> analyse -> visualise.

    python run_pipeline.py            # full run (about 1-2 minutes)
    python run_pipeline.py --skip-generate   # reuse the committed raw data
"""
import json
import sys
import time

sys.path.insert(0, "src")
from traffic_intel import analysis, clean_data, generate_data, load_warehouse, visualize  # noqa: E402

t0 = time.time()
if "--skip-generate" not in sys.argv:
    print("\n[1/5] generating synthetic raw data"); generate_data.main()
else:
    print("\n[1/5] generation skipped (using data/raw)")
print("\n[2/5] cleaning and feature engineering"); clean_data.main()
print("\n[3/5] loading the traffic_dw star schema (SQLite)"); load_warehouse.build()
print("\n[4/5] running analytical modules M1-M5, M7"); res = analysis.run_all()
print(json.dumps(res["stats"], indent=2))
print("\n[5/5] exporting figures"); visualize.main()
print(f"\ndone in {time.time() - t0:.0f}s  ->  outputs/tables, outputs/figures, outputs/traffic_dw.sqlite")
