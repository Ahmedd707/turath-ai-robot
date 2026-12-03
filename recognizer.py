#!/usr/bin/env python3
"""تحميل نموذج TFLite والتصنيف المستقر من كاميرا Raspberry Pi."""

from __future__ import annotations

import time
from collections import Counter, deque
from pathlib import Path
from typing import Dict, Iterator, Optional

import numpy as np
from PIL import Image
from picamera2 import Picamera2
from tflite_runtime.interpreter import Interpreter


class ArtifactRecognizer:
    def __init__(
        self,
        model_path: str,
        labels_path: str,
        confidence_threshold: float = 0.75,
        capture_interval_seconds: float = 1.0,
        window_size: int = 5,
        required_votes: int = 3,
        camera_size=(640, 480),
    ) -> None:
        if not 0.0 <= confidence_threshold <= 1.0:
            raise ValueError("confidence_threshold must be between 0 and 1")
        if not 1 <= required_votes <= window_size:
            raise ValueError("required_votes must be between 1 and window_size")

        self.labels = [x.strip() for x in Path(labels_path).read_text(encoding="utf-8").splitlines() if x.strip()]
        if not self.labels:
            raise ValueError("labels.txt is empty")

        self.threshold = float(confidence_threshold)
        self.interval = max(0.1, float(capture_interval_seconds))
        self.window_size = int(window_size)
        self.required_votes = int(required_votes)
        self.history = deque(maxlen=self.window_size)

        self.interpreter = Interpreter(model_path=str(model_path), num_threads=4)
        self.interpreter.allocate_tensors()
        self.input_info = self.interpreter.get_input_details()[0]
        self.output_info = self.interpreter.get_output_details()[0]
        shape = self.input_info["shape"]
        self.input_height, self.input_width = int(shape[1]), int(shape[2])

        output_classes = int(np.prod(self.output_info["shape"][1:]))
        if output_classes != len(self.labels):
            raise ValueError(f"Model has {output_classes} outputs but labels.txt has {len(self.labels)} labels")

        self.camera = Picamera2()
        config = self.camera.create_preview_configuration(
            main={"size": tuple(camera_size), "format": "RGB888"}
        )
        self.camera.configure(config)
        self.camera.start()
        time.sleep(1.0)

    @staticmethod
    def _quantize(values: np.ndarray, detail: dict) -> np.ndarray:
        dtype = detail["dtype"]
        scale, zero_point = detail.get("quantization", (0.0, 0))
        if dtype in (np.uint8, np.int8):
            if not scale:
                raise ValueError("Invalid quantization scale")
            info = np.iinfo(dtype)
            values = np.round(values / scale + zero_point)
            return np.clip(values, info.min, info.max).astype(dtype)
        return values.astype(dtype)

    @staticmethod
    def _dequantize(values: np.ndarray, detail: dict) -> np.ndarray:
        if detail["dtype"] in (np.uint8, np.int8):
            scale, zero_point = detail.get("quantization", (0.0, 0))
            if scale:
                return (values.astype(np.float32) - zero_point) * scale
        return values.astype(np.float32)

    def _prepare(self, frame: np.ndarray) -> np.ndarray:
        image = Image.fromarray(frame).convert("RGB")
        image = image.resize((self.input_width, self.input_height), Image.Resampling.BILINEAR)
        values = np.asarray(image, dtype=np.float32)[None, ...]
        return self._quantize(values, self.input_info)

    def predict_frame(self, frame: np.ndarray) -> Dict[str, object]:
        tensor = self._prepare(frame)
        started = time.perf_counter()
        self.interpreter.set_tensor(self.input_info["index"], tensor)
        self.interpreter.invoke()
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        scores = self.interpreter.get_tensor(self.output_info["index"])[0]
        scores = self._dequantize(scores, self.output_info).reshape(-1)
        index = int(np.argmax(scores))
        confidence = float(scores[index])
        raw_label = self.labels[index]
        accepted_label = raw_label if confidence >= self.threshold else "unknown"
        return {
            "label": accepted_label,
            "raw_label": raw_label,
            "confidence": confidence,
            "inference_ms": elapsed_ms,
        }

    def update_consensus(self, prediction: Dict[str, object]) -> Dict[str, object]:
        label = str(prediction["label"])
        confidence = float(prediction["confidence"])
        self.history.append((label, confidence))

        valid_labels = [lab for lab, conf in self.history if lab != "unknown" and conf >= self.threshold]
        if len(self.history) < self.window_size or not valid_labels:
            final_label = "unknown"
            votes = 0
        else:
            final_label, votes = Counter(valid_labels).most_common(1)[0]
            if votes < self.required_votes:
                final_label = "unknown"

        result = dict(prediction)
        result["label"] = final_label
        result["votes"] = votes
        result["window_count"] = len(self.history)
        return result

    def recognize_once(self) -> Dict[str, object]:
        frame = self.camera.capture_array("main")
        return self.update_consensus(self.predict_frame(frame))

    def stream(self) -> Iterator[Dict[str, object]]:
        while True:
            started = time.monotonic()
            yield self.recognize_once()
            remaining = self.interval - (time.monotonic() - started)
            if remaining > 0:
                time.sleep(remaining)

    def close(self) -> None:
        if getattr(self, "camera", None) is not None:
            self.camera.stop()
            self.camera.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
