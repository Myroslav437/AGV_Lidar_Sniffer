from frame import Frame
from server import UDP_Server
from data_storage import ScanStorage
from visualizer import start_visualizer, stop_visualizer

import numpy as np
import traceback
import copy
import math
import time

if __name__ == "__main__":
    # Configuration
    expected_distance_len = -1
    data_dir = "data"
    packet_count = 0

    # Create server and storage
    server = UDP_Server(9999, '192.168.0.100', 4000)
    storage = ScanStorage(data_dir=data_dir)

    # Start async visualizer (separate process, communicates via Queue)
    vis_process, vis_stop, vis_queue = start_visualizer(refresh_interval=0.3)

    try:
        # Start UDP server and initialize frame
        server.server_start()
        frame = Frame()

        while True:
            # Receive UDP data
            server.get_UDP_data()
            packet_count += 1

            # Decode frame (also captures local_timestamp)
            frame.receive_data(server.received_data)
            frame.decode()

            if frame.id == 1:
                expected_distance_len = int(math.ceil(((frame.signals.stop_index -
                                                        frame.signals.start_index) / frame.signals.index_interval)) + 1)
                print(f"[id=1] Scan #{frame.scan} | "
                      f"start={frame.signals.start_index} stop={frame.signals.stop_index} "
                      f"interval={frame.signals.index_interval} -> expect {expected_distance_len} pts")
                frame.distance = []

            elif frame.id == 6:
                if packet_count <= 20 or packet_count % 100 == 0:
                    print(f"[id=6] Scan #{frame.scan} | "
                          f"accumulated {len(frame.distance)} / {expected_distance_len} distances")

            # Full scan assembled
            if expected_distance_len > 0 and expected_distance_len == len(frame.distance):
                # Save complete scan to HDF5
                storage.save_scan(
                    distances=frame.distance,
                    local_timestamp=frame.local_timestamp,
                    device_scan=frame.scan,
                    device_scan_nr=frame.signals.scan_nr,
                    start_index=frame.signals.start_index,
                    stop_index=frame.signals.stop_index,
                    index_interval=frame.signals.index_interval,
                )

                # Send to visualizer (non-blocking, skip if queue full)
                try:
                    vis_queue.put_nowait({
                        "distances": list(frame.distance),
                        "start_index": frame.signals.start_index,
                        "stop_index": frame.signals.stop_index,
                        "index_interval": frame.signals.index_interval,
                        "local_timestamp": frame.local_timestamp,
                        "device_scan": frame.scan,
                    })
                except Exception:
                    pass  # Queue full, visualizer will catch up

                print(f">>> Scan #{frame.scan} SAVED | "
                      f"{len(frame.distance)} points | "
                      f"scan_nr={frame.signals.scan_nr} | "
                      f"ts={frame.local_timestamp:.3f}")

                frame.distance = []

    except KeyboardInterrupt:
        print("\nStopped by user.")

    except Exception:
        print(traceback.format_exc())

    finally:
        # Clean shutdown
        storage.close()
        stop_visualizer(vis_process, vis_stop)
        print('Closing server')
        server.close_connection()
        print('Connection ended')
