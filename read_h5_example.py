import h5py
import numpy as np

def read_h5_dataset(file_path):
    """
    Example script to read the .h5 dataset produced by the LiDAR collection code.
    """
    print(f"Opening dataset: {file_path}")
    
    # Open the HDF5 file in read mode
    with h5py.File(file_path, "r") as h5file:
        # 1. Read metadata attributes
        created_time = h5file.attrs.get("created", "Unknown")
        max_points = h5file.attrs.get("max_points", "Unknown")
        print(f"Dataset created at: {created_time}")
        print(f"Max distance points per scan: {max_points}")
        
        # 2. Access the datasets
        # These are resizable arrays where each row represents one complete 360-degree scan (or partial depending on sensor)
        distances = h5file["distances"]
        local_timestamps = h5file["local_timestamps"]
        device_scan_counter = h5file["device_scan_counter"]
        device_scan_nr = h5file["device_scan_nr"]
        start_index = h5file["start_index"]
        stop_index = h5file["stop_index"]
        index_interval = h5file["index_interval"]
        
        num_scans = distances.shape[0]
        print(f"\nTotal number of scans stored: {num_scans}")
        
        if num_scans == 0:
            print("The dataset is empty.")
            return

        # 3. Read specific scans (e.g., the very first scan)
        scan_idx = 0
        print(f"\n--- Data for Scan #{scan_idx} ---")
        
        # Load the relevant data into memory for this scan
        scan_dist = distances[scan_idx]
        ts = local_timestamps[scan_idx]
        dev_scan_cnt = device_scan_counter[scan_idx]
        start_idx = start_index[scan_idx]
        stop_idx = stop_index[scan_idx]
        interval = index_interval[scan_idx]
        
        print(f"Local Timestamp: {ts} (Unix time)")
        print(f"Device Scan Counter: {dev_scan_cnt}")
        print(f"Angular Start Index: {start_idx}, Stop Index: {stop_idx}, Step: {interval}")
        
        # 4. Process distance data
        # During storage, invalid measurements (-1) were saved as 65535.
        # Let's convert them to numpy NaNs for easier analysis, or back to -1.
        
        # Convert to float to support NaNs, or keep as integer if you use -1
        valid_distances = np.where(scan_dist == 65535, np.nan, scan_dist)
        
        # Or, filter out the invalid points completely
        valid_only = scan_dist[scan_dist != 65535]
        
        if len(valid_only) > 0:
            min_dist = np.min(valid_only)
            max_dist = np.max(valid_only)
            mean_dist = np.mean(valid_only)
            print(f"Valid points in this scan: {len(valid_only)}")
            print(f"Distance stats - Min: {min_dist} mm, Max: {max_dist} mm, Mean: {mean_dist:.2f} mm")
        else:
            print("No valid distance points in this scan.")
            
        # 5. Example: Read all timestamps at once
        # This is useful if you want to analyze the frequency of scans.
        # It loads the entire 'local_timestamps' column into a numpy array.
        all_timestamps = local_timestamps[:]
        if len(all_timestamps) > 1:
            avg_frequency = 1.0 / np.mean(np.diff(all_timestamps))
            print(f"\nAverage scan frequency: {avg_frequency:.2f} Hz")

if __name__ == "__main__":
    # Point this to your actual .h5 file path.
    # Example: "data/lidar_data_20260225_151241.h5"
    sample_file = "data/lidar_data_20260225_151241.h5"
    
    import os
    if os.path.exists(sample_file):
        read_h5_dataset(sample_file)
    else:
        print(f"Please update the 'sample_file' path. Could not find: {sample_file}")
        print("Provide a valid dataset path to run the example.")
