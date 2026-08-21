FROM python:3.12-slim

ARG TORCH_VERSION=2.13.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/two_moons

RUN python -m pip install --no-cache-dir \
        --index-url https://download.pytorch.org/whl/cpu \
        "torch==${TORCH_VERSION}" \
    && groupadd --gid 65532 researchgym \
    && useradd --uid 65532 --gid 65532 --no-create-home --shell /usr/sbin/nologin researchgym

WORKDIR /opt/two_moons

COPY tasks/two_moons/workspace/task_api.py ./task_api.py
COPY benchmarks/two_moons/container_entrypoint.py ./container_entrypoint.py
COPY benchmarks/two_moons/container_self_test.py ./container_self_test.py
COPY benchmarks/two_moons/isolation_probe.py ./isolation_probe.py

USER 65532:65532

ENTRYPOINT ["python", "/opt/two_moons/container_entrypoint.py"]
