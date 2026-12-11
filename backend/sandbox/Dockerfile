
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
ENV HOME=/tmp

RUN pip install --no-cache-dir \
    pytest==9.2.0 \
    coverage==7.18.0

WORKDIR /sandbox

COPY runner.py /sandbox/runner.py

RUN chmod 555 /sandbox/runner.py

USER 10001:10001

ENTRYPOINT ["python", "/sandbox/runner.py"]
