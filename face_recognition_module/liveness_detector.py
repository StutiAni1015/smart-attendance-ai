"""
Liveness Detection Module
Prevents photo-spoofing using Eye Aspect Ratio (EAR) blink detection.
Requires dlib's 68-point facial landmark predictor.
"""
import os
import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

EAR_THRESHOLD   = 0.25   # Below this → eye considered closed
EAR_CONSEC_FRAMES = 2    # Consecutive frames eye must be closed for a blink
REQUIRED_BLINKS = 2      # Number of blinks required for liveness confirmation

LEFT_EYE  = list(range(36, 42))
RIGHT_EYE = list(range(42, 48))


class LivenessDetector:
    def __init__(self):
        self.blink_count   = 0
        self.consec_frames = 0
        self.predictor     = None
        self.detector      = None
        self._init_dlib()

    def _init_dlib(self):
        try:
            import dlib
            self.detector = dlib.get_frontal_face_detector()
            model_path = os.path.join(
                os.path.dirname(__file__), '..', 'models',
                'shape_predictor_68_face_landmarks.dat'
            )
            if os.path.exists(model_path):
                self.predictor = dlib.shape_predictor(model_path)
                logger.info("Liveness detector (dlib) initialised.")
            else:
                logger.warning(
                    "Landmark model not found. Download shape_predictor_68_face_landmarks.dat "
                    "and place it in models/ to enable full liveness detection."
                )
        except ImportError:
            logger.warning("dlib not available; liveness detection disabled.")

    def _eye_aspect_ratio(self, landmarks, eye_indices):
        pts = [(landmarks.part(i).x, landmarks.part(i).y) for i in eye_indices]
        A = np.linalg.norm(np.array(pts[1]) - np.array(pts[5]))
        B = np.linalg.norm(np.array(pts[2]) - np.array(pts[4]))
        C = np.linalg.norm(np.array(pts[0]) - np.array(pts[3]))
        return (A + B) / (2.0 * C) if C > 0 else 0.0

    def check_frame(self, frame_bgr):
        """
        Analyse one frame.
        Returns:
            {
                'is_live': bool,
                'blink_count': int,
                'ear': float,
                'message': str
            }
        """
        if self.predictor is None or self.detector is None:
            # Fallback: pass-through if dlib unavailable
            return {
                'is_live': True,
                'blink_count': REQUIRED_BLINKS,
                'ear': 0.3,
                'message': 'Liveness check bypassed (model unavailable)',
            }

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self.detector(gray, 0)

        if not faces:
            return {
                'is_live': False,
                'blink_count': self.blink_count,
                'ear': 0.0,
                'message': 'No face detected',
            }

        face = faces[0]
        shape = self.predictor(gray, face)

        left_ear  = self._eye_aspect_ratio(shape, LEFT_EYE)
        right_ear = self._eye_aspect_ratio(shape, RIGHT_EYE)
        ear = (left_ear + right_ear) / 2.0

        if ear < EAR_THRESHOLD:
            self.consec_frames += 1
        else:
            if self.consec_frames >= EAR_CONSEC_FRAMES:
                self.blink_count += 1
            self.consec_frames = 0

        is_live = self.blink_count >= REQUIRED_BLINKS
        remaining = max(0, REQUIRED_BLINKS - self.blink_count)
        message = (
            'Liveness confirmed!' if is_live
            else f'Please blink {remaining} more time(s)'
        )

        return {
            'is_live': is_live,
            'blink_count': self.blink_count,
            'ear': round(float(ear), 3),
            'message': message,
        }

    def reset(self):
        self.blink_count   = 0
        self.consec_frames = 0
