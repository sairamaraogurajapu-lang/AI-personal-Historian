import os
import logging
from typing import List

logger = logging.getLogger("app.ai_engine.video.keyframes")

try:
    import cv2
except ImportError:
    cv2 = None

def extract_video_keyframes(video_path: str, output_dir: str, num_frames: int = 3) -> List[str]:
    """
    Extract a specified number of keyframes from the video at regular intervals.
    """
    keyframes = []
    
    if cv2 is None:
        logger.warning("opencv-python is not installed. Skipping keyframes extraction.")
        return keyframes
        
    try:
        os.makedirs(output_dir, exist_ok=True)
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            logger.warning(f"Could not open video file {video_path}")
            return keyframes
            
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames > 0:
            # Distribute intervals evenly
            interval = total_frames // (num_frames + 1)
            video_filename = os.path.basename(video_path)
            video_base = os.path.splitext(video_filename)[0]
            
            for i in range(1, num_frames + 1):
                frame_idx = i * interval
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                success, frame = cap.read()
                if success:
                    keyframe_filename = f"keyframe_{video_base}_{i}.jpg"
                    keyframe_path = os.path.join(output_dir, keyframe_filename)
                    cv2.imwrite(keyframe_path, frame)
                    keyframes.append(keyframe_path)
                    
        cap.release()
        logger.info(f"Extracted {len(keyframes)} keyframes to {output_dir}")
    except Exception as e:
        logger.error(f"Error extracting video keyframes for {video_path}: {e}")
        
    return keyframes
