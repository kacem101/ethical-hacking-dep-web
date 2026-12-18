FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
RUN adduser --disabled-password --gecos "" --uid 1000 ehuser
WORKDIR /app
COPY server.py /app/server.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 9000
CMD ["python3", "-B", "/app/server.py"]
