# ---- Stage 1: a minimal runtime filesystem ----
FROM python:3.13-slim AS prepare

# The service is standard library only, so the package installers go: scanners report fixable HIGH findings
# in pip and the libraries bundled inside it. If you add dependencies, install them before this step.
# Security fixes reach the Debian archive before the base image is rebuilt, so take them here.
RUN apt-get update \
    && apt-get upgrade --yes --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip /usr/local/bin/pip*

WORKDIR /srv
COPY app/ ./app/

# ---- Stage 2: one fresh layer, so files deleted above are really gone from the image ----
FROM scratch
COPY --from=prepare / /

ENV PATH=/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin \
    LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /srv
USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ['PORT'], timeout=2).status == 200 else 1)"]

CMD ["python", "-m", "app.main"]
