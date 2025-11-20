# استخدم صورة بايثون رسمية كقاعدة
FROM python:3.10-slim

# تعيين متغيرات البيئة
ENV PYTHONUNBUFFERED 1
ENV PORT 8080

# إنشاء مجلد التطبيق ونسخ الملفات إليه
WORKDIR /app
COPY requirements.txt .

# تثبيت التبعيات (المكتبات)
RUN pip install --no-cache-dir -r requirements.txt

# نسخ باقي ملفات المشروع (مثل app.py)
COPY . .

# تعيين أمر بدء التشغيل باستخدام Gunicorn و Uvicorn
CMD exec gunicorn --bind 0.0.0.0:$PORT app:app -k uvicorn.workers.UvicornWorker -w 4