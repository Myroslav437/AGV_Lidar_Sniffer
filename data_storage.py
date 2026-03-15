"""
HDF5-based storage for LiDAR scan data.

Stores complete scans with dual timestamps (local PC + device scan counter),
full distance arrays, and scan metadata in a compressed HDF5 file.
"""

import h5py
import numpy as np
import time
import os
from datetime import datetime


class ScanStorage:
    """Manages HDF5 file for storing LiDAR scan data.

    Each scan is appended as a new row to resizable datasets.
    Distances are gzip-compressed for compact storage.
    """

    def __init__(self, data_dir="data", max_points=2700):
        """
        Args:
            data_dir: Directory to store HDF5 files.
            max_points: Maximum number of distance points per scan (default 2700).
        """
        self.data_dir = data_dir
        self.max_points = max_points
        self.file_path = None
        self.h5file = None
        self.scan_count = 0

        os.makedirs(data_dir, exist_ok=True)
        self._create_file()

    def _create_file(self):
        """Create a new HDF5 file with the required datasets."""
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.file_path = os.path.join(self.data_dir, f"lidar_data_{timestamp_str}.h5")
        self.h5file = h5py.File(self.file_path, "w", libver="latest")

        # Resizable datasets — start with 0 rows, grow as scans arrive
        self.h5file.create_dataset(
            "distances",
            shape=(0, self.max_points),
            maxshape=(None, self.max_points),
            dtype=np.uint16,
            chunks=(1, self.max_points),
            compression="gzip",
            compression_opts=4,
        )

        self.h5file.create_dataset(
            "local_timestamps",
            shape=(0,),
            maxshape=(None,),
            dtype=np.float64,
        )

        self.h5file.create_dataset(
            "device_scan_counter",
            shape=(0,),
            maxshape=(None,),
            dtype=np.uint32,
        )

        self.h5file.create_dataset(
            "device_scan_nr",
            shape=(0,),
            maxshape=(None,),
            dtype=np.uint32,
        )

        self.h5file.create_dataset(
            "start_index",
            shape=(0,),
            maxshape=(None,),
            dtype=np.int16,
        )

        self.h5file.create_dataset(
            "stop_index",
            shape=(0,),
            maxshape=(None,),
            dtype=np.int16,
        )

        self.h5file.create_dataset(
            "index_interval",
            shape=(0,),
            maxshape=(None,),
            dtype=np.int16,
        )

        # Store creation metadata
        self.h5file.attrs["created"] = timestamp_str
        self.h5file.attrs["max_points"] = self.max_points

        # Enable SWMR so external tools can read while we write
        self.h5file.swmr_mode = True

        print(f"Storage file created: {self.file_path}")

    def save_scan(self, distances, local_timestamp, device_scan, device_scan_nr,
                  start_index, stop_index, index_interval):
        """Append one complete scan to the HDF5 file.

        Args:
            distances: list or array of distance values (up to max_points).
            local_timestamp: float, time.time() at scan completion.
            device_scan: uint32, scan counter from packet header.
            device_scan_nr: uint32, scan_nr from Signals (id=1 payload).
            start_index: int16, angular start index from Signals.
            stop_index: int16, angular stop index from Signals.
            index_interval: int16, angular step from Signals.
        """
        if self.h5file is None:
            raise RuntimeError("Storage file is not open")

        # Pad or truncate distances to max_points
        # Convert -1 (invalid measurement marker) to 65535 for uint16 storage
        dist_list = [d if d >= 0 else 65535 for d in distances[:min(len(distances), self.max_points)]]
        dist_array = np.zeros(self.max_points, dtype=np.uint16)
        n = len(dist_list)
        dist_array[:n] = np.array(dist_list, dtype=np.uint16)

        # Resize all datasets by 1 row
        idx = self.scan_count
        for name in ["distances", "local_timestamps", "device_scan_counter",
                      "device_scan_nr", "start_index", "stop_index", "index_interval"]:
            ds = self.h5file[name]
            new_shape = list(ds.shape)
            new_shape[0] = idx + 1
            ds.resize(new_shape)

        # Write data
        self.h5file["distances"][idx] = dist_array
        self.h5file["local_timestamps"][idx] = local_timestamp
        self.h5file["device_scan_counter"][idx] = device_scan
        self.h5file["device_scan_nr"][idx] = device_scan_nr
        self.h5file["start_index"][idx] = start_index
        self.h5file["stop_index"][idx] = stop_index
        self.h5file["index_interval"][idx] = index_interval

        self.h5file.flush()
        self.scan_count += 1

    def close(self):
        """Close the HDF5 file."""
        if self.h5file is not None:
            self.h5file.close()
            self.h5file = None
            print(f"Storage closed. {self.scan_count} scans saved to {self.file_path}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
