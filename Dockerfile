
FROM python:3.12-slim-bookworm AS base

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libcairo2 git g++ && \
    rm -rf /var/lib/apt/lists/* && \
    useradd --shell /usr/sbin/nologin \
    --create-home -d /opt/modmail modmail

FROM base AS builder

# Install the Modmail bot dependencies
WORKDIR /build/modmail
COPY requirements.txt .

RUN python -m venv /opt/modmail-venv && \
    /opt/modmail-venv/bin/pip install \
    --no-cache-dir -r requirements.txt

# Download the official Modmail Logviewer
RUN git clone --depth 1 \
    https://github.com/modmail-dev/logviewer.git \
    /opt/logviewer

# Install Logviewer dependencies separately
RUN python -m venv /opt/logviewer-venv && \
    /opt/logviewer-venv/bin/pip install \
    --no-cache-dir \
    -r /opt/logviewer/requirements.txt

FROM base

COPY --from=builder /opt/modmail-venv /opt/modmail-venv
COPY --from=builder /opt/logviewer-venv /opt/logviewer-venv
COPY --from=builder /opt/logviewer /opt/logviewer

WORKDIR /opt/modmail
COPY . .

COPY start.sh /opt/start.sh

RUN chmod +x /opt/start.sh && \
    chown -R modmail:modmail \
    /opt/modmail /opt/logviewer \
    /opt/modmail-venv /opt/logviewer-venv \
    /opt/start.sh

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    USING_DOCKER=yes \
    DISABLE_AUTOUPDATES=true \
    HOST=0.0.0.0 \
    LOG_URL_PREFIX=/logs

USER modmail

CMD ["/bin/bash", "/opt/start.sh"]
