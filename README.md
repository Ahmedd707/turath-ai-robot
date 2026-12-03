# Turath Raspberry Pi Runtime

تشغيل نموذج تصنيف آثار على Raspberry Pi 4 باستخدام `tflite-runtime` وPicamera2. النموذج الحالي يتوقع الكلاسين `campus_monument` و`central_library_conference_center`، والحد الافتراضي للثقة هو `0.75`.

## هيكل المشروع

ضع `model.tflite` بجوار ملفات Python، وضع ملفات WAV داخل `audio/`:

```text
model.tflite
labels.txt
config.json
pi_test.py
recognizer.py
init_db.py
main.py
audio/
  campus_monument_ar.wav
  campus_monument_en.wav
  central_library_conference_center_ar.wav
  central_library_conference_center_en.wav
  not_sure_ar.wav
  not_sure_en.wav
```

## التركيب على Raspberry Pi OS

```bash
sudo apt update
sudo apt install -y python3-pip python3-picamera2 python3-pil python3-numpy alsa-utils
python3 -m pip install --user tflite-runtime
```

لو اخترت `"audio_backend": "pygame"` داخل `config.json`:

```bash
sudo apt install -y python3-pygame
```

## الإعداد

انسخ `model.tflite` وملفات الصوت إلى أماكنها، ثم أنشئ قاعدة البيانات:

```bash
cd turath_pi_runtime
python3 init_db.py
```

عدّل `config.json` عند الحاجة. القيمة الحالية لـ`confidence_threshold` هي `0.75` بناءً على نتيجة النموذج الحالية.

## اختبار الأجزاء

اختبار الصوت:

```bash
aplay audio/not_sure_ar.wav
```

اختبار الكاميرا والنموذج كل ثانية بدون تصويت 3 من 5:

```bash
python3 pi_test.py
```

اختبار قاعدة البيانات:

```bash
sqlite3 turath.db "SELECT label, name_ar, name_en FROM artifacts;"
```

التشغيل النهائي بالعربية:

```bash
python3 main.py --language ar
```

التشغيل النهائي بالإنجليزية:

```bash
python3 main.py --language en
```

أوقف التشغيل باستخدام `Ctrl+C`.

## ملاحظات

- `main.py` يعتمد النتيجة عندما تتفق 3 نتائج على الأقل من آخر 5 إطارات، بشرط تجاوز حد الثقة، وإلا يعيد `unknown`.
- مشغل الصوت لا يبدأ ملفًا جديدًا أثناء تشغيل ملف حالي.
- حدّث نصوص `story_ar` و`story_en` داخل `init_db.py` بالنصوص المعتمدة، ثم أعد تشغيله لتحديث السجلات.
- لم يتم اختبار هذه الحزمة فعليًا على Raspberry Pi في هذه البيئة.
