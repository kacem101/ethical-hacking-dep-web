FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir jinja2==3.1.6 && adduser -D -u 1000 ehuser
WORKDIR /app
COPY app.py /app/app.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8080
CMD ["python3", "-B", "/app/app.py"]
