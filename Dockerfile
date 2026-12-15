# Bot Builder server (low-cost design). Build:  docker build -t botbuilder .
# Run:  docker run -p 8000:8000 --env-file .env -v botbuilder-data:/data botbuilder
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY avatar_engine avatar_engine
COPY botbuilder botbuilder
COPY scripts scripts
COPY web_demo/index.template.html web_demo/avatar.json web_demo/
RUN bash scripts/download_models.sh
ENV BOTBUILDER_DATA=/data TRUST_PROXY=1
VOLUME /data
EXPOSE 8000
# One process: rate limits and the answer allowlist for live voice live in memory.
CMD ["uvicorn", "botbuilder.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
