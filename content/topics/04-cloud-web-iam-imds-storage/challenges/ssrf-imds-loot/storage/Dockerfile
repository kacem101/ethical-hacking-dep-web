FROM python:3.12-alpine
RUN adduser -D -u 1000 ehuser
WORKDIR /app
COPY server.py /app/server.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 9000
CMD ["python3", "/app/server.py"]
