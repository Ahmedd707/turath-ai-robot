#!/usr/bin/env python3
"""التشغيل النهائي: تعرف مستقر، قراءة SQLite، وتشغيل الصوت بدون تداخل."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import time
from pathlib import Path
from typing import Optional

from recognizer import ArtifactRecognizer


class AudioPlayer:
    def __init__(self, backend: str = "aplay") -> None:
        self.backend = backend
        self.process: Optional[subprocess.Popen] = None
        self._pygame = None
        if backend == "pygame":
            import pygame
            pygame.mixer.init()
            self._pygame = pygame

    def is_busy(self) -> bool:
        if self.backend == "pygame":
            return bool(self._pygame.mixer.music.get_busy())
        return self.process is not None and self.process.poll() is None

    def play(self, audio_path: str) -> bool:
        path = Path(audio_path)
        if self.is_busy():
            return False
        if not path.is_file():
            print(f"Audio file not found: {path}")
            return False
        if self.backend == "pygame":
            self._pygame.mixer.music.load(str(path))
            self._pygame.mixer.music.play()
        else:
            self.process = subprocess.Popen(
                ["aplay", "-q", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return True

    def stop(self) -> None:
        if self.backend == "pygame":
            self._pygame.mixer.music.stop()
        elif self.process is not None and self.process.poll() is None:
            self.process.terminate()


def fetch_artifact(db_path: str, label: str):
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        return db.execute("SELECT * FROM artifacts WHERE label = ?", (label,)).fetchone()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--language", choices=("ar", "en"))
    args = parser.parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    language = args.language or cfg.get("language", "ar")
    unknown_audio = str(Path(cfg.get("audio_dir", "audio")) / f"not_sure_{language}.wav")
    audio_cooldown = float(cfg.get("audio_cooldown_seconds", 4.0))
    repeat_delay = float(cfg.get("repeat_same_artifact_seconds", 20.0))
    player = AudioPlayer(cfg.get("audio_backend", "aplay"))
    last_played_label = None
    last_played_at = 0.0

    with ArtifactRecognizer(
        model_path=cfg["model_path"],
        labels_path=cfg["labels_path"],
        confidence_threshold=cfg["confidence_threshold"],
        capture_interval_seconds=cfg.get("capture_interval_seconds", 1.0),
        window_size=cfg.get("window_size", 5),
        required_votes=cfg.get("required_votes", 3),
        camera_size=(cfg.get("camera_width", 640), cfg.get("camera_height", 480)),
    ) as recognizer:
        print(f"Turath is running in language={language}. Press Ctrl+C to stop.")
        try:
            for result in recognizer.stream():
                label = result["label"]
                now = time.monotonic()
                print(
                    f"label={label} confidence={result['confidence']:.2%} "
                    f"votes={result['votes']}/{result['window_count']} "
                    f"inference={result['inference_ms']:.1f}ms"
                )
                if player.is_busy() or now - last_played_at < audio_cooldown:
                    continue
                if label == last_played_label and now - last_played_at < repeat_delay:
                    continue

                if label == "unknown":
                    audio_path = unknown_audio
                else:
                    artifact = fetch_artifact(cfg["database_path"], label)
                    if artifact is None:
                        print(f"Artifact missing from database: {label}")
                        audio_path = unknown_audio
                        label = "unknown"
                    else:
                        name = artifact[f"name_{language}"]
                        audio_path = artifact[f"audio_{language}"]
                        print(f"Recognized: {name}")

                if player.play(audio_path):
                    last_played_label = label
                    last_played_at = now
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            player.stop()


if __name__ == "__main__":
    main()
