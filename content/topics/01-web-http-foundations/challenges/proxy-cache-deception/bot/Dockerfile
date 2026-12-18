FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1
RUN adduser -D -u 1000 ehuser
WORKDIR /app
COPY bot.py /app/bot.py
RUN chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 9000
CMD ["python3", "-B", "/app/bot.py"]
