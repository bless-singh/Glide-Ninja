import time

from pathlib import Path

import cv2
import mediapipe as mp

from utils import *


from_json=import_json()

INDEX_FINGER_TIP_ID = 8


def create_tracker(
    model_path: from_json['tracking']['model_path'],
    camera_index: int = 0,
    min_detection_confidence: float = 0.5,
    min_presence_confidence: float = 0.5,
    min_tracking_confidence: float = 0.5,

):
    camera = cv2.VideoCapture(camera_index)
    if not camera.isOpened():
        raise RuntimeError(f"Could not open webcam at index {camera_index}")

    options = mp.tasks.vision.HandLandmarkerOptions(

        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=min_detection_confidence,
        min_hand_presence_confidence=min_presence_confidence,
        min_tracking_confidence=min_tracking_confidence,
    )

    landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
    return camera, landmarker, 0  # (camera, landmarker, last_timestamp_ms)



def get_index_tip(
    camera,
    landmarker,
    last_timestamp_ms: int,
    target_width: int | None = None,
    target_height: int | None = None,

):

    """
    Reads one webcam frame and returns (tip_xy, frame, new_timestamp_ms).
    - tip_xy: (x, y) pixel coordinates of the index fingertip, or None if no hand is seen.
    - frame: mirrored BGR OpenCV frame.
    """
    success, frame = camera.read()

    if not success:
        return None, None, last_timestamp_ms

    # Mirror horizontally so moving your hand right moves the pointer right

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    out_w = target_width or w
    out_h = target_height or h

    # MediaPipe expects RGB input wrapped in mp.Image

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    # VIDEO mode requires strictly increasing millisecond timestamps

    now_ms = int(time.perf_counter() * 1000)
    if now_ms <= last_timestamp_ms:
        now_ms = last_timestamp_ms + 1

    result = landmarker.detect_for_video(mp_image, now_ms)

    tip_xy = None

    if result.hand_landmarks:
        tip = result.hand_landmarks[0][INDEX_FINGER_TIP_ID]
        x = max(0, min(out_w - 1, int(tip.x * out_w)))
        y = max(0, min(out_h - 1, int(tip.y * out_h)))
        tip_xy = (x, y)

    return tip_xy, frame, now_ms



def close_tracker(camera, landmarker) -> None:
    """Releases the webcam and closes the MediaPipe landmarker."""

    landmarker.close()
    camera.release()



if __name__ == "__main__":

    # Quick standalone test: run `python src/tracker.py` from the project root

    model_file = from_json['tracking']['model_path']
    camera, landmarker, last_ts = create_tracker(model_file)

    try:

        while True:
            tip, frame, last_ts = get_index_tip(camera, landmarker, last_ts)

            if frame is None:
                break

            if tip is not None:
                cv2.circle(frame, tip, from_json['blade']['radius'], from_json['blade']['color'], -1)

            cv2.imshow("Index Tip Tracker Test (Press Q to quit)", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        close_tracker(camera, landmarker)
        cv2.destroyAllWindows()