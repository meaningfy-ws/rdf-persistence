# The image of a trial. `trial.py prepare` builds it from a folder that holds only the release's
# wheel (wheel/) and its built pages (site/): nothing of the trial folder can end in the image.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Copied out of root's home, so that the ordinary user can run it and cannot change it. Nor read it:
# the system then also keeps the environment of its process, which holds the login, from that user.
RUN curl -fsSL https://claude.ai/install.sh | bash -s 2.1.358 \
    && install -m 711 "$(readlink -f /root/.local/bin/claude)" /usr/local/bin/claude \
    && rm -rf /root/.local /root/.claude /root/.claude.json /root/.cache

# The `generate` extra, because a trial runs `rp-generate` and cannot install it later.
COPY wheel/ /tmp/wheel/
RUN pip install --no-cache-dir uv \
    && uv venv /opt/venv \
    && uv pip install --no-cache --compile-bytecode --python /opt/venv/bin/python \
        "$(echo /tmp/wheel/*.whl)[generate]" uvicorn \
    && rm -rf /tmp/wheel

COPY site/ /docs/

RUN useradd --create-home agent && install -d -o agent -g agent /work

ENV PATH=/opt/venv/bin:$PATH \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_OFFLINE=1 \
    UV_NO_SYNC=1 \
    DISABLE_AUTOUPDATER=1
USER agent
WORKDIR /work
