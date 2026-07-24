import os
import logging
from typing import Dict, Any

logger = logging.getLogger("app.ai_engine.video.thumbnail")

try:
    import cv2
except ImportError:
    cv2 = None

def extract_video_metadata(video_path: str) -> Dict[str, Any]:
    """
    Extract video metadata (duration, width, height, FPS, frame_count) using OpenCV.
    """
    metadata = {
        "duration": 0.0,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "frame_count": 0
    }
    
    if cv2 is None:
        logger.warning("opencv-python is not installed. Skipping video metadata extraction.")
        return metadata
        
    try:
        cap = cv2.VideoCapture(video_path)
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
            metadata["fps"] = round(fps, 2)
            metadata["frame_count"] = int(frame_count)
            metadata["width"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            metadata["height"] = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            if fps > 0:
                metadata["duration"] = round(frame_count / fps, 2)
            cap.release()
    except Exception as e:
        logger.warning(f"Failed to read video metadata from {video_path}: {e}")
        
    return metadata

def generate_video_thumbnail(video_path: str, output_dir: str) -> str:
    """
    Extract a frame from the video to serve as a thumbnail.
    """
    if cv2 is None:
        logger.warning("opencv-python is not installed. Cannot generate video thumbnail.")
        return ""
        
    try:
        os.makedirs(output_dir, exist_ok=True)
        video_filename = os.path.basename(video_path)
        thumbnail_filename = f"thumb_{os.path.splitext(video_filename)[0]}.jpg"
        thumbnail_path = os.path.join(output_dir, thumbnail_filename)
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            logger.warning(f"Could not open video file {video_path}")
            return ""
            
        # Try to capture frame at 1 second mark or first frame
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps))
        success, frame = cap.read()
        
        if not success:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            success, frame = cap.read()
            
        if success:
            cv2.imwrite(thumbnail_path, frame)
            logger.info(f"Video thumbnail generated successfully: {thumbnail_path}")
            cap.release()
            return thumbnail_path
        
        cap.release()
    except Exception as e:
        logger.error(f"Error generating video thumbnail for {video_path}: {e}")
        
    return ""
