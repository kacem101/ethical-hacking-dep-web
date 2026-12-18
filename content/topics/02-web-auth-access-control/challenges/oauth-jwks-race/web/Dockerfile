FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir PyJWT==2.10.1 cryptography==44.0.1 && adduser --disabled-password --gecos "" --uid 1000 ehuser
WORKDIR /app
COPY app.py /app/app.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8080
CMD ["python3", "-B", "/app/app.py"]
