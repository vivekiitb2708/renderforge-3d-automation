FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates python3 python3-venv blender ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 studio \
    && install -d -o studio -g studio -m 700 /home/studio/.renderforge
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-*.txt ./
RUN python3 -m venv /opt/venv && pip install --no-cache-dir -r requirements-portal.txt -r requirements-qa.txt
COPY *.py ./
COPY docs/ docs/
COPY portal/ portal/
COPY tests/ tests/
COPY examples/ examples/
USER studio
CMD ["python","orders.py"]
