# Pinned literally, not via BUILD_FROM: the current Supervisor passes its
# own Alpine base as BUILD_FROM and ignores build.yaml, and this build
# needs Debian (apt python3-dbus / python3-gi, like the SDK's install.sh).
FROM python:3.13-slim-trixie

# Muse Gadget SDK commit this build of the app ships. Bumping this and the
# app version in config.yaml is the whole gadget upgrade.
ARG MUSEGADGET_REF=11995aabfb415dd3818a0ab62234b8e0b6da4c46

ENV DEBIAN_FRONTEND=noninteractive

# The SDK's BLE stack talks to the host's BlueZ over D-Bus using the distro
# python's dbus and GObject bindings, the same set its install.sh installs.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 \
      python3-dbus \
      python3-gi \
      python3-cryptography \
      git \
      jq \
      ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Venv on the distro python so the system D-Bus/GObject bindings stay
# visible (--system-site-packages), exactly like the SDK's install.sh.
# The SDK itself installs --no-deps; cryptography comes from the distro
# package above and websockets is the one pip-only runtime dependency.
RUN uv venv --system-site-packages --python /usr/bin/python3 /opt/musegadget/venv \
 && uv pip install --python /opt/musegadget/venv/bin/python --no-deps \
      "musegadget @ git+https://github.com/facebookincubator/muse-gadget-sdk@${MUSEGADGET_REF}#subdirectory=linux" \
 && uv pip install --python /opt/musegadget/venv/bin/python "websockets>=15"

# Device commands the gadget receives run as this sandbox account, never root.
RUN useradd --uid 10001 --create-home --shell /bin/bash musecmd

COPY muse_socket_bridge.py /opt/muse-bridge/muse_socket_bridge.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD ["/run.sh"]
