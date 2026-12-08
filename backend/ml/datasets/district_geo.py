"""
Pure-Python reader for ICRISAT District-Level Database shapefiles (.dbf + .shp)
extracting verified district bounding-box centroids without external GIS binary dependencies.
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Dict, List

import pandas as pd

from ml.config import RAW_DATA_DIR


def _read_dbf_records(dbf_path: Path) -> List[Dict[str, object]]:
    with open(dbf_path, "rb") as f:
        header = f.read(32)
        num_records = struct.unpack("<I", header[4:8])[0]
        header_len, record_len = struct.unpack("<HH", header[8:12])
        fields = []
        while f.tell() < header_len - 1:
            desc = f.read(32)
            if not desc or desc[0] == 0x0D:
                break
            name = desc[:11].split(b"\x00")[0].decode("utf-8", "ignore").strip()
            ftype = chr(desc[11])
            flen = desc[16]
            fields.append((name, ftype, flen))
        f.seek(header_len)
        rows: List[Dict[str, object]] = []
        for _ in range(num_records):
            rec = f.read(record_len)
            if not rec or len(rec) < record_len:
                break
            if rec[0] == 0x2A:  # deleted record marker
                continue
            pos = 1
            row: Dict[str, object] = {}
            for name, ftype, flen in fields:
                raw_val = rec[pos : pos + flen].decode("utf-8", "ignore").strip()
                pos += flen
                if ftype in ("N", "F") and raw_val:
                    try:
                        row[name] = float(raw_val) if "." in raw_val else int(raw_val)
                    except ValueError:
                        row[name] = raw_val
                else:
                    row[name] = raw_val
            rows.append(row)
        return rows


def _read_shp_centroids(shp_path: Path) -> List[Dict[str, float]]:
    centroids: List[Dict[str, float]] = []
    with open(shp_path, "rb") as f:
        f.seek(100)  # skip main 100-byte file header
        while True:
            rec_hdr = f.read(8)
            if not rec_hdr or len(rec_hdr) < 8:
                break
            _rec_num, content_len_words = struct.unpack(">II", rec_hdr)
            content = f.read(content_len_words * 2)
            if len(content) < 36:
                centroids.append({"centroid_lon": None, "centroid_lat": None})
                continue
            shape_type = struct.unpack("<I", content[0:4])[0]
            if shape_type in (3, 5, 13, 15, 23, 25):  # Polygon / PolyLine families have bbox
                xmin, ymin, xmax, ymax = struct.unpack("<4d", content[4:36])
                centroids.append(
                    {
                        "centroid_lon": round((xmin + xmax) / 2.0, 4),
                        "centroid_lat": round((ymin + ymax) / 2.0, 4),
                    }
                )
            else:
                centroids.append({"centroid_lon": None, "centroid_lat": None})
    return centroids


def load_icrisat_district_centroids() -> pd.DataFrame:
    dbf_path = RAW_DATA_DIR / "India_dld.dbf"
    shp_path = RAW_DATA_DIR / "India_dld.shp"
    if not dbf_path.exists() or not shp_path.exists():
        raise FileNotFoundError(f"Missing India_dld shapefile components in {RAW_DATA_DIR}")
    attrs = _read_dbf_records(dbf_path)
    centers = _read_shp_centroids(shp_path)
    n = min(len(attrs), len(centers))
    merged = []
    for i in range(n):
        row = dict(attrs[i])
        row.update(centers[i])
        merged.append(row)
    df = pd.DataFrame(merged)
    return df


if __name__ == "__main__":
    df = load_icrisat_district_centroids()
    print("SHP COLUMNS:", list(df.columns), "ROWS:", len(df))
    print(df.head(5).to_string())
