FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY --from=source requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=source app app
COPY --from=source run_server.py add_admin.py ./
COPY app/entrypoint.sh /entrypoint.sh
RUN chmod 755 /entrypoint.sh && useradd --uid 10001 --no-create-home app
USER app
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "run_server.py"]
