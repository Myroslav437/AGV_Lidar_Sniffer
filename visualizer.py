"""
Asynchronous LiDAR scan visualizer.

Runs in a separate process, receives scan data via multiprocessing.Queue,
and displays 2D polar scatter plots independently of data gathering.
"""

import multiprocessing
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from datetime import datetime


def _visualizer_loop(queue, stop_event, refresh_interval=0.3):
    """Main loop for the visualization process.

    Reads scan data from the queue and plots the most recent scan.

    Args:
        queue: multiprocessing.Queue carrying scan data dicts.
        stop_event: multiprocessing.Event to signal shutdown.
        refresh_interval: Seconds between plot refreshes.
    """
    plt.ion()
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.set_aspect("equal")
    ax.set_title("LiDAR Scan Visualizer — waiting for data...")
    ax.set_xlabel("X [mm]")
    ax.set_ylabel("Y [mm]")
    ax.grid(True, alpha=0.3)
    plt.draw()
    plt.pause(0.01)

    print("[Visualizer] Started, waiting for scan data...")
    scan_count = 0

    try:
        while not stop_event.is_set():
            # Drain queue to get the latest scan (skip stale ones)
            scan_data = None
            while True:
                try:
                    scan_data = queue.get_nowait()
                except Exception:
                    break

            if scan_data is not None:
                scan_count += 1
                distances = np.array(scan_data["distances"], dtype=np.float64)
                start_idx = scan_data["start_index"]
                stop_idx = scan_data["stop_index"]
                interval = scan_data["index_interval"]
                local_ts = scan_data["local_timestamp"]
                device_scan = scan_data["device_scan"]
                n_points = len(distances)

                # Calculate angles
                angles_deg = np.array([
                    (start_idx + i * interval) * 270.0 / 2700.0 - 135.0
                    for i in range(n_points)
                ])

                # Convert to Cartesian
                valid = (distances > 0) & (distances < 60000)
                x = distances * np.sin(np.deg2rad(angles_deg))
                y = distances * np.cos(np.deg2rad(angles_deg))

                # Plot
                ax.clear()
                ax.plot(x[valid], y[valid], ".", color="#10137a", markersize=2)
                ax.plot(0, 0, "r+", markersize=12, markeredgewidth=2)  # sensor origin
                ax.set_aspect("equal")

                ts_str = datetime.fromtimestamp(local_ts).strftime("%H:%M:%S.%f")[:-3]
                ax.set_title(
                    f"Scan #{device_scan} | {ts_str} | {n_points} pts | {scan_count} total"
                )
                ax.set_xlabel("X [mm]")
                ax.set_ylabel("Y [mm]")
                ax.grid(True, alpha=0.3)

            plt.pause(refresh_interval)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"[Visualizer] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        plt.close("all")
        print(f"[Visualizer] Stopped after displaying {scan_count} scans.")


def start_visualizer(refresh_interval=0.3):
    """Start the visualizer in a separate process.

    Args:
        refresh_interval: Seconds between plot refreshes.

    Returns:
        Tuple of (process, stop_event, queue) for later cleanup.
    """
    queue = multiprocessing.Queue(maxsize=10)
    stop_event = multiprocessing.Event()
    process = multiprocessing.Process(
        target=_visualizer_loop,
        args=(queue, stop_event, refresh_interval),
        daemon=False,
        name="LiDAR-Visualizer",
    )
    process.start()
    print(f"[Main] Visualizer process started (PID: {process.pid})")
    return process, stop_event, queue


def stop_visualizer(process, stop_event, timeout=5):
    """Stop the visualizer process cleanly.

    Args:
        process: The visualizer process.
        stop_event: The stop event to signal.
        timeout: Max seconds to wait for graceful shutdown.
    """
    if process is not None and process.is_alive():
        stop_event.set()
        process.join(timeout=timeout)
        if process.is_alive():
            process.terminate()
            print("[Main] Visualizer terminated forcefully.")
        else:
            print("[Main] Visualizer stopped gracefully.")
