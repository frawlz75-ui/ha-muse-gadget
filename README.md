# Muse Gadget for Home Assistant

A Home Assistant add-on repository containing one app:

- **Muse Gadget** (`muse_gadget/`) — runs Meta's Muse Gadget SDK (Linux) on the
  Home Assistant host, so the host pairs with the Muse app as a Muse Home Link
  gadget. The gadget code is pinned to a known SDK commit and installed at
  image build time, so an app rebuild is also the gadget upgrade. The HA chat
  panel bridge is baked into the image and supervised by the app entrypoint
  (it restarts itself if it crashes), so panel messages survive restarts
  and rebuilds.

## Install

1. In Home Assistant: Settings → Apps → App Store → ⋮ → Repositories →
   add `https://github.com/frawlz75-ui/ha-muse-gadget`.
2. Install **Muse Gadget** from the new repository section.
3. In the app's Configuration tab set:
   - `sdk_token` — your Muse Gadget SDK token (48 characters, starts `mgst_`).
   - `bridge_secret` — the shared secret the Muse HA integration sends to
     the panel bridge (the value in `custom_components/muse/.bridge_secret`).
   - `pair_on_start` — leave on for the first run.
4. Start the app. On first start it opens 10-minute pairing windows until
   the gadget is paired from the Muse app.
5. Point the Muse integration's `bridge_url` at
   `http://<this app's hostname>:8765/send` (the hostname is shown on the
   app's Info tab).
