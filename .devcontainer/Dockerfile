ARG VARIANT="3.11"
FROM mcr.microsoft.com/devcontainers/python:3-${VARIANT}

USER vscode

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/

RUN echo "[[ -d .venv ]] && source .venv/bin/activate || export PATH=\$PATH" >> /home/vscode/.bashrc
