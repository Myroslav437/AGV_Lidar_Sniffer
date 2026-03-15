"""
LiDAR timelapse GIF generator – fast NumPy/PIL renderer with WiFi overlay.

Overlays FH.7000 WiFi signal data (signal_power, ping) aligned by timestamp
onto each LiDAR scan frame. Nearest-neighbour matching with staleness guard.

Usage:
    py make_timelapse.py                    # 5000 frames, 15 fps
    py make_timelapse.py --frames 10000
    py make_timelapse.py --fps 10           # slower playback
    py make_timelapse.py --max_dist 12000   # wider view (mm)
    py make_timelapse.py --no_wifi          # skip WiFi overlay
"""

import argparse
import csv
import glob
import os
import sys
import time

import h5py
import numpy as np
from datetime import datetime
from PIL import Image, ImageDraw
import matplotlib.cm as cm

# ── CLI ───────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--file",     default=None)
parser.add_argument("--wifi",     default=r"C:\Users\myros\Desktop\New folder\out_Myroslav_25-02_2026.csv",
                    help="Path to FH.7000 CSV file")
parser.add_argument("--no_wifi",  action="store_true", help="Disable WiFi overlay")
parser.add_argument("--frames",   type=int, default=5000)
parser.add_argument("--fps",      type=int, default=15)
parser.add_argument("--max_dist", type=int, default=8000)
parser.add_argument("--output",   default=None)
args = parser.parse_args()

# ── Canvas constants ──────────────────────────────────────────────────────────
W, H     = 500, 500
CX, CY   = W // 2, H // 2
MARGIN   = 18
BG_CLR   = (10, 10, 10)
GRID_CLR = (38, 38, 38)
GRID_LBL = (75, 75, 75)
TS_CLR   = (255, 255, 255)
SC_CLR   = (130, 130, 130)
BAR_BG   = (45, 45, 45)
BAR_FG   = (220, 95, 0)
CROSS    = (150, 150, 150)

MAX_DIST = args.max_dist
SCALE    = (min(CX, CY) - MARGIN) / MAX_DIST

# ── Plasma LUT ────────────────────────────────────────────────────────────────
LUT = (np.array([cm.plasma(i / 255)[:3] for i in range(256)]) * 255).astype(np.uint8)

# ── Locate LiDAR file ─────────────────────────────────────────────────────────
if args.file:
    h5_path = args.file
else:
    candidates = sorted(glob.glob("data/*.h5"))
    if not candidates:
        sys.exit("No .h5 files found in data/")
    h5_path = candidates[-1]

output_path = args.output or os.path.join("data", "lidar_timelapse.gif")
FPS         = args.fps
FRAME_MS    = int(1000 / FPS)

# ── Load LiDAR data ───────────────────────────────────────────────────────────
print(f"LiDAR : {h5_path}")
with h5py.File(h5_path, "r") as f:
    n_scans = f["distances"].shape[0]
    s_idx   = int(f["start_index"][0])
    e_idx   = int(f["stop_index"][0])
    step    = int(f["index_interval"][0])
    n_real  = int(np.ceil((e_idx - s_idx) / step)) + 1

    N_FRAMES   = min(args.frames, n_scans)
    sample_idx = np.linspace(0, n_scans - 1, N_FRAMES, dtype=int)

    print(f"Scans : {n_scans:,}  ->  {N_FRAMES:,} frames  ({N_FRAMES/FPS:.0f}s at {FPS} fps)")
    print(f"Geometry: {s_idx*0.1:.1f}-{e_idx*0.1:.1f} deg, {step*0.1:.2f} deg/pt, {n_real} pts/scan")
    print(f"Loading HDF5 ...", end=" ", flush=True)
    t0 = time.time()
    dists_raw  = f["distances"][sample_idx, :n_real]
    timestamps = f["local_timestamps"][sample_idx]
    dev_scans  = f["device_scan_counter"][sample_idx]
    print(f"done {time.time()-t0:.1f}s  ({dists_raw.nbytes/1e6:.0f} MB)")

t_start  = float(timestamps[0])
t_end    = float(timestamps[-1])
duration = t_end - t_start

# ── Pre-compute trig ──────────────────────────────────────────────────────────
angles_rad = np.deg2rad((s_idx + np.arange(n_real) * step) * 0.1)
COS_A = np.cos(angles_rad)
SIN_A = np.sin(angles_rad)

# ── Load WiFi data (FH.7000) ──────────────────────────────────────────────────
# Column indices in the CSV (matches var_list_Myroslav_25-02_2026.txt):
#   0  FH_ID_7000.TimeStamp
#   4  FH.7000.[mikrotik].ping
#   6  FH.7000.[mikrotik].signal_noise
#   7  FH.7000.[mikrotik].signal_power
#   8  FH.7000.[mikrotik].signal_quality

WIFI_AVAILABLE = False
aligned_sp = aligned_ping = aligned_gap = None
SP_MIN = SP_MAX = SP_RANGE = 0

if not args.no_wifi and os.path.exists(args.wifi):
    print(f"WiFi  : {args.wifi}")
    print(f"Loading WiFi CSV ...", end=" ", flush=True)
    t0 = time.time()

    wifi_ts_list   = []
    wifi_sp_list   = []   # signal_power  (dBm)
    wifi_ping_list = []   # ping          (ms)

    with open(args.wifi, "r", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        for row in reader:
            try:
                ts   = datetime.strptime(row[0].strip(), "%Y-%m-%d %H:%M:%S.%f").timestamp()
                sp   = float(row[7])
                ping = float(row[4])
                wifi_ts_list.append(ts)
                wifi_sp_list.append(sp)
                wifi_ping_list.append(ping)
            except (ValueError, IndexError):
                pass

    wifi_ts   = np.array(wifi_ts_list,   dtype=np.float64)
    wifi_sp   = np.array(wifi_sp_list,   dtype=np.float32)
    wifi_ping = np.array(wifi_ping_list, dtype=np.float32)
    print(f"done {time.time()-t0:.1f}s  ({len(wifi_ts):,} rows)")

    # Nearest-neighbour timestamp alignment
    raw_idx  = np.searchsorted(wifi_ts, timestamps)
    raw_idx  = np.clip(raw_idx, 0, len(wifi_ts) - 1)
    prev_idx = np.maximum(raw_idx - 1, 0)
    closer   = np.abs(wifi_ts[prev_idx] - timestamps) < np.abs(wifi_ts[raw_idx] - timestamps)
    wifi_fi  = np.where(closer, prev_idx, raw_idx)

    aligned_sp   = wifi_sp[wifi_fi]
    aligned_ping = wifi_ping[wifi_fi]
    aligned_gap  = np.abs(wifi_ts[wifi_fi] - timestamps)   # seconds to nearest sample

    SP_MIN   = float(aligned_sp.min())
    SP_MAX   = float(aligned_sp.max())
    SP_RANGE = max(SP_MAX - SP_MIN, 1.0)

    overlap  = ((aligned_gap < 5.0).sum() / N_FRAMES) * 100
    print(f"WiFi alignment: {overlap:.1f}% frames within 5s of a WiFi sample")
    print(f"Signal power: {SP_MIN:.0f} to {SP_MAX:.0f} dBm  |  "
          f"Ping: {aligned_ping.min():.1f}-{aligned_ping.max():.1f} ms")
    WIFI_AVAILABLE = True
else:
    if not args.no_wifi:
        print(f"WiFi CSV not found at {args.wifi} — skipping overlay")

# ── Static grid layer ─────────────────────────────────────────────────────────
grid_base = Image.new("RGB", (W, H), BG_CLR)
gd = ImageDraw.Draw(grid_base)
ring_step = 1000 if MAX_DIST <= 10000 else 2000
for r_mm in range(ring_step, MAX_DIST + 1, ring_step):
    r_px = int(r_mm * SCALE)
    gd.ellipse([CX - r_px, CY - r_px, CX + r_px, CY + r_px], outline=GRID_CLR)
    lx = int(CX + r_px * 0.66)
    ly = int(CY - r_px * 0.66)
    gd.text((lx, ly), f"{r_mm//1000}m", fill=GRID_LBL)
gd.line([CX - 5, CY, CX + 5, CY], fill=CROSS)
gd.line([CX, CY - 5, CX, CY + 5], fill=CROSS)
GRID_ARR = np.array(grid_base, dtype=np.uint8)
del grid_base, gd

# ── WiFi panel constants ──────────────────────────────────────────────────────
SPARK_LEN  = 100    # frames of signal history shown in sparkline
STALE_S    = 5.0    # seconds — treat WiFi sample as stale beyond this gap
PNL_X1     = W - 168
PNL_Y1     = 4
PNL_X2     = W - 4
PNL_Y2     = 76
PNL_BG     = (20, 20, 20)

def _sp_color(dbm: float) -> tuple:
    """Signal quality colour: green -> yellow -> orange -> red."""
    if   dbm >= -50: return (50, 215, 90)
    elif dbm >= -60: return (195, 215, 40)
    elif dbm >= -70: return (255, 150, 0)
    else:            return (255, 60, 60)

def _draw_wifi_panel(draw: ImageDraw.ImageDraw, fi: int) -> None:
    sp   = float(aligned_sp[fi])
    ping = float(aligned_ping[fi])
    gap  = float(aligned_gap[fi])
    stale = gap > STALE_S

    clr     = (100, 100, 100) if stale else _sp_color(sp)
    dim_clr = (70, 70, 70)    if stale else (150, 150, 150)

    # Normalise signal for bar fill: -80 dBm = 0, -10 dBm = 1
    norm = max(0.0, min(1.0, (sp + 80) / 70.0))

    # ── Panel background ──────────────────────────────────────────────────
    draw.rectangle([PNL_X1, PNL_Y1, PNL_X2, PNL_Y2], fill=PNL_BG)

    # ── WiFi bars icon (4 columns, increasing height) ─────────────────────
    ix, iy = PNL_X1 + 5, PNL_Y1 + 5
    for i, (bar_h, thresh) in enumerate([(5, 0.25), (8, 0.45), (11, 0.65), (14, 0.85)]):
        filled = (not stale) and (norm >= thresh)
        draw.rectangle([ix + i*5, iy + 14 - bar_h, ix + i*5 + 3, iy + 14],
                       fill=(clr if filled else (40, 40, 40)))

    # ── dBm value ─────────────────────────────────────────────────────────
    prefix = "~" if stale else ""
    draw.text((ix + 28, PNL_Y1 + 5),  f"{prefix}{sp:+.0f} dBm", fill=clr)

    # ── Signal strength bar ───────────────────────────────────────────────
    sbx1, sby = PNL_X1 + 5, PNL_Y1 + 27
    sbx2      = PNL_X2 - 5
    draw.rectangle([sbx1, sby, sbx2, sby + 7], fill=(38, 38, 38))
    if not stale:
        bw = int((sbx2 - sbx1) * norm)
        if bw > 0:
            draw.rectangle([sbx1, sby, sbx1 + bw, sby + 7], fill=clr)

    # ── Ping ──────────────────────────────────────────────────────────────
    draw.text((PNL_X1 + 5, PNL_Y1 + 40), f"ping {prefix}{ping:.1f} ms", fill=dim_clr)

    # ── Sparkline (last SPARK_LEN frames of signal_power) ─────────────────
    i0   = max(0, fi - SPARK_LEN + 1)
    hist = aligned_sp[i0 : fi + 1]
    if len(hist) >= 2:
        slx1, sly1 = PNL_X1 + 5, PNL_Y1 + 54
        slx2, sly2 = PNL_X2 - 5, PNL_Y2 - 4
        slw, slh   = slx2 - slx1, sly2 - sly1
        draw.rectangle([slx1, sly1, slx2, sly2], fill=(28, 28, 28))

        pts = [
            (slx1 + int(j * slw / max(len(hist) - 1, 1)),
             sly2 - int((v - SP_MIN) / SP_RANGE * slh))
            for j, v in enumerate(hist)
        ]
        line_clr = (70, 70, 70) if stale else clr
        draw.line(pts, fill=line_clr, width=1)
        # Dot at current position
        cx_, cy_ = pts[-1]
        draw.rectangle([cx_ - 2, cy_ - 2, cx_ + 2, cy_ + 2], fill=line_clr)

# ── Frame renderer ────────────────────────────────────────────────────────────
def render(fi: int) -> Image.Image:
    dist  = dists_raw[fi].astype(np.float32)
    valid = (dist > 0) & (dist < 65535) & (dist <= MAX_DIST)
    d, ca, sa = dist[valid], COS_A[valid], SIN_A[valid]

    px = np.round(CX + d * ca * SCALE).astype(np.int32)
    py = np.round(CY - d * sa * SCALE).astype(np.int32)

    norm_c = np.clip((d / MAX_DIST * 255).astype(np.int32), 0, 255)
    colors = LUT[norm_c]

    canvas = GRID_ARR.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            canvas[np.clip(py + dy, 0, H-1), np.clip(px + dx, 0, W-1)] = colors

    img  = Image.fromarray(canvas)
    draw = ImageDraw.Draw(img)

    # Timestamp + scan counter (top-left)
    ts_str = datetime.fromtimestamp(float(timestamps[fi])).strftime("%H:%M:%S")
    draw.text((6, 6),  ts_str,                   fill=TS_CLR)
    draw.text((6, 19), f"#{int(dev_scans[fi])}", fill=SC_CLR)

    # WiFi panel (top-right)
    if WIFI_AVAILABLE:
        _draw_wifi_panel(draw, fi)

    # Progress bar (bottom)
    prog = (float(timestamps[fi]) - t_start) / max(duration, 1)
    bx1, bx2 = 4, W - 4
    by1, by2 = H - 10, H - 4
    draw.rectangle([bx1, by1, bx2, by2], fill=BAR_BG)
    filled = int(bx1 + (bx2 - bx1) * prog)
    if filled > bx1:
        draw.rectangle([bx1, by1, filled, by2], fill=BAR_FG)

    return img.convert("P", palette=Image.ADAPTIVE, colors=256)

# ── Stream frames into GIF ────────────────────────────────────────────────────
print(f"\nRendering + saving -> {output_path}")
render_start = time.time()

def frame_stream():
    for fi in range(N_FRAMES):
        yield render(fi)
        n = fi + 1
        if n % 500 == 0 or n == 1:
            el  = time.time() - render_start
            eta = el / n * (N_FRAMES - n)
            print(f"  {n:6,}/{N_FRAMES:,}  {el:.0f}s  ETA ~{eta:.0f}s  ({n/el:.0f} fr/s)")

gen   = frame_stream()
first = next(gen)
first.save(output_path, save_all=True, append_images=gen,
           duration=FRAME_MS, loop=0, optimize=True)

elapsed = time.time() - render_start
size_mb = os.path.getsize(output_path) / 1e6
print(f"\nDone in {elapsed:.1f}s  |  {size_mb:.1f} MB  |  {output_path}")
print(f"Playback: {N_FRAMES/FPS:.0f}s  covers {duration/3600:.2f}h  "
      f"({duration/(N_FRAMES/FPS):.0f}x speedup)")
