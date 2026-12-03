#!/usr/bin/env python3
"""إنشاء SQLite وإضافة أمثلة الآثار ومسارات الصوت."""

import argparse
import sqlite3
from pathlib import Path

ARTIFACTS = [
    (
        "campus_monument",
        "نصب الحرم الجامعي",
        "Campus Monument",
        "هذا هو نصب الحرم الجامعي. استبدل هذا النص بالقصة العربية المعتمدة.",
        "This is the campus monument. Replace this text with the approved English story.",
        "audio/campus_monument_ar.wav",
        "audio/campus_monument_en.wav",
    ),
    (
        "central_library_conference_center",
        "المكتبة المركزية ومركز المؤتمرات",
        "Central Library and Conference Center",
        "هذه هي المكتبة المركزية ومركز المؤتمرات. استبدل هذا النص بالقصة العربية المعتمدة.",
        "This is the Central Library and Conference Center. Replace this text with the approved English story.",
        "audio/central_library_conference_center_ar.wav",
        "audio/central_library_conference_center_en.wav",
    ),
]


def initialize(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS artifacts (
                label TEXT PRIMARY KEY,
                name_ar TEXT NOT NULL,
                name_en TEXT NOT NULL,
                story_ar TEXT NOT NULL,
                story_en TEXT NOT NULL,
                audio_ar TEXT NOT NULL,
                audio_en TEXT NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                qr_url TEXT
            )
            """
        )
        db.executemany(
            """
            INSERT INTO artifacts(label, name_ar, name_en, story_ar, story_en, audio_ar, audio_en)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(label) DO UPDATE SET
                name_ar=excluded.name_ar,
                name_en=excluded.name_en,
                story_ar=excluded.story_ar,
                story_en=excluded.story_en,
                audio_ar=excluded.audio_ar,
                audio_en=excluded.audio_en
            """,
            ARTIFACTS,
        )
        db.commit()
    print(f"Database ready: {db_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="turath.db")
    args = parser.parse_args()
    initialize(args.db)


if __name__ == "__main__":
    main()
