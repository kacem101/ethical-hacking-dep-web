FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
RUN adduser --disabled-password --gecos "" --uid 1000 ehuser
WORKDIR /app
COPY edge.py /app/edge.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8080
CMD ["python3", "-B", "/app/edge.py"]
