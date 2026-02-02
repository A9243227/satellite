import argparse
import os
import json
import sys
from datetime import datetime, timedelta
import cv2
import numpy as np

# Import custom modules
from src.gee_client import initialize_gee, get_sentinel_image, download_image_to_tiff
from src.image_processor import align_images, calculate_ndvi, detect_changes, get_change_contours
from src.object_detector import ObjectDetector
from src.db_manager import DBManager

TEMP_DIR = "temp_images"

def main():
    parser = argparse.ArgumentParser(description="Satellite Image Change Detection Pipeline")
    parser.add_argument("--lat", type=float, required=True, help="Latitude of the location")
    parser.add_argument("--lon", type=float, required=True, help="Longitude of the location")
    parser.add_argument("--date", type=str, required=True, help="Target date (YYYY-MM-DD)")
    parser.add_argument("--prev-date", type=str, help="Previous date (YYYY-MM-DD). Defaults to 30 days prior.")
    
    args = parser.parse_args()
    
    # Setup
    os.makedirs(TEMP_DIR, exist_ok=True)
    
    # 1. Initialize GEE
    try:
        initialize_gee()
    except Exception:
        # For demo purposes, if GEE fails, we might mock or exit
        print(json.dumps({"error": "GEE Initialization failed"}))
        return

    # 2. Define Dates
    target_date = datetime.strptime(args.date, "%Y-%m-%d")
    if args.prev_date:
        prev_date = datetime.strptime(args.prev_date, "%Y-%m-%d")
    else:
        prev_date = target_date - timedelta(days=30)
        
    # Date ranges (giving a 2-week window to find cloud-free images)
    window = timedelta(days=15)
    
    t1_start = (target_date - window).strftime("%Y-%m-%d")
    t1_end = (target_date + window).strftime("%Y-%m-%d")
    
    t0_start = (prev_date - window).strftime("%Y-%m-%d")
    t0_end = (prev_date + window).strftime("%Y-%m-%d")

    # 3. Fetch Images
    print(f"Fetching images for {t0_start}~{t0_end} and {t1_start}~{t1_end}...", file=sys.stderr)
    
    img_t1 = get_sentinel_image(args.lat, args.lon, t1_start, t1_end)
    img_t0 = get_sentinel_image(args.lat, args.lon, t0_start, t0_end)
    
    if not img_t1 or not img_t0:
        print(json.dumps({"error": "Could not find suitable images for both dates."}))
        return

    # 4. Download Images
    path_t1 = os.path.join(TEMP_DIR, "t1.tif")
    path_t0 = os.path.join(TEMP_DIR, "t0.tif")
    
    if not download_image_to_tiff(img_t1, path_t1):
        print(json.dumps({"error": "Failed to download T1 image"}))
        return
    if not download_image_to_tiff(img_t0, path_t0):
        print(json.dumps({"error": "Failed to download T0 image"}))
        return

    # 5. Process Images (Alignment & NDVI)
    # Align T0 to match T1
    im1_data, im0_aligned = align_images(path_t1, path_t0)
    
    if im1_data is None or im0_aligned is None:
        print(json.dumps({"error": "Image alignment failed"}))
        return

    # Calculate NDVI
    ndvi_t1 = calculate_ndvi(im1_data)
    ndvi_t0 = calculate_ndvi(im0_aligned)
    
    # 6. Change Detection
    # Detect where vegetation lost (T0 high, T1 low)
    # Using a simplified check: significant drop in NDVI
    change_mask = detect_changes(ndvi_t0, ndvi_t1, threshold=0.15)
    
    # Calculate change percentage
    total_pixels = change_mask.size
    changed_pixels = np.count_nonzero(change_mask)
    change_percent = (changed_pixels / total_pixels) * 100
    
    result = {
        "changed": change_percent > 1.0, # Threshold for "Something happened"
        "change_percent": round(change_percent, 2),
        "locations": [],
        "image_path_before": path_t0,
        "image_path_after": path_t1
    }

    # 7. Object Detection on Changes
    if change_percent > 1.0:
        detector = ObjectDetector()
        contours = get_change_contours(change_mask)
        
        # RGB Image for YOLO (Bands 0, 2, 3 in our 4-band Tiff? No.)
        # read_tiff returns [Red, NIR, Green, Blue]
        # We need RGB. R=0, G=2, B=3.
        rgb_t1 = im1_data[:, :, [0, 2, 3]].astype(np.uint8)
        
        db = DBManager()
        db.connect()
        db.init_db()
        
        for cnt in contours:
            detections = detector.analyze_change_area(rgb_t1, cnt)
            
            # If no detections but significant change, mark as "Land Clearing" or "Unknown"
            if not detections:
                detections = [{"class": "Land Clearing (Potential)", "confidence": 1.0, "bbox": []}]
            
            for det in detections:
                # Calculate centroid of change for mapping
                M = cv2.moments(cnt)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                else:
                    cx, cy = 0, 0
                
                # Convert pixel to lat/lon (Approximate for demo, ideally use rasterio transform)
                # Since we don't have the geotransform loaded in main easily without passing it around,
                # we will use the center point passed in args as approximation or just store pixel coords for now.
                # In a real app, use: src.xy(row, col) from rasterio.
                
                # Mocking exact coord shift for demo:
                det_lat = args.lat 
                det_lon = args.lon
                
                result["locations"].append({
                    "lat": det_lat,
                    "lon": det_lon,
                    "type": det['class'],
                    "confidence": det['confidence']
                })
                
                # Save to DB
                db.save_change(det_lat, det_lon, det['class'], det['confidence'], args.date)
        
        db.close()

    # Output JSON for n8n
    print(json.dumps(result))

if __name__ == "__main__":
    main()
