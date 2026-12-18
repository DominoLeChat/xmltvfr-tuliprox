FROM python:3.13-alpine

LABEL org.opencontainers.image.title="xmltvfr-tuliprox" \
      org.opencontainers.image.description="Guide xmltvfr.fr préfixé pour Tuliprox, sans doublons avec le guide du fournisseur"

WORKDIR /app
COPY xmltvfr_tuliprox.py iptvorg.py iptvorg.txt channels.txt ./
RUN adduser -D -H -u 1000 app && mkdir -p /data && chown app /data

USER app
ENV XMLTVFR_DATA=/data \
    PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=1m --timeout=5s --start-period=5m --retries=3 \
    CMD wget -qO /dev/null http://127.0.0.1:8080/health || exit 1

CMD ["python3", "/app/xmltvfr_tuliprox.py"]
