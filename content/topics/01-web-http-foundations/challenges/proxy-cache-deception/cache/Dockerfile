FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1
RUN adduser -D -u 1000 ehuser
WORKDIR /app
COPY proxy.py /app/proxy.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8080
CMD ["python3", "-B", "/app/proxy.py"]
