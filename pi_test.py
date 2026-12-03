#!/usr/bin/env python3
"""اختبار الكاميرا والنموذج: تصنيف كل ثانية مع الثقة وزمن الاستنتاج."""

import argparse
import json
from pathlib import Path

from recognizer import ArtifactRecognizer


def load_config(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()
    cfg = load_config(args.config)

    with ArtifactRecognizer(
        model_path=cfg["model_path"],
        labels_path=cfg["labels_path"],
        confidence_threshold=cfg["confidence_threshold"],
        capture_interval_seconds=cfg.get("capture_interval_seconds", 1.0),
        window_size=1,
        required_votes=1,
        camera_size=(cfg.get("camera_width", 640), cfg.get("camera_height", 480)),
    ) as recognizer:
        print("Camera is running. Press Ctrl+C to stop.")
        try:
            for result in recognizer.stream():
                display_label = result["label"] if result["label"] != "unknown" else "مش متأكد"
                print(
                    f"artifact={display_label} | raw={result['raw_label']} | "
                    f"confidence={result['confidence']:.2%} | inference={result['inference_ms']:.1f} ms"
                )
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
