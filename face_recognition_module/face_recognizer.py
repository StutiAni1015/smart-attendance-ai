import numpy as np
import logging
from .face_encoder import extract_encoding, deserialize_encoding

logger = logging.getLogger(__name__)


def recognize_faces(frame_bgr, known_encodings, tolerance=0.5):
    """
    Recognize faces in a frame against a list of known encodings.

    Args:
        frame_bgr:       OpenCV BGR image
        known_encodings: list of dicts {student_id, name, roll_number, encoding_blob}
        tolerance:       match distance threshold (lower = stricter)

    Returns:
        list of dicts {student_id, name, roll_number, confidence, location}
    """
    try:
        import face_recognition

        results = extract_encoding(frame_bgr)
        if not results:
            return []

        known_vectors = []
        known_meta = []
        for row in known_encodings:
            enc = deserialize_encoding(row['encoding_data'])
            if enc is not None:
                known_vectors.append(enc)
                known_meta.append(row)

        if not known_vectors:
            logger.warning("No valid known encodings loaded.")
            return []

        matches_found = []
        for enc, location in results:
            distances = face_recognition.face_distance(known_vectors, enc)
            best_idx = int(np.argmin(distances))
            best_dist = float(distances[best_idx])

            if best_dist <= tolerance:
                confidence = _distance_to_confidence(best_dist, tolerance)
                matches_found.append({
                    'student_id':   known_meta[best_idx]['student_id'],
                    'name':         known_meta[best_idx]['name'],
                    'roll_number':  known_meta[best_idx]['roll_number'],
                    'confidence':   confidence,
                    'distance':     best_dist,
                    'location':     location,   # (top, right, bottom, left)
                })
            else:
                matches_found.append({
                    'student_id': None,
                    'name': 'Unknown',
                    'roll_number': '',
                    'confidence': 0.0,
                    'distance': best_dist,
                    'location': location,
                })

        return matches_found

    except ImportError:
        logger.error("face_recognition library not installed.")
        return []
    except Exception as e:
        logger.error(f"Recognition failed: {e}")
        return []


def _distance_to_confidence(distance, tolerance):
    """
    Convert face distance (0–1) to a human-readable confidence percentage.
    At distance=0 → 100%, at distance=tolerance → ~50%, beyond → drop sharply.
    """
    # Linear interpolation scaled to 50-100 range within tolerance
    if distance <= 0:
        return 100.0
    ratio = distance / tolerance          # 0 → 1 as dist goes 0 → tolerance
    confidence = 100.0 - (ratio * 50.0)  # 100 → 50
    return round(max(0.0, min(100.0, confidence)), 1)


def load_all_encodings(db_query_fn):
    """
    Load all face encodings from the database using the provided query function.
    Returns a list of dicts ready for recognize_faces().
    """
    rows = db_query_fn(
        """
        SELECT fe.student_id, fe.encoding_data,
               s.name, s.roll_number
        FROM face_encodings fe
        JOIN students s ON s.id = fe.student_id
        WHERE s.is_active = TRUE
        """
    )
    return rows if rows else []
