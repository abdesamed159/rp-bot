FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Africa/Algiers

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# rpbot.db يُنشأ تلقائيًا عند أول تشغيل، ولا حاجة لحذفه إن وُجد
CMD ["python", "-u", "main.py"]
