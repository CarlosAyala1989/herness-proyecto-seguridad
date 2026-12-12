FROM debian:13-slim
RUN apt-get update && apt-get install -y --no-install-recommends nginx supervisor python3 python3-cryptography curl procps iproute2 sqlite3 util-linux ca-certificates && rm -rf /var/lib/apt/lists/*
COPY backend.py preparar.py supervisor.conf operacion.md /opt/hermes-lab/
RUN python3 /opt/hermes-lab/preparar.py --imagen && ln -sf /opt/hermes-lab/supervisor.conf /etc/supervisor/supervisord.conf
EXPOSE 8080 8443 8099
ENTRYPOINT ["/usr/bin/python3", "/opt/hermes-lab/preparar.py"]
