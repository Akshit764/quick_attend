from __future__ import annotations

import base64
import importlib.util
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

import cv2
import dlib
import numpy as np


from app.core.firewall import validate_and_decode_image_base64


def _resolve_models_dir() -> Path:
    """Locate dlib .dat model files without relying on deprecated pkg_resources."""
    spec = importlib.util.find_spec("face_recognition_models")
    if spec and spec.origin:
        candidate = Path(spec.origin).resolve().parent / "models"
        if candidate.exists():
            return candidate

    local_ml = Path(__file__).resolve().parents[3] / "ml_models"
    if local_ml.exists():
        return local_ml

    raise RuntimeError(
        "Face recognition model files not found. Ensure face_recognition_models is installed or models are in ml_models/."
    )


@dataclass
class DetectedFaceResult:
    box: tuple[int, int, int, int]  # (top, right, bottom, left) in original image coords
    quality_score: float
    issues: list[str]
    embedding: np.ndarray
    landmarks: np.ndarray  # shape (68, 2)
    ear: float  # Eye Aspect Ratio


@dataclass
class LivenessResult:
    is_live: bool
    liveness_score: float
    texture_score: float
    color_score: float
    motion_score: float
    blink_or_micro_movement: bool
    reason: str


@dataclass
class FrameAnalysisResult:
    face_count: int
    faces: list[DetectedFaceResult] = field(default_factory=list)
    image_width: int = 0
    image_height: int = 0
    error: Optional[str] = None


class FaceEngine:
    """
    Production face detection, 128-D ResNet embedding extraction,
    and multi-signal anti-spoofing liveness engine using OpenCV + dlib.
    """

    def __init__(self) -> None:
        models_dir = _resolve_models_dir()
        predictor_path = models_dir / "shape_predictor_68_face_landmarks.dat"
        resnet_path = models_dir / "dlib_face_recognition_resnet_model_v1.dat"

        if not predictor_path.exists() or not resnet_path.exists():
            raise RuntimeError(f"Missing required dlib model files in {models_dir}")

        self.detector = dlib.get_frontal_face_detector()
        self.shape_predictor = dlib.shape_predictor(str(predictor_path))
        self.face_encoder = dlib.face_recognition_model_v1(str(resnet_path))

        haar_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        self.haar_cascade = cv2.CascadeClassifier(str(haar_path)) if haar_path.exists() else None
        self.model_name = "dlib_resnet_v1_128d"

    @staticmethod
    def decode_image(image_input: str | bytes) -> np.ndarray:
        """Validate via File Firewall and decode base64 string or raw bytes into BGR numpy image."""
        raw_bytes = validate_and_decode_image_base64(image_input)
        arr = np.frombuffer(raw_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            raise ValueError("Unable to decode image bytes; unsupported or corrupt image format")
        return bgr

    @staticmethod
    def _shape_to_np(shape: dlib.full_object_detection) -> np.ndarray:
        coords = np.zeros((68, 2), dtype=np.float32)
        for i in range(68):
            part = shape.part(i)
            coords[i] = (part.x, part.y)
        return coords

    @staticmethod
    def _eye_aspect_ratio(eye_pts: np.ndarray) -> float:
        a = float(np.linalg.norm(eye_pts[1] - eye_pts[5]))
        b = float(np.linalg.norm(eye_pts[2] - eye_pts[4]))
        c = float(np.linalg.norm(eye_pts[0] - eye_pts[3]))
        if c <= 1e-6:
            return 0.0
        return (a + b) / (2.0 * c)

    def _assess_quality(
        self, bgr: np.ndarray, rect: dlib.rectangle, landmarks: np.ndarray
    ) -> tuple[float, list[str]]:
        h, w = bgr.shape[:2]
        top = max(0, rect.top())
        left = max(0, rect.left())
        bottom = min(h, rect.bottom())
        right = min(w, rect.right())

        face_w = max(1, right - left)
        face_h = max(1, bottom - top)
        roi = bgr[top:bottom, left:right]

        issues: list[str] = []
        if face_w < 64 or face_h < 64:
            issues.append("Face is too small/far from camera")

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if sharpness < 35.0:
            issues.append("Image is blurry; hold steady")

        brightness = float(np.mean(gray))
        contrast = float(np.std(gray))
        if brightness < 45.0:
            issues.append("Lighting is too dark")
        elif brightness > 225.0:
            issues.append("Lighting is overexposed")
        if contrast < 18.0:
            issues.append("Low facial contrast")

        # Check facial geometry symmetry (nose tip index 30 vs eyes outer corners 36, 45)
        left_eye_center = np.mean(landmarks[36:42], axis=0)
        right_eye_center = np.mean(landmarks[42:48], axis=0)
        eye_dist = float(np.linalg.norm(right_eye_center - left_eye_center))
        if eye_dist < 16.0:
            issues.append("Insufficient facial landmark resolution")

        size_score = min(1.0, min(face_w / 140.0, face_h / 140.0))
        sharp_score = min(1.0, sharpness / 140.0)
        bright_score = 1.0 - min(1.0, abs(brightness - 130.0) / 115.0)
        contrast_score = min(1.0, contrast / 45.0)

        quality = float(
            np.clip(
                0.30 * size_score + 0.30 * sharp_score + 0.25 * bright_score + 0.15 * contrast_score,
                0.0,
                1.0,
            )
        )
        return round(quality, 4), issues

    def analyze_image(
        self, image_input: str | bytes | np.ndarray, num_jitters: int = 1
    ) -> FrameAnalysisResult:
        bgr = image_input if isinstance(image_input, np.ndarray) else self.decode_image(image_input)
        orig_h, orig_w = bgr.shape[:2]

        # Downscale large webcam frames for predictable latency while tracking scale factor
        scale = 1.0
        work_bgr = bgr
        if orig_w > 960:
            scale = 960.0 / orig_w
            work_bgr = cv2.resize(bgr, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

        rgb = cv2.cvtColor(work_bgr, cv2.COLOR_BGR2RGB)
        rects = list(self.detector(rgb, 1))

        # Fallback to OpenCV Haar cascade if HOG misses slightly tilted/low-contrast faces
        if not rects and self.haar_cascade is not None:
            gray = cv2.cvtColor(work_bgr, cv2.COLOR_BGR2GRAY)
            haar_boxes = self.haar_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
            )
            for (x, y, fw, fh) in haar_boxes:
                rects.append(dlib.rectangle(int(x), int(y), int(x + fw), int(y + fh)))

        faces: list[DetectedFaceResult] = []
        for rect in rects:
            shape = self.shape_predictor(rgb, rect)
            landmarks_work = self._shape_to_np(shape)
            descriptor = np.asarray(
                self.face_encoder.compute_face_descriptor(rgb, shape, num_jitters),
                dtype=np.float32,
            )
            norm = float(np.linalg.norm(descriptor))
            if norm > 0:
                descriptor = descriptor / norm

            left_ear = self._eye_aspect_ratio(landmarks_work[36:42])
            right_ear = self._eye_aspect_ratio(landmarks_work[42:48])
            avg_ear = round((left_ear + right_ear) / 2.0, 4)

            quality, issues = self._assess_quality(work_bgr, rect, landmarks_work)

            inv_scale = 1.0 / scale
            top = max(0, int(round(rect.top() * inv_scale)))
            right = min(orig_w, int(round(rect.right() * inv_scale)))
            bottom = min(orig_h, int(round(rect.bottom() * inv_scale)))
            left = max(0, int(round(rect.left() * inv_scale)))
            landmarks_orig = landmarks_work * inv_scale

            faces.append(
                DetectedFaceResult(
                    box=(top, right, bottom, left),
                    quality_score=quality,
                    issues=issues,
                    embedding=descriptor,
                    landmarks=landmarks_orig,
                    ear=avg_ear,
                )
            )

        return FrameAnalysisResult(
            face_count=len(faces),
            faces=faces,
            image_width=orig_w,
            image_height=orig_h,
        )

    @staticmethod
    def compute_similarity(emb_a: np.ndarray, emb_b: np.ndarray) -> tuple[float, float]:
        """
        Compute calibrated confidence score [0, 1] and Euclidean distance between two 128-D embeddings.
        Calibrated sigmoid maps dlib distance:
          d=0.25 -> ~0.95 | d=0.38 -> ~0.83 | d=0.50 -> ~0.60 | d=0.65 -> ~0.25
        """
        a = np.asarray(emb_a, dtype=np.float32).flatten()
        b = np.asarray(emb_b, dtype=np.float32).flatten()
        distance = float(np.linalg.norm(a - b))
        confidence = float(1.0 / (1.0 + math.exp(10.0 * (distance - 0.54))))
        return round(confidence, 4), round(distance, 4)

    def check_liveness(
        self,
        frames_input: Sequence[str | bytes],
        min_score: float = 0.52,
    ) -> LivenessResult:
        """
        Multi-signal anti-spoofing liveness check:
          1) Texture & FFT high-frequency analysis (detects blurry prints / screen Moiré glare)
          2) YCrCb/HSV skin chrominance diversity (detects washed-out screens or monochrome prints)
          3) Temporal micro-motion & Eye Aspect Ratio delta across frames (rejects static photo spoofs)
        """
        if not frames_input:
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                texture_score=0.0,
                color_score=0.0,
                motion_score=0.0,
                blink_or_micro_movement=False,
                reason="No frames provided for liveness verification",
            )

        decoded_frames: list[np.ndarray] = [self.decode_image(f) for f in frames_input]
        primary_bgr = decoded_frames[-1]
        analysis = self.analyze_image(primary_bgr, num_jitters=0)
        if analysis.face_count == 0:
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                texture_score=0.0,
                color_score=0.0,
                motion_score=0.0,
                blink_or_micro_movement=False,
                reason="No face detected during liveness check",
            )

        face = analysis.faces[0]
        top, right, bottom, left = face.box
        roi = primary_bgr[max(0, top):max(1, bottom), max(0, left):max(1, right)]
        if roi.size == 0:
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                texture_score=0.0,
                color_score=0.0,
                motion_score=0.0,
                blink_or_micro_movement=False,
                reason="Invalid face region",
            )

        gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        lap_var = float(cv2.Laplacian(gray_roi, cv2.CV_64F).var())

        # FFT high-frequency energy ratio
        resized_gray = cv2.resize(gray_roi, (128, 128)).astype(np.float32)
        fshift = np.fft.fftshift(np.fft.fft2(resized_gray))
        magnitude = np.log1p(np.abs(fshift))
        center = 64
        mask = np.ones((128, 128), dtype=np.float32)
        mask[center - 14:center + 14, center - 14:center + 14] = 0.0
        high_freq_ratio = float(np.sum(magnitude * mask) / (np.sum(magnitude) + 1e-6))

        # Penalize overly smooth (printed/blurred) or extreme Moire periodic spikes
        sharp_norm = min(1.0, lap_var / 90.0)
        freq_norm = 1.0 - min(1.0, abs(high_freq_ratio - 0.86) / 0.25)
        texture_score = float(np.clip(0.65 * sharp_norm + 0.35 * freq_norm, 0.0, 1.0))

        # Color diversity in YCrCb & HSV
        ycrcb = cv2.cvtColor(roi, cv2.COLOR_BGR2YCrCb)
        cr_std = float(np.std(ycrcb[:, :, 1]))
        cb_std = float(np.std(ycrcb[:, :, 2]))
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        sat_mean = float(np.mean(hsv[:, :, 1]))
        chroma_score = min(1.0, (cr_std + cb_std) / 24.0)
        sat_score = min(1.0, sat_mean / 55.0) if sat_mean < 190 else 0.45
        color_score = float(np.clip(0.65 * chroma_score + 0.35 * sat_score, 0.0, 1.0))

        # Temporal motion / EAR change across multiple frames
        motion_score = 0.55  # neutral baseline if single-frame fallback is used
        blink_or_micro = False
        if len(decoded_frames) >= 2:
            ears: list[float] = []
            centers: list[np.ndarray] = []
            pixel_diffs: list[float] = []
            prev_gray: Optional[np.ndarray] = None

            for frm in decoded_frames:
                g = cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (160, 120))
                if prev_gray is not None:
                    diff = float(np.mean(cv2.absdiff(g, prev_gray)))
                    pixel_diffs.append(diff)
                prev_gray = g

                res = self.analyze_image(frm, num_jitters=0)
                if res.face_count > 0:
                    ears.append(res.faces[0].ear)
                    centers.append(np.mean(res.faces[0].landmarks, axis=0))

            avg_pixel_diff = float(np.mean(pixel_diffs)) if pixel_diffs else 0.0
            ear_range = float(max(ears) - min(ears)) if len(ears) >= 2 else 0.0
            pose_shift = (
                float(np.max([np.linalg.norm(c - centers[0]) for c in centers]))
                if len(centers) >= 2
                else 0.0
            )

            # Completely identical frames (pixel_diff < 0.35) indicate a static image / replay spoof
            if avg_pixel_diff < 0.35 and ear_range < 0.005 and pose_shift < 0.4:
                motion_score = 0.08
                blink_or_micro = False
            else:
                blink_or_micro = ear_range >= 0.015 or pose_shift >= 1.2 or avg_pixel_diff >= 1.2
                motion_score = float(
                    np.clip(
                        0.45 * min(1.0, avg_pixel_diff / 4.0)
                        + 0.30 * min(1.0, ear_range / 0.04)
                        + 0.25 * min(1.0, pose_shift / 4.0),
                        0.0,
                        1.0,
                    )
                )

        if len(decoded_frames) >= 2:
            liveness_score = float(
                np.clip(0.35 * texture_score + 0.25 * color_score + 0.40 * motion_score, 0.0, 1.0)
            )
            if motion_score < 0.2:
                return LivenessResult(
                    is_live=False,
                    liveness_score=round(liveness_score, 4),
                    texture_score=round(texture_score, 4),
                    color_score=round(color_score, 4),
                    motion_score=round(motion_score, 4),
                    blink_or_micro_movement=False,
                    reason="Static image or replay attack suspected (no natural facial micro-movement detected)",
                )
        else:
            liveness_score = float(np.clip(0.55 * texture_score + 0.45 * color_score, 0.0, 1.0))

        is_live = liveness_score >= min_score
        reason = (
            "Liveness verified"
            if is_live
            else f"Liveness score {liveness_score:.2f} below threshold {min_score:.2f}; move slightly or improve lighting"
        )
        return LivenessResult(
            is_live=is_live,
            liveness_score=round(liveness_score, 4),
            texture_score=round(texture_score, 4),
            color_score=round(color_score, 4),
            motion_score=round(motion_score, 4),
            blink_or_micro_movement=blink_or_micro,
            reason=reason,
        )


_engine_instance: Optional[FaceEngine] = None


def get_face_engine() -> FaceEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = FaceEngine()
    return _engine_instance
