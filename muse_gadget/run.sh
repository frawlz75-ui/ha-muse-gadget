#!/bin/sh
# Muse Gadget app entrypoint: hand the app options to the SDK service,
# start the HA panel bridge, pair on first run if asked, then run the gadget.
# No secret value is ever printed; the token is reported by length only.
set -u

OPTIONS=/data/options.json
STATE_DIR=/data/musegadget
VENV=/opt/musegadget/venv
export MUSEGADGET_STATE_DIR="$STATE_DIR"
export MUSEGADGET_RUN_AS=musecmd
export PYTHONUNBUFFERED=1

mkdir -p "$STATE_DIR"

SDK_TOKEN="$(jq -r '.sdk_token // ""' "$OPTIONS")"
case "$SDK_TOKEN" in
  mgst_*)
    if [ "${#SDK_TOKEN}" -eq 48 ]; then
      printf '%s' "$SDK_TOKEN" > "$STATE_DIR/sdk_token"
      chmod 600 "$STATE_DIR/sdk_token"
      echo "[muse-gadget] sdk token saved (48 chars)"
    else
      echo "[muse-gadget] WARNING: sdk_token is ${#SDK_TOKEN} chars, expected 48; the gadget cannot pair"
    fi
    ;;
  *)
    echo "[muse-gadget] WARNING: no sdk_token set in the app configuration; the gadget cannot pair"
    ;;
esac

BRIDGE_SECRET="$(jq -r '.bridge_secret // ""' "$OPTIONS")"
if [ -n "$BRIDGE_SECRET" ]; then
  printf '%s' "$BRIDGE_SECRET" > /tmp/muse_bridge_secret
  chmod 600 /tmp/muse_bridge_secret
  echo "[muse-gadget] panel bridge secret set"
else
  echo "[muse-gadget] WARNING: no bridge_secret set; the panel bridge will refuse messages"
fi

# Panel bridge: HA core -> this listener -> the gadget's unix socket.
# Baked into the image and supervised here: if the bridge process exits,
# this loop restarts it, so a bridge crash no longer takes panel messaging
# down until the next app restart. (Before 0.3.0 the bridge was started
# once, unsupervised, and a single crash killed it silently.)
BRIDGE_PORT="$(jq -r '.bridge_port // 8765' "$OPTIONS")"
(
  while true; do
    python3 /opt/muse-bridge/muse_socket_bridge.py "$BRIDGE_PORT"
    bridge_rc=$?
    echo "[muse-gadget] panel bridge exited (code $bridge_rc); restarting in 2s"
    sleep 2
  done
) &
echo "[muse-gadget] panel bridge supervisor started on port $BRIDGE_PORT"

export MUSEGADGET_BLE_ADAPTER="$(jq -r '.ble_adapter // ""' "$OPTIONS")"
export MUSEGADGET_PAIRING_SSID="$(jq -r '.pairing_ssid // ""' "$OPTIONS")"
export MUSEGADGET_BLE_PACKET_BYTES="$(jq -r '.ble_packet_bytes // 160' "$OPTIONS")"
PAIR_ON_START="$(jq -r 'if has("pair_on_start") then .pair_on_start else true end' "$OPTIONS")"
if [ ! -f "$STATE_DIR/pairing.json" ] && [ "$PAIR_ON_START" = "true" ]; then
  echo "[muse-gadget] not paired yet; opening pairing windows until paired (10 minutes each)"
  while [ ! -f "$STATE_DIR/pairing.json" ]; do
    "$VENV/bin/musegadget" pair || true
    sleep 5
  done
  echo "[muse-gadget] paired"
fi

exec "$VENV/bin/musegadget" run
