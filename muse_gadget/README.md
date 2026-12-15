# Muse Gadget

Runs Meta's Muse Gadget SDK (Linux) on this Home Assistant host. The host
pairs with the Muse app as a Muse Home Link gadget: chat with Muse from the
app, and let Muse run commands on the host as a sandboxed account
(`musecmd`, never root).

What's in the image:

- The gadget service, installed at build time from a pinned commit of
  [facebookincubator/muse-gadget-sdk](https://github.com/facebookincubator/muse-gadget-sdk)
  (`MUSEGADGET_REF` in the Dockerfile). Rebuilding the app with a newer pin
  is the gadget upgrade.
- The HA chat panel bridge (`muse_socket_bridge.py`), started by `run.sh`
  on the configured `bridge_port`. The app runs on the host network (the
  gadget's pairing replies make a live reachability check that was
  intermittently slow through the container's bridged network), so HA
  core reaches the bridge at the host's address on that port. The bridge
  checks a shared secret (`X-Bridge-Secret`) against the `bridge_secret`
  app option and refuses every request when no secret is set.
- Bridge supervision (0.3.0): `run.sh` runs the bridge in a restart
  loop, so if the bridge process exits it is started again after 2
  seconds and the exit is logged. The bridge itself is threaded, retries
  the gadget socket for up to 20 seconds while the service is starting,
  and answers `GET /health` with its liveness, whether the gadget
  socket exists, and whether a secret is configured. Check it from the
  HA terminal with `curl http://<host>:<bridge_port>/health`.
- The gadget SDK pin in the Dockerfile is held at e1daf8d on purpose:
  upstream main restructured pair.py, so the HA pairing patch anchors
  no longer match. See the 0.3.0 changelog entry before bumping it.

## Configuration

| Option | What it is |
| --- | --- |
| `sdk_token` | Muse Gadget SDK token (48 chars, starts `mgst_`). Written to the gadget state dir at startup; never logged. |
| `bridge_secret` | Shared secret for the panel bridge. Must match the Muse integration's `.bridge_secret` file. |
| `pair_on_start` | On first start (no pairing on disk), open 10-minute Bluetooth pairing windows until the gadget is paired from the Muse app. |

Pairing state and the token live in the app's persistent data
(`/data/musegadget`), so restarts and rebuilds keep the pairing.


### Pairing reliability candidate (0.2.5)

- `ble_adapter`: optional Bluetooth controller MAC address (from `bluetoothctl list`). Leave empty for automatic selection of a controller supporting GATT and LE advertising. Set to the onboard controller to avoid the HA USB radio; this does not grant exclusive controller ownership.
- `bridge_port`: defaults to 8765. If another app already uses that host port, select a free port (e.g. 8766) and update the HA bridge URL for this gadget only. Host networking exposes the port to the LAN; use a strong bridge secret and a trusted network.
- `pair_on_start`: false disables automatic pairing; existing paired state is unaffected.

This version checks real Muse connectivity before advertising and samples in the background during BLE setup. A stale or failed sample is treated as offline. The SDK's actual credential validation still runs and must succeed before saving pairing state. If HAOS routing is unstable, pairing may still fail or be postponed.

Before testing, back up the new app's /data/musegadget directory and the existing working app separately. Set the new app's adapter and nonconflicting bridge port as needed. Do not delete identity.json or pairing.json, transfer credentials from the working gadget, restart the host Bluetooth service, or change host network settings as part of this update. Test on the unpaired app first. Build-time tests exercise caching and adapter/disconnect logic without live hardware; successful build is not proof of live pairing.
