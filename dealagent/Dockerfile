# DispoHype deal agent. Build from the repository root:
#   docker build -f dealagent/Dockerfile -t dealagent .
#   docker run -p 8100:8100 --env-file dealagent/.env -v dealagent-data:/data dealagent
FROM python:3.12-slim
WORKDIR /app
COPY dealagent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dealagent dealagent
ENV DEALAGENT_DATA=/data TRUST_PROXY=1
VOLUME /data
EXPOSE 8100
# One process: rate limits are kept in memory.
CMD ["uvicorn", "dealagent.app:app", "--host", "0.0.0.0", "--port", "8100", "--proxy-headers", "--forwarded-allow-ips", "*"]
