# docker build -t bloodstat . && docker run -p 7777:7777 -v bloodstat:/data bloodstat
FROM debian:13-slim AS get
ARG VERSION=0.1.0
ARG TARGETARCH=amd64
RUN apt-get update -qq && apt-get install -yqq --no-install-recommends curl ca-certificates >/dev/null
WORKDIR /get
RUN name=bloodstat-linux-$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64) && from=https://github.com/ogentoai/bloodstat/releases/download/v$VERSION && \
    curl -fsSL -O "$from/$name.tar.gz" -O "$from/SHA256SUMS" && sha256sum -c --ignore-missing SHA256SUMS && tar xzf "$name.tar.gz" --strip-components=1

FROM debian:13-slim
COPY --from=get /get/bloodstat /usr/local/bin/bloodstat
RUN useradd --system --home-dir /data --create-home bloodstat
USER bloodstat
VOLUME /data
EXPOSE 7777
CMD ["bloodstat", "--public", "--data", "/data"]
