import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

# Eye landmark indices (dlib 68-point model)
LEFT_EYE_IDX  = [36, 37, 38, 39, 40, 41]
RIGHT_EYE_IDX = [42, 43, 44, 45, 46, 47]
EAR_BLINK_THRESHOLD = 0.25


def detect_faces_haar(frame):
    """Detect faces using Haarcascade (fast, CPU-friendly)."""
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
    )
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
    )
    return faces  # list of (x, y, w, h)


def detect_faces_dnn(frame):
    """Detect faces using OpenCV DNN (more accurate)."""
    try:
        import os
        model_dir = os.path.join(os.path.dirname(__file__), '..', 'models', 'face_detection')
        proto_path = os.path.join(model_dir, 'deploy.prototxt')
        model_path = os.path.join(model_dir, 'res10_300x300_ssd_iter_140000.caffemodel')

        if not (os.path.exists(proto_path) and os.path.exists(model_path)):
            return detect_faces_haar(frame)

        net = cv2.dnn.readNetFromCaffe(proto_path, model_path)
        h, w = frame.shape[:2]
        blob = cv2.dnn.blobFromImage(cv2.resize(frame, (300, 300)), 1.0,
                                     (300, 300), (104.0, 177.0, 123.0))
        net.setInput(blob)
        detections = net.forward()

        faces = []
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            if confidence > 0.7:
                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                x1, y1, x2, y2 = box.astype(int)
                faces.append((x1, y1, x2 - x1, y2 - y1))
        return np.array(faces) if faces else np.array([])
    except Exception as e:
        logger.warning(f"DNN detection failed, falling back to Haar: {e}")
        return detect_faces_haar(frame)


def eye_aspect_ratio(eye_pts):
    """Compute EAR for blink detection."""
    A = np.linalg.norm(np.array(eye_pts[1]) - np.array(eye_pts[5]))
    B = np.linalg.norm(np.array(eye_pts[2]) - np.array(eye_pts[4]))
    C = np.linalg.norm(np.array(eye_pts[0]) - np.array(eye_pts[3]))
    return (A + B) / (2.0 * C) if C > 0 else 0.0


def draw_face_box(frame, x, y, w, h, label='', color=(99, 102, 241), confidence=None):
    """Draw a stylised bounding box with label."""
    # Filled semi-transparent rectangle for label background
    overlay = frame.copy()
    corner_len = min(w, h) // 5

    # Corner-bracket style box
    for pt, dx, dy in [((x, y), 1, 1), ((x+w, y), -1, 1),
                        ((x, y+h), 1, -1), ((x+w, y+h), -1, -1)]:
        cv2.line(frame, pt, (pt[0]+dx*corner_len, pt[1]), color, 3)
        cv2.line(frame, pt, (pt[0], pt[1]+dy*corner_len), color, 3)

    if label:
        conf_str = f"  {confidence:.0f}%" if confidence is not None else ''
        text = f" {label}{conf_str} "
        font = cv2.FONT_HERSHEY_SIMPLEX
        (tw, th), baseline = cv2.getTextSize(text, font, 0.55, 1)
        cv2.rectangle(overlay, (x, y - th - baseline - 8), (x + tw, y), color, -1)
        cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)
        cv2.putText(frame, text, (x, y - baseline - 4), font, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

    return frame
