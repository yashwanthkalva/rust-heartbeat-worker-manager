FROM rust:1-slim-bookworm AS rust

FROM python:3.14-slim-bookworm AS build
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH=/usr/local/cargo/bin:$PATH
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake
RUN pip install --no-cache-dir "maturin>=1.17,<2"
WORKDIR /src
COPY Cargo.toml Cargo.lock pyproject.toml ./
COPY src src
COPY rust-worker-manager rust-worker-manager
RUN maturin build --release --locked --out /wheels
RUN cargo build --release --locked -p rust-worker-manager

FROM eclipse-temurin:21-jdk AS java
COPY heartbeats/JavaHeartbeat.java dispatch/JavaDispatch.java /src/
RUN javac -d /classes /src/*.java

FROM python:3.14-slim-bookworm
COPY --from=eclipse-temurin:21-jre /opt/java/openjdk /opt/java
ENV PATH=/opt/java/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl "fastapi>=0.168,<1" "uvicorn>=0.58,<1"
COPY --from=build /src/target/release/rust-worker-manager /usr/local/bin/
WORKDIR /app
COPY --from=java /classes build
COPY heartbeats heartbeats
COPY dispatch dispatch
COPY *.py ./
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
