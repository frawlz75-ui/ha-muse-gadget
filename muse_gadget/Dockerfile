# Pinned literally, not via BUILD_FROM: the current Supervisor passes its
# own Alpine base as BUILD_FROM and ignores build.yaml, and this build
# needs Debian (apt python3-dbus / python3-gi, like the SDK's install.sh).
FROM python:3.13-slim-trixie

# Muse Gadget SDK commit this build of the app ships. Bumping this and the
# app version in config.yaml is the whole gadget upgrade.
# Pin held at e1daf8d on purpose (checked 2026-12-15): upstream main has
# restructured pair.py since, so the HA pairing patch anchors in
# apply_ha_pairing_patch.py no longer match and the build gate refuses.
# Re-anchor the patch against the new upstream code before bumping this.
ARG MUSEGADGET_REF=e1daf8d6da2065692204311d57d9ac4bab690e97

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

# Apply HA-specific patches against the pinned SDK and run offline regressions.
COPY apply_ha_pairing_patch.py ha_network.py test_ha_pairing.py /opt/ha-pairing/
RUN /opt/musegadget/venv/bin/python /opt/ha-pairing/apply_ha_pairing_patch.py \
 && /opt/musegadget/venv/bin/python /opt/ha-pairing/test_ha_pairing.py

# Device commands the gadget receives run as this sandbox account, never root.
RUN useradd --uid 10001 --create-home --shell /bin/bash musecmd

COPY muse_socket_bridge.py /opt/muse-bridge/muse_socket_bridge.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD ["/run.sh"]
