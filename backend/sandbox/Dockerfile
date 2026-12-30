# Minimal, dependency-pinned image for executing generated tests.
# Build once:   docker build -t ai-agile-sandbox:latest backend/sandbox
#
# The container is run with no network, a read-only root FS, dropped
# capabilities and a non-root user (see app/sandbox.py::_docker_cmd), so this
# image only needs Python + pytest baked in.
FROM python:3.12-slim

RUN pip install --no-cache-dir "pytest>=8.0"

# 'nobody' (uid 65534) is used at run time via --user; nothing to do here but
# make the default workdir predictable.
WORKDIR /work

# No ENTRYPOINT: the run command passes the full pytest invocation explicitly.
