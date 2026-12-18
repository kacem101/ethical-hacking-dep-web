FROM python:3.12-alpine
RUN adduser -D -u 1000 ehuser
WORKDIR /app
RUN mkdir -p /app/keys && echo -n "member-default-key" > /app/keys/default.key
COPY app.py /app/app.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8080
CMD ["python3", "/app/app.py"]
