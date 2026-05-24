import pickle
import numpy as np
import logging
import cv2

logger = logging.getLogger(__name__)


def extract_encoding(frame_bgr, model='hog'):
    """
    Extract face encodings from a BGR frame.
    Returns list of (encoding, face_location) tuples.
    """
    try:
        import face_recognition
        # face_recognition expects RGB
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        # Resize for speed while maintaining quality
        scale = 0.5
        small = cv2.resize(rgb, (0, 0), fx=scale, fy=scale)
        locations = face_recognition.face_locations(small, model=model)
        encodings = face_recognition.face_encodings(small, locations)
        # Scale locations back
        scaled = [(int(t/scale), int(r/scale), int(b/scale), int(l/scale))
                  for (t, r, b, l) in locations]
        return list(zip(encodings, scaled))
    except ImportError:
        logger.warning("face_recognition not installed; using placeholder encoding.")
        return []
    except Exception as e:
        logger.error(f"Encoding extraction failed: {e}")
        return []


def serialize_encoding(encoding):
    """Pickle a numpy encoding to bytes for MySQL BLOB storage."""
    return pickle.dumps(encoding, protocol=pickle.HIGHEST_PROTOCOL)


def deserialize_encoding(blob):
    """Unpickle an encoding from MySQL BLOB bytes."""
    try:
        enc = pickle.loads(blob)
        if isinstance(enc, np.ndarray):
            return enc
        return np.array(enc)
    except Exception as e:
        logger.error(f"Failed to deserialize encoding: {e}")
        return None


def average_encodings(encoding_list):
    """Average multiple encodings to produce a robust single encoding."""
    if not encoding_list:
        return None
    arr = np.array(encoding_list)
    return np.mean(arr, axis=0)


def encoding_quality_score(encoding_list):
    """Return a 0-1 quality score based on encoding consistency."""
    if len(encoding_list) < 2:
        return 0.5
    arr = np.array(encoding_list)
    std = np.mean(np.std(arr, axis=0))
    # Low std = consistent = higher quality
    score = max(0.0, 1.0 - std * 10)
    return round(float(score), 3)


def process_registration_frames(frames_bgr, min_samples=5):
    """
    Process a list of BGR frames for registration.
    Returns (average_encoding, sample_count, quality_score) or None on failure.
    """
    encodings = []
    for frame in frames_bgr:
        results = extract_encoding(frame)
        if results:
            enc, _ = results[0]  # Take the first detected face
            encodings.append(enc)
    if len(encodings) < min_samples:
        return None, len(encodings), 0.0
    quality = encoding_quality_score(encodings)
    avg = average_encodings(encodings)
    return avg, len(encodings), quality
