from ultralytics import YOLO
import cv2
import numpy as np

class ObjectDetector:
    def __init__(self, model_path='yolov8n.pt'):
        """
        Initializes the YOLO detector.
        Use 'yolov8n.pt' for standard COCO classes.
        For specific satellite tasks (buildings, land clearing), 
        you would train a custom model and pass its path here.
        """
        try:
            self.model = YOLO(model_path)
        except Exception as e:
            print(f"Failed to load model {model_path}: {e}")
            # Fallback to standard if custom fails
            if model_path != 'yolov8n.pt':
                print("Falling back to yolov8n.pt")
                self.model = YOLO('yolov8n.pt')
            else:
                raise

    def detect(self, image_rgb):
        """
        Runs inference on the image.
        Args:
            image_rgb: Numpy array (H, W, 3) in RGB order.
        Returns:
            List of dictionaries with 'class', 'confidence', 'bbox'.
        """
        # YOLO expects BGR usually if passing numpy from cv2, but here we might have RGB
        # Ultralytics handles both but expects consistent input.
        # Let's assume input is RGB.
        
        results = self.model(image_rgb, verbose=False)
        
        detections = []
        for result in results:
            boxes = result.boxes
            for box in boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                xyxy = box.xyxy[0].tolist()
                class_name = self.model.names[cls_id]
                
                detections.append({
                    'class': class_name,
                    'confidence': conf,
                    'bbox': xyxy
                })
        
        return detections

    def analyze_change_area(self, full_image, contour):
        """
        Crops the changed area defined by contour and runs detection.
        """
        x, y, w, h = cv2.boundingRect(contour)
        
        # Add some padding
        pad = 10
        x = max(0, x - pad)
        y = max(0, y - pad)
        w = min(full_image.shape[1] - x, w + 2*pad)
        h = min(full_image.shape[0] - y, h + 2*pad)
        
        crop = full_image[y:y+h, x:x+w]
        
        if crop.size == 0:
            return []
            
        return self.detect(crop)
