# Harbor environment for one pallets/click task. Same base image, lockfile and commit as the
# factory's sandbox (docker/click.Dockerfile), so Harbor grades exactly what the factory measured.
# Build context is this directory; tests/ and solution/ are never copied in.
FROM @BASE_IMAGE@
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock
WORKDIR /app
RUN git init -q . && git fetch -q --depth 1 https://github.com/pallets/click.git @SHA@ \
    && git -c advice.detachedHead=false checkout -q FETCH_HEAD \
    && test "$(git rev-parse HEAD)" = @SHA@
RUN pip install --no-cache-dir --no-deps --no-build-isolation -e .
