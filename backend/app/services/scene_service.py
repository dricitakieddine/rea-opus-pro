"""Scene detection using PySceneDetect.

Detects scene changes in a video and returns a list of scene segments
with start/end times and confidence scores.
"""

import logging

logger = logging.getLogger(__name__)


def detect_scenes(video_path: str, threshold: float = 27.0) -> list:
    """Detect scene changes in a video using PySceneDetect.

    Args:
        video_path: Path to the video file.
        threshold: Detection threshold (lower = more sensitive).

    Returns:
        List of dicts:
            {
                "start": float,  # Start time in seconds
                "end": float,    # End time in seconds
                "duration": float,
            }
    """
    from scenedetect import open_video, SceneManager
    from scenedetect.detectors import ContentDetector

    logger.info("Starting scene detection for %s", video_path)

    video = open_video(video_path)
    scene_manager = SceneManager()
    scene_manager.add_detector(ContentDetector(threshold=threshold))

    try:
        scene_manager.detect_scenes(video=video, show_progress=False)
        scene_list = scene_manager.get_scene_list()

        scenes = []
        for start_time, end_time in scene_list:
            start_sec = float(start_time)
            end_sec = float(end_time)
            scenes.append(
                {
                    "start": round(start_sec, 2),
                    "end": round(end_sec, 2),
                    "duration": round(end_sec - start_sec, 2),
                }
            )

        logger.info("Scene detection complete: %d scenes found", len(scenes))
        return scenes

    finally:
        pass