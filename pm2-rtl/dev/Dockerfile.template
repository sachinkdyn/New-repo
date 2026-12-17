FROM debian:forky-20261005-slim@sha256:3c80e257eff6274d593eb33a94bda5174ccd619836e6a728a73e11c97f2213e3
RUN apt-get update && apt-get install -y --no-install-recommends iverilog verilator g++ make python3 && rm -rf /var/lib/apt/lists/*
COPY verifier/ /tests/
RUN mkdir -p /app/data /out
