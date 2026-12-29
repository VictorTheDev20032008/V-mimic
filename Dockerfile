# V-Mimic Studio v7.2 — Sovereign Physical AI Web Studio Container
# Tương thích Render.com Free (render.yaml · VMIMIC_CLOUD_LITE=1), Google Colab, Railway & VNPT Cloud!
FROM python:3.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    MUJOCO_GL=osmesa \
    PYOPENGL_PLATFORM=osmesa

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libosmesa6-dev \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    fonts-dejavu-core \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Tạo user non-root UID 1000 bắt buộc theo chuẩn bảo mật Hugging Face Spaces
RUN useradd -m -u 1000 user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

WORKDIR /home/user/app

COPY --chown=user:user src/requirements.txt /home/user/app/src/requirements.txt
COPY --chown=user:user src/requirements-v10-cpu.txt /home/user/app/src/requirements-v10-cpu.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /home/user/app/src/requirements-v10-cpu.txt

COPY --chown=user:user assets/ /home/user/app/assets/
COPY --chown=user:user src/ /home/user/app/src/
COPY --chown=user:user outputs/ /home/user/app/outputs/
COPY --chown=user:user .env.example /home/user/app/.env.example

RUN mkdir -p /home/user/app/outputs/studio_run /home/user/app/outputs/simulation_library && \
    chown -R user:user /home/user/app

USER user

EXPOSE 7860
CMD ["sh", "-c", "uvicorn src.studio_server:app --host 0.0.0.0 --port ${PORT:-7860}"]
