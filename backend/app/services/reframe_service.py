"""Smart vertical reframing using MediaPipe face detection.

For 9:16 format:
  1. Detect faces in sampled frames
  2. Track the primary face across frames
  3. Create a 9:16 crop window centered on the face
  4. Smooth crop movement between frames
  5. Fall back to center crop when no face detected

This is an independent design, not OpusClip's proprietary algorithm.
"""

import logging
import os
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

_MP_FACE_DETECTION = None


def _get_face_detector():
    """Lazy import MediaPipe face detection."""
    global _MP_FACE_DETECTION
    if _MP_FACE_DETECTION is None:
        import mediapipe as mp
        _MP_FACE_DETECTION = mp.solutions.face_detection.FaceDetection(
            model_selection=0, min_detection_confidence=0.5
        )
    return _MP_FACE_DETECTION


def detect_faces_in_frame(
    frame, min_confidence: float = 0.5
) -> List[Tuple[int, int, int, int]]:
    """Detect faces in a single frame.

    Args:
        frame: BGR numpy array from OpenCV.
        min_confidence: Minimum detection confidence.

    Returns:
        List of (x, y, w, h) bounding boxes in pixel coordinates.
    """
    import cv2

    detector = _get_face_detector()
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = detector.process(rgb_frame)

    faces = []
    if results.detections:
        h, w = frame.shape[:2]
        for detection in results.detections:
            if detection.score[0] < min_confidence:
                continue
            bbox = detection.location_data.relative_bounding_box
            x = int(bbox.xmin * w)
            y = int(bbox.ymin * h)
            width = int(bbox.width * w)
            height = int(bbox.height * h)
            faces.append((x, y, width, height))

    return faces


def select_primary_face(
    faces: List[Tuple[int, int, int, int]], frame_w: int, frame_h: int
) -> Optional[Tuple[int, int, int, int]]:
    """Select the primary face to track.

    Selection criteria (in order):
      1. Largest face (closest to camera)
      2. Centered in frame (most likely the main subject)

    Returns:
        (x, y, w, h) of the primary face, or None.
    """
    if not faces:
        return None

    if len(faces) == 1:
        return faces[0]

    # Score each face: size + centering
    center_x, center_y = frame_w // 2, frame_h // 2
    best_face = None
    best_score = -1

    for x, y, w, h in faces:
        face_center_x = x + w // 2
        face_center_y = y + h // 2
        size_score = w * h
        dist_score = -((face_center_x - center_x) ** 2 + (face_center_y - center_y) ** 2)
        combined = size_score + (dist_score / 10000)
        if combined > best_score:
            best_score = combined
            best_face = (x, y, w, h)

    return best_face


def compute_crop_window(
    face_box: Optional[Tuple[int, int, int, int]],
    frame_w: int,
    frame_h: int,
    target_ratio: str = "9:16",
    previous_crop: Optional[Tuple[int, int, int, int]] = None,
    smoothing: float = 0.3,
) -> Tuple[int, int, int, int]:
    """Compute the crop window for vertical reframing.

    Args:
        face_box: (x, y, w, h) of the detected face, or None.
        frame_w: Source frame width.
        frame_h: Source frame height.
        target_ratio: "9:16", "1:1", or "16:9".
        previous_crop: Previous crop window for smoothing.
        smoothing: Smoothing factor (0-1, higher = more smoothing).

    Returns:
        (x, y, w, h) crop window in source frame coordinates.
    """
    # Parse target ratio
    if target_ratio == "9:16":
        crop_w = frame_w
        crop_h = int(frame_w * 16 / 9)
    elif target_ratio == "1:1":
        crop_w = min(frame_w, frame_h)
        crop_h = crop_w
    else:  # 16:9
        crop_w = frame_w
        crop_h = int(frame_w * 9 / 16)

    # If crop height exceeds frame height, scale down
    if crop_h > frame_h:
        crop_h = frame_h
        crop_w = int(frame_h * 9 / 16) if target_ratio == "9:16" else crop_h

    # Determine center X
    if face_box:
        fx, fy, fw, fh = face_box
        face_center_x = fx + fw // 2
        target_crop_x = face_center_x - crop_w // 2
    else:
        target_crop_x = (frame_w - crop_w) // 2  # Center crop fallback

    # Clamp X to frame bounds
    target_crop_x = max(0, min(target_crop_x, frame_w - crop_w))

    # Determine center Y (slightly above center for face framing)
    if face_box:
        fx, fy, fw, fh = face_box
        face_center_y = fy + fh // 2
        # Give more headroom above the face
        target_crop_y = face_center_y - int(crop_h * 0.35)
    else:
        target_crop_y = (frame_h - crop_h) // 2

    # Clamp Y to frame bounds
    target_crop_y = max(0, min(target_crop_y, frame_h - crop_h))

    # Apply smoothing with previous crop
    if previous_crop:
        px, py, pw, ph = previous_crop
        smooth_x = int(px + (target_crop_x - px) * (1 - smoothing))
        smooth_y = int(py + (target_crop_y - py) * (1 - smoothing))
        target_crop_x = max(0, min(smooth_x, frame_w - crop_w))
        target_crop_y = max(0, min(smooth_y, frame_h - crop_h))

    return (target_crop_x, target_crop_y, crop_w, crop_h)


def sample_frames_for_faces(
    video_path: str,
    sample_interval_seconds: float = 1.0,
    min_confidence: float = 0.5,
) -> list:
    """Sample frames from a video and detect faces.

    Returns a list of (timestamp, face_box_or_none) tuples.
    """
    import cv2

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps if fps > 0 else 0

    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    samples = []
    current_time = 0.0

    while current_time <= duration:
        cap.set(cv2.CAP_PROP_POS_MSEC, current_time * 1000)
        ret, frame = cap.read()
        if not ret:
            break

        faces = detect_faces_in_frame(frame, min_confidence=min_confidence)
        primary = select_primary_face(faces, frame_w, frame_h) if faces else None

        samples.append(
            {
                "timestamp": round(current_time, 2),
                "face_box": primary,
                "frame_width": frame_w,
                "frame_height": frame_h,
            }
        )

        current_time += sample_interval_seconds

    cap.release()
    return samples