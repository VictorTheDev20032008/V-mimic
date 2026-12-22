# V-Mimic Studio — Sovereign Physical AI Web Studio Container (VNPT Cloud / On-Premise Ready)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MUJOCO_GL=osmesa \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libosmesa6-dev libglib2.0-0 libsm6 libxext6 libxrender1 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY src/requirements.txt /app/src/requirements.txt
RUN pip install --no-cache-dir -r /app/src/requirements.txt

COPY src/ /app/src/
COPY outputs/ /app/outputs/
COPY .env.example /app/.env.example

RUN mkdir -p /tmp

EXPOSE 8501
CMD ["streamlit", "run", "src/app_studio.py", "--server.address=0.0.0.0", "--server.port=8501"]
