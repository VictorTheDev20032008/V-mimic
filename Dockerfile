# V-Mimic Studio v7.0 — Sovereign Physical AI Web Studio Container (VNPT Cloud / On-Premise Ready)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MUJOCO_GL=osmesa

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libosmesa6-dev libglib2.0-0 libsm6 libxext6 libxrender1 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY src/requirements.txt /app/src/requirements.txt
RUN pip install --no-cache-dir -r /app/src/requirements.txt

COPY assets/ /app/assets/
COPY src/ /app/src/
COPY outputs/ /app/outputs/
COPY .env.example /app/.env.example

EXPOSE 8000
CMD ["uvicorn", "src.studio_server:app", "--host", "0.0.0.0", "--port", "8000"]
