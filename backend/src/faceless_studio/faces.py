"""No recognisable people in the foreground.

A real person's image needs their consent for a monetised video (in Italy: Civil Code
art. 10, copyright law art. 96-97; a Creative Commons licence only covers the
photographer's copyright). Pictures are therefore checked twice:

- a face detector (OpenCV YuNet, MIT, ~0.3 MB): rejected when a face would appear at least
  ``max_face_px`` pixels tall in the 1080x1920 video, counting the deepest close-up zoom;
- a person detector (NanoDet-Plus from OpenCV Zoo, Apache-2.0, ~3.8 MB, COCO "person"), which
  also finds people in profile, with masks or from behind: rejected when a person's body
  would fill at least ``max_person_frac`` of the screen height in the close-up.

Small figures in a crowd or in the distance pass.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import urllib.request
from pathlib import Path

from .util import FacelessError, atomic_write_bytes, atomic_write_text

log = logging.getLogger("faceless")

MODEL_NAME = "face_detection_yunet_2023mar.onnx"
MODEL_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
             + MODEL_NAME)
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
PERSON_MODEL = "object_detection_nanodet_2022nov.onnx"
PERSON_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/object_detection_nanodet/"
              + PERSON_MODEL)
PERSON_SHA256 = "4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186"
PERSON_SCORE = 0.45
DETECT_SIZE = 1280  # pictures are checked at most this big (faces that matter stay large)
SCORE = 0.75
CLOSEUP_ZOOM = 1.35  # deepest close-up zoom the renderer uses (remotion.motion)

_lock = threading.Lock()
_detector = None
_person_net = None


def _model(models_dir: Path, sub: str, name: str, url: str, sha: str) -> Path:
    """A detector model, downloaded once (checksum verified) if missing."""
    p = models_dir / sub / name
    if p.is_file():
        return p
    req = urllib.request.Request(url, headers={"User-Agent": "FacelessStudio/0.1"})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 (fixed URL)
            data = r.read(20_000_000)
    except OSError as e:
        raise FacelessError(f"{name} download failed: {e}") from e
    if hashlib.sha256(data).hexdigest() != sha:
        raise FacelessError(f"{name} checksum mismatch; not used")
    atomic_write_bytes(p, data)
    return p


def model_path(models_dir: Path) -> Path:
    return _model(models_dir, "face", MODEL_NAME, MODEL_URL, MODEL_SHA256)


def person_model_path(models_dir: Path) -> Path:
    return _model(models_dir, "person", PERSON_MODEL, PERSON_URL, PERSON_SHA256)


def detect_people(path: Path, models_dir: Path) -> tuple[int, int, list[tuple[float, float]]]:
    """(width, height, [(person box height px, score), ...]) with NanoDet-Plus (416x416,
    letterboxed; decoding as in OpenCV Zoo's nanodet.py)."""
    global _person_net
    import cv2
    import numpy as np
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FacelessError(f"cannot read picture {path.name}")
    h, w = img.shape[:2]
    size, reg_max = 416, 7
    k = size / max(w, h)
    nw, nh = max(1, round(w * k)), max(1, round(h * k))
    top, left = (size - nh) // 2, (size - nw) // 2
    box = np.zeros((size, size, 3), np.uint8)
    box[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(box, cv2.COLOR_BGR2RGB).astype(np.float32)
    mean = np.array([103.53, 116.28, 123.675], np.float32)
    std = np.array([57.375, 57.12, 58.395], np.float32)
    blob = cv2.dnn.blobFromImage((rgb - mean) / std)
    with _lock:
        if _person_net is None:
            _person_net = cv2.dnn.readNet(str(person_model_path(models_dir)))
        _person_net.setInput(blob)
        outs = _person_net.forward(_person_net.getUnconnectedOutLayersNames())
    boxes, scores = [], []
    project = np.arange(reg_max + 1)
    # outputs come as class scores (…, 80) and box distributions (…, 32) per feature level;
    # pair them by level size (largest grid = stride 8), whatever order OpenCV returns them
    cls_out = sorted((o for o in outs if o.shape[-1] == 80), key=lambda o: -o.shape[-2])
    reg_out = sorted((o for o in outs if o.shape[-1] == 4 * (reg_max + 1)),
                     key=lambda o: -o.shape[-2])
    for cls, reg in zip(cls_out, reg_out, strict=True):
        cls = cls.reshape(-1, cls.shape[-1])
        reg = reg.reshape(-1, 4 * (reg_max + 1))
        n = round(cls.shape[0] ** 0.5)
        stride = size // n
        xs, ys = np.meshgrid(np.arange(n) * stride, np.arange(n) * stride)
        cx, cy = xs.flatten() + 0.5 * (stride - 1), ys.flatten() + 0.5 * (stride - 1)
        e = np.exp(reg.reshape(-1, reg_max + 1))
        dist = ((e / e.sum(axis=1, keepdims=True)) @ project).reshape(-1, 4) * stride
        person = cls[:, 0]  # COCO class 0 = person
        keep = person >= PERSON_SCORE
        for x1, y1, x2, y2, sc in zip(cx[keep] - dist[keep, 0], cy[keep] - dist[keep, 1],
                                      cx[keep] + dist[keep, 2], cy[keep] + dist[keep, 3],
                                      person[keep], strict=True):
            boxes.append([float(x1), float(y1), float(x2 - x1), float(y2 - y1)])
            scores.append(float(sc))
    if not boxes:
        return w, h, []
    idx = cv2.dnn.NMSBoxes(boxes, scores, PERSON_SCORE, 0.6)
    found = [(boxes[i][3] / k, scores[i]) for i in np.array(idx).flatten()]
    return w, h, found


def detect(path: Path, models_dir: Path) -> tuple[int, int, list[tuple[float, float]]]:
    """(width, height, [(face height px, score), ...]) of a picture, in its own pixels."""
    global _detector
    import cv2
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FacelessError(f"cannot read picture {path.name}")
    h, w = img.shape[:2]
    k = min(1.0, DETECT_SIZE / max(w, h))
    small = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA) \
        if k < 1 else img
    with _lock:
        if _detector is None:
            _detector = cv2.FaceDetectorYN.create(str(model_path(models_dir)), "", (320, 320),
                                                  SCORE, 0.3, 50)
        _detector.setInputSize((small.shape[1], small.shape[0]))
        _n, found = _detector.detect(small)
    faces = [] if found is None else [(float(f[3]) / k, float(f[14])) for f in found]
    return w, h, faces


def largest_face_on_screen(path: Path, models_dir: Path, W: int = 1080, H: int = 1920,
                           zoom: float = CLOSEUP_ZOOM) -> int:
    """Height in video pixels of the largest face when the picture fills the frame and is
    zoomed to a close-up (0 = no face)."""
    w, h, faces = detect(path, models_dir)
    if not faces:
        return 0
    scale = max(W / w, H / h) * zoom
    return round(max(fh for fh, _s in faces) * scale)


def largest_person_on_screen(path: Path, models_dir: Path, W: int = 1080, H: int = 1920,
                             zoom: float = CLOSEUP_ZOOM) -> float:
    """Share of the screen height filled by the tallest person when the picture fills the
    frame and is zoomed to a close-up (0 = nobody)."""
    w, h, people = detect_people(path, models_dir)
    if not people:
        return 0.0
    scale = max(W / w, H / h) * zoom
    return round(min(1.0, max(ph for ph, _s in people) * scale / H), 3)


class FaceCache:
    """Face and person check results by file hash (a picture is analysed once)."""

    def __init__(self, cache_dir: Path):
        self.file = cache_dir / "faces.json"
        self.data: dict[str, float] = {}
        if self.file.is_file():
            try:
                self.data = json.loads(self.file.read_text(encoding="utf-8"))
            except ValueError:
                self.data = {}

    def face_px(self, path: Path, sha: str, models_dir: Path) -> int:
        if sha not in self.data:
            self.data[sha] = largest_face_on_screen(path, models_dir)
            atomic_write_text(self.file, json.dumps(self.data))
        return int(self.data[sha])

    def person_frac(self, path: Path, sha: str, models_dir: Path) -> float:
        key = f"person:{sha}"
        if key not in self.data:
            self.data[key] = largest_person_on_screen(path, models_dir)
            atomic_write_text(self.file, json.dumps(self.data))
        return float(self.data[key])
