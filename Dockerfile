FROM rust:1-slim-trixie AS build
WORKDIR /src
COPY . .
RUN cargo build --release --locked

FROM debian:trixie-slim
RUN useradd --system --uid 10001 --no-create-home e46 \
    && install -d -o e46 -g e46 -m 0700 /data /backup
COPY --from=build /src/target/release/e46 /usr/local/bin/e46
ENV E46_BIND=0.0.0.0:8046 E46_DATA=/data
USER e46
VOLUME /data
EXPOSE 8046
ENTRYPOINT ["e46"]
