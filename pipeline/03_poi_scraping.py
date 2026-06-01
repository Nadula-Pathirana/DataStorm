"""
================================================================================
PHASE 03 — POI SCRAPING  (v6 — kumi-hardened)
DataStorm 7.0 | Axion Team
================================================================================
v6 fixes based on observed behaviour:
  - kumi succeeds but is SLOW (times out at 60s, succeeds at 90s+)
  - 504s happen randomly — need longer waits between retries
  - Failed batches are skipped and logged; pipeline never dies
  - Timeout raised to 110s  (kumi needs up to ~90s for larger provinces)
  - Retry delays: 15s, 30s, 45s  (was 10/15/20 — too short for kumi recovery)
  - On full exhaustion: log missing batch, continue to next — never crash
  - After all provinces: re-attempt any failed batches once more (bonus pass)
================================================================================
"""

import os, json, time, warnings
import requests
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path

warnings.filterwarnings("ignore")

# ──────────────────────────────────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────────────────────────────────
OUTPUT_PATH = "data/bronze/poi_raw.parquet"
CACHE_META  = "data/bronze/poi_scraping_summary.json"

ENDPOINT = "https://overpass.kumi.systems/api/interpreter"
HEADERS  = {"User-Agent": "DataStorm-POI-Scraper/6.0", "Accept": "*/*"}

PROVINCES = {
    "Western":       [6.20, 79.70, 7.40, 80.20],
    "Central":       [6.60, 80.40, 7.70, 81.00],
    "North-Western": [6.50, 79.60, 7.60, 80.40],
    "Southern":      [5.90, 80.00, 6.80, 81.00],
    "Sabaragamuwa":  [6.50, 80.20, 6.95, 80.90],
    "Eastern":       [7.00, 81.35, 8.65, 81.90],
    "NorthCentral":  [7.70, 80.35, 8.90, 81.00],
    "Uva":           [6.60, 80.80, 7.20, 81.55],
    "Northern":      [8.35, 79.70, 9.85, 80.50],
}

# 5 types per batch → 10 union arms → kumi handles without OOM
MINI_BATCHES = [
    [("amenity","school",1.20),("amenity","hospital",1.50),("amenity","clinic",1.20),
     ("amenity","pharmacy",1.30),("amenity","university",1.40)],

    [("amenity","marketplace",1.80),("shop","supermarket",1.60),("shop","convenience",1.10),
     ("shop","market",1.50),("amenity","bank",1.10)],

    [("amenity","restaurant",0.90),("amenity","fast_food",0.85),("amenity","atm",0.80),
     ("amenity","doctors",1.00),("amenity","college",1.20)],

    [("highway","bus_stop",0.70),("amenity","bus_station",1.90),("railway","station",1.90),
     ("amenity","fuel",0.75),("amenity","kindergarten",0.90)],

    [("amenity","place_of_worship",1.00),("tourism","hotel",0.80),("tourism","guest_house",0.70),
     ("leisure","park",0.60),("office","government",0.85)],
]

ALL_TYPES  = [e for b in MINI_BATCHES for e in b]
WEIGHT_MAP = {(k,v): w for k,v,w in ALL_TYPES}

SL_BOUNDS     = dict(min_lat=5.90, max_lat=9.90, min_lon=79.50, max_lon=81.95)
CACHE_MAX_AGE = 23    # hours

# ── Timing (tuned for kumi's observed behaviour) ───────────────────────────
QUERY_TIMEOUT   = 110          # kumi needs up to ~90s on large bboxes
RETRY_DELAYS    = [15, 30, 45] # longer waits → kumi has time to recover
SLEEP_OK        = 2            # sleep after a successful query
SLEEP_FAIL      = 5            # extra sleep after a failed batch before continuing


# ──────────────────────────────────────────────────────────────────────────────
# CACHE
# ──────────────────────────────────────────────────────────────────────────────
def cache_valid(force: bool) -> bool:
    if force or not os.path.exists(OUTPUT_PATH):
        return False
    return (time.time() - os.path.getmtime(OUTPUT_PATH)) / 3600 < CACHE_MAX_AGE


# ──────────────────────────────────────────────────────────────────────────────
# QUERY BUILDER
# ──────────────────────────────────────────────────────────────────────────────
def build_query(bbox: list, batch: list) -> str:
    s, w, n, e = bbox
    bb = f"{s},{w},{n},{e}"
    lines = []
    for key, val, _ in batch:
        lines.append(f'  node["{key}"="{val}"]({bb});')
        lines.append(f'  way["{key}"="{val}"]({bb});')
    return f"[out:json][timeout:100];\n(\n" + "\n".join(lines) + "\n);\nout center;"


# ──────────────────────────────────────────────────────────────────────────────
# API ENGINE
# ──────────────────────────────────────────────────────────────────────────────
def query_overpass(query: str) -> dict | None:
    """
    POST to kumi with generous timeout.
    Retries 3× with increasing delays.
    Returns None on total failure — caller decides what to do.
    """
    for attempt in range(3):
        try:
            resp = requests.post(
                ENDPOINT,
                data={"data": query},
                headers=HEADERS,
                timeout=QUERY_TIMEOUT,
            )

            if resp.status_code == 200:
                return resp.json()

            if resp.status_code == 429:
                wait = 30 + attempt * 15
                print(f"        ⚠ Rate limited (429) — waiting {wait}s")
                time.sleep(wait)
                continue

            if resp.status_code in (502, 503, 504):
                wait = RETRY_DELAYS[attempt]
                print(f"        ⚠ Server error {resp.status_code} — retry {attempt+1}/3 in {wait}s")
                time.sleep(wait)
                continue

            if resp.status_code == 406:
                # GET fallback
                resp2 = requests.get(ENDPOINT, params={"data": query},
                                     headers=HEADERS, timeout=QUERY_TIMEOUT)
                if resp2.status_code == 200:
                    return resp2.json()

            print(f"        ✗ HTTP {resp.status_code}")
            return None

        except requests.Timeout:
            wait = RETRY_DELAYS[attempt]
            print(f"        ⚠ Timeout (attempt {attempt+1}/3) — retry in {wait}s")
            time.sleep(wait)

        except Exception as e:
            print(f"        ✗ {type(e).__name__}: {str(e)[:80]}")
            return None

    return None   # exhausted all retries


# ──────────────────────────────────────────────────────────────────────────────
# PARSER
# ──────────────────────────────────────────────────────────────────────────────
_STRIP = ("amenity_","shop_","tourism_","highway_","railway_",
          "leisure_","office_","public_transport_")

def _poi_type(key, val):
    raw = f"{key}_{val}"
    for p in _STRIP:
        if raw.startswith(p):
            return raw[len(p):]
    return raw

def parse_response(data: dict, province: str) -> list:
    if not data or "elements" not in data:
        return []
    records = []
    for el in data["elements"]:
        try:
            t = el.get("type")
            if   t == "node": lat, lon = el.get("lat"), el.get("lon")
            elif t == "way":  c = el.get("center",{}); lat, lon = c.get("lat"), c.get("lon")
            else: continue
            if lat is None or lon is None: continue

            tags = el.get("tags", {})
            poi_type, weight = "other", 1.0
            for (k,v), w in WEIGHT_MAP.items():
                if tags.get(k) == v:
                    poi_type, weight = _poi_type(k,v), w
                    break

            name = (tags.get("name") or tags.get("name:en")
                    or tags.get("name:si") or tags.get("name:ta") or "Unknown")

            records.append({
                "poi_id":     f"{poi_type}_{el['id']}",
                "poi_type":   poi_type,
                "name":       name,
                "latitude":   float(lat),
                "longitude":  float(lon),
                "province":   province,
                "poi_weight": float(weight),
                "osm_type":   t,
            })
        except Exception:
            continue
    return records


# ──────────────────────────────────────────────────────────────────────────────
# SCRAPE  — sequential, skip-and-log on failure, bonus retry pass
# ──────────────────────────────────────────────────────────────────────────────
def scrape_all() -> pd.DataFrame:
    all_records = []
    failed      = []          # list of (province, bbox, batch_idx, batch) to retry
    total_q     = len(PROVINCES) * len(MINI_BATCHES)
    q_idx       = 0

    # ── Main pass ────────────────────────────────────────────────────────────
    for p_idx, (province, bbox) in enumerate(PROVINCES.items(), 1):
        prov_count = 0
        print(f"\n[{p_idx}/{len(PROVINCES)}] ▶ {province}")

        for b_idx, batch in enumerate(MINI_BATCHES, 1):
            q_idx += 1
            types_str = ", ".join(v for _,v,_ in batch)
            query   = build_query(bbox, batch)
            data    = query_overpass(query)
            records = parse_response(data, province) if data else []

            if data is None:
                print(f"      [{q_idx:>2}/{total_q}] batch {b_idx}: SKIPPED — will retry later")
                failed.append((province, bbox, b_idx, batch))
                time.sleep(SLEEP_FAIL)
            else:
                all_records.extend(records)
                prov_count += len(records)
                status = "✔" if records else "·"
                print(f"      [{q_idx:>2}/{total_q}] {status} batch {b_idx}: {len(records):>5} POIs  ({types_str})")
                time.sleep(SLEEP_OK)

        print(f"      ── province total: {prov_count:,}  |  running: {len(all_records):,}")

    # ── Bonus retry pass for any failed batches ───────────────────────────────
    if failed:
        print(f"\n🔁 Retrying {len(failed)} failed batch(es) …")
        time.sleep(10)   # let kumi breathe

        still_failed = []
        for province, bbox, b_idx, batch in failed:
            print(f"   ↻ {province} batch {b_idx} …")
            query   = build_query(bbox, batch)
            data    = query_overpass(query)
            records = parse_response(data, province) if data else []

            if data is None:
                print(f"   ✗ {province} batch {b_idx} failed again — skipping")
                still_failed.append((province, b_idx))
            else:
                all_records.extend(records)
                print(f"   ✔ {province} batch {b_idx}: {len(records):,} POIs recovered")
            time.sleep(SLEEP_OK)

        if still_failed:
            print(f"\n   ⚠ Permanently skipped: {still_failed}")
            print("     (coverage may be slightly incomplete — network instability)")

    return pd.DataFrame(all_records) if all_records else pd.DataFrame()


# ──────────────────────────────────────────────────────────────────────────────
# VALIDATE
# ──────────────────────────────────────────────────────────────────────────────
def validate(df: pd.DataFrame) -> pd.DataFrame:
    n0 = len(df)
    df = df.dropna(subset=["latitude","longitude"])
    df = df[df["latitude"].between(SL_BOUNDS["min_lat"], SL_BOUNDS["max_lat"]) &
            df["longitude"].between(SL_BOUNDS["min_lon"], SL_BOUNDS["max_lon"])]
    df = df.drop_duplicates(subset=["poi_id"])
    print(f"\n   Validation: {n0:,} raw → {len(df):,} clean  (removed {n0-len(df):,})")
    return df.reset_index(drop=True)


# ──────────────────────────────────────────────────────────────────────────────
# SPATIAL FEATURES
# ──────────────────────────────────────────────────────────────────────────────
def add_spatial_features(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df["grid_cell_id"] = (
        (df["latitude"]  / 0.01).astype(int).astype(str) + "_" +
        (df["longitude"] / 0.01).astype(int).astype(str)
    )
    df["poi_density_local"] = df.groupby("grid_cell_id")["poi_id"].transform("count")
    df["demand_signal"]     = df["poi_weight"] * np.log1p(df["poi_density_local"])

    centroids = {p: ((b[0]+b[2])/2, (b[1]+b[3])/2) for p,b in PROVINCES.items()}
    c_lat = np.array([centroids.get(p,(np.nan,np.nan))[0] for p in df["province"]])
    c_lon = np.array([centroids.get(p,(np.nan,np.nan))[1] for p in df["province"]])
    dlat  = np.radians(c_lat - df["latitude"].values)
    dlon  = np.radians(c_lon - df["longitude"].values)
    a     = (np.sin(dlat/2)**2
             + np.cos(np.radians(df["latitude"].values))
             * np.cos(np.radians(c_lat))
             * np.sin(dlon/2)**2)
    df["dist_from_centroid_km"]  = (6371 * 2 * np.arcsin(np.sqrt(a))).round(3)
    df["province_accessibility"] = np.exp(-df["dist_from_centroid_km"] / 10.0)
    return df


# ──────────────────────────────────────────────────────────────────────────────
# SAVE
# ──────────────────────────────────────────────────────────────────────────────
def save_outputs(df: pd.DataFrame):
    Path("data/bronze").mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUTPUT_PATH, index=False, engine="pyarrow")
    mb = Path(OUTPUT_PATH).stat().st_size / 1_048_576
    summary = {
        "total_pois":       int(len(df)),
        "by_type":          {k: int(v) for k,v in df["poi_type"].value_counts().items()},
        "by_province":      {k: int(v) for k,v in df["province"].value_counts().items()},
        "timestamp":        datetime.now().isoformat(),
        "spatial_features": True,
    }
    with open(CACHE_META, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\n💾 Saved: {OUTPUT_PATH}  ({mb:.2f} MB, {len(df):,} rows)")
    print(f"   Saved: {CACHE_META}")


# ──────────────────────────────────────────────────────────────────────────────
# REPORT
# ──────────────────────────────────────────────────────────────────────────────
def report(df: pd.DataFrame):
    if df.empty:
        return
    mx = df["poi_type"].value_counts().max()
    print("\n" + "═"*60)
    print("  PHASE 03 COMPLETE")
    print("═"*60)
    print(f"  Total POIs         : {len(df):,}")
    print(f"  POI types          : {df['poi_type'].nunique()}")
    print(f"  Provinces          : {df['province'].nunique()}")
    print(f"  Grid cells (~1km²) : {df['grid_cell_id'].nunique():,}")
    print(f"  Avg demand signal  : {df['demand_signal'].mean():.4f}")
    print("\n  BY PROVINCE:")
    for p, c in df["province"].value_counts().items():
        bar = "█" * int(c/mx*24)
        print(f"    {p:<18} {c:>7,}  {bar}")
    print("\n  TOP POI TYPES:")
    for t, c in df["poi_type"].value_counts().head(10).items():
        bar = "█" * int(c/mx*24)
        print(f"    {t:<22} {c:>7,}  {bar}")
    print("═"*60)


# ──────────────────────────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────────────────────────
def main(force_refresh: bool = False):
    n_q = len(PROVINCES) * len(MINI_BATCHES)
    print("="*60)
    print("  PHASE 03 — POI SCRAPING  v6 (kumi-hardened)")
    print("  DataStorm 7.0 | Axion Team")
    print("="*60)
    print(f"  Provinces   : {len(PROVINCES)}")
    print(f"  POI types   : {len(ALL_TYPES)}")
    print(f"  API calls   : {n_q}  (5 types per mini-batch)")
    print(f"  Timeout     : {QUERY_TIMEOUT}s per query")
    print(f"  Retry waits : {RETRY_DELAYS}s")
    print(f"  Endpoint    : {ENDPOINT}")

    if cache_valid(force_refresh):
        print("\n⚡ Cache valid — loading from disk")
        df = pd.read_parquet(OUTPUT_PATH)
        print(f"   Loaded {len(df):,} POIs")
        report(df)
        return df

    print("\n🚀 Starting scrape …")
    t0 = time.time()

    df = scrape_all()

    if df.empty:
        print("\n❌ No POIs collected at all — network issue.")
        return df

    df = validate(df)
    df = add_spatial_features(df)
    save_outputs(df)
    report(df)

    elapsed = time.time() - t0
    print(f"\n✅ Phase 03 complete in {elapsed/60:.1f} min")
    print("   Next → Phase 04 loads: data/bronze/poi_raw.parquet\n")
    return df


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--force-refresh", action="store_true")
    args = ap.parse_args()
    main(force_refresh=args.force_refresh)