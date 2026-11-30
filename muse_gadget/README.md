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
  on port 8765. The app runs on the host network (the gadget's pairing
  replies make a live reachability check that was intermittently slow
  through the container's bridged network), so HA core reaches the bridge
  at the host's address on port 8765. The bridge checks a shared secret
  (`X-Bridge-Secret`) against the `bridge_secret` app option and refuses
  every request when no secret is set.

## Configuration

| Option | What it is |
| --- | --- |
| `sdk_token` | Muse Gadget SDK token (48 chars, starts `mgst_`). Written to the gadget state dir at startup; never logged. |
| `bridge_secret` | Shared secret for the panel bridge. Must match the Muse integration's `.bridge_secret` file. |
| `pair_on_start` | On first start (no pairing on disk), open 10-minute Bluetooth pairing windows until the gadget is paired from the Muse app. |

Pairing state and the token live in the app's persistent data
(`/data/musegadget`), so restarts and rebuilds keep the pairing.
