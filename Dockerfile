
FROM python:3.11-slim-bookworm AS base

RUN apt-get update && \
    apt-get install --no-install-recommends -y libcairo2 && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* && \
    useradd --shell /usr/sbin/nologin --create-home -d /opt/modmail modmail

# -------------------------
# Modmail dependencies
# -------------------------
FROM base AS modmail-builder

COPY requirements.txt .

RUN pip install --root-user-action=ignore --no-cache-dir --upgrade pip wheel && \
    python -m venv /opt/modmail/.venv && \
    /opt/modmail/.venv/bin/pip install --no-cache-dir --upgrade -r requirements.txt

# -------------------------
# Logviewer dependencies
# -------------------------
FROM python:3.11-slim-bookworm AS logviewer-builder

RUN apt-get update && \
    apt-get install --no-install-recommends -y git && \
    git clone --depth 1 https://github.com/modmail-dev/logviewer.git /opt/logviewer && \
    python -m venv /opt/logviewer/.venv && \
    /opt/logviewer/.venv/bin/pip install --no-cache-dir -r /opt/logviewer/requirements.txt

# -------------------------
# Final image
# -------------------------
FROM base

COPY --from=modmail-builder --chown=modmail:modmail /opt/modmail/.venv /opt/modmail/.venv

COPY --from=logviewer-builder --chown=modmail:modmail /opt/logviewer /opt/logviewer

WORKDIR /opt/modmail
USER modmail:modmail

COPY --chown=modmail:modmail . .

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/modmail/.venv/bin:$PATH \
    USING_DOCKER=yes

CMD ["bash", "/opt/modmail/start.sh"]
