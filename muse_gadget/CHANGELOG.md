## 0.3.0 — 2026-12-15

Panel bridge reliability release. No pairing or credential changes.

- The panel bridge is now supervised: run.sh restarts it automatically
  if it exits. Before this, the bridge was started once with no
  supervision, so a single crash silently killed HA panel messaging
  until the next app restart. This was the top known defect in the
  Muse HA setup.
- The bridge is threaded now. A slow delivery confirmation no longer
  blocks other panel messages behind it (the old single-threaded
  server serialized every send behind the slowest one).
- Sends retry the gadget socket connect for up to 20 seconds while
  the gadget service is starting or restarting, instead of failing
  the message immediately when the socket is not there yet.
- New unauthenticated GET /health on the bridge: reports liveness,
  whether the gadget socket exists, and whether a bridge secret is
  configured. No message content is exposed.
- Gadget SDK pin unchanged at e1daf8d (2026-12-09). A bump to current
  upstream main (5e01115, 2026-12-15) was evaluated and deferred:
  upstream restructured pair.py, so the HA pairing patch anchors no
  longer match and the build gate refuses, as designed. The socket
  path and the local message contract are unchanged upstream, so the
  bridge work above is unaffected. Re-anchoring the pairing patch is
  the remaining step before the next SDK bump.

## 0.2.6

- Optional pairing_ssid (exact phone Wi-Fi name, 1–32 UTF-8 bytes); Ethernet stays unchanged, no Wi-Fi password required by the gadget.
- Optional ble_packet_bytes (64–160, default 160) caps outgoing setup fragments without changing BlueZ MTU.
- Log scan entry count, packet lengths, chunk indices, subscription and D-Bus notification emission; no raw payloads or SSID values in these diagnostics. Emission is not phone receipt.
- Reject writes from competing clients; suppress already-queued notification and disconnect callbacks after a link epoch changes. Full worker/provisioning session isolation is still pending.
- No change to native SDK readiness probe, credentials, consent, host allowlist, encryption or state storage.

# Changelog

## 0.2.5 — pairing reliability (candidate)

- Sample actual Muse API reachability in a background worker during setup; BLE handlers read a short-lived, fail-closed cache. Postpone opening a pairing window until a successful sample. Device-token verification, allowed-host checks, encryption and consent remain upstream.
- Offer the existing connection instead of running network-manager lookups in the BLE path; HAOS controls network configuration.
- Optional Bluetooth controller MAC selection; reject unavailable or incapable configured controllers. Ignore disconnects from unrelated controllers and devices.
- Respect an explicit false for `pair_on_start`; make the panel bridge port configurable (default 8765).
- Apply changes at image build time against exact anchors in the pinned upstream SDK; offline regression tests must pass for the image to build.
- No host Bluetooth or network configuration is changed. Live pairing and multi-client session race testing remain required.

## 0.2.4 — 2026-12-09

- Gadget code updated to Muse Gadget SDK main at e1daf8d (2026-12-09),
  from 11995aab (2026-11-30). Linux-side changes in that range:
  - Live calls: Linux gadgets no longer announce the mcu-wearable device
    class, which could get them refused from live call admission (#587).
  - Realtime voice: display-less gadgets now send "screen": false (#640).
  - Setup: the gadget connects to the VM the Muse app used during
    setup (#644).
  - Tokens are only sent within their origin (#570); installer rerun and
    validation fixes (#574, #594).
  The rest of the range is ESP32 firmware, new boards, tests and docs,
  which do not affect this app.

## 0.2.3 — 2026-11-30

- Switch the app to host networking. Pairing logs showed the gadget's
  device_info reply sometimes taking 2–4 seconds: it blocks on a live
  TCP reachability check to api.muse.ai, and through the app container's
  bridged network that check is intermittently slow, so the phone hangs
  up before the answer arrives and the pairing flow dies at different
  steps. On the host network the check runs on the Pi's own connection.
  Tradeoff: the panel bridge port (8765) now binds on the host and is
  reachable on the LAN; it remains protected by its shared secret.
  The hassio-network port declaration is removed (unused with host
  networking); the integration's bridge_url must point at the host.

## 0.2.2 — 2026-11-30

- Fix build.yaml too: the Supervisor rejected `python:3.13-slim-trixie`
  (its image-reference pattern requires a registry/namespace path) and
  silently fell back to its default base. Values are now the full
  `docker.io/library/python:3.13-slim-trixie`. The literal FROM from
  0.2.1 stays, so the build no longer depends on build.yaml at all.
  (0.2.1 itself was never built: the app store retried 0.2.0 before
  refreshing.)

## 0.2.1 — 2026-11-30

- Fix first install build: the Supervisor supplies its own Alpine base
  image as BUILD_FROM (ignoring build.yaml), so the apt-based build failed
  with "apt-get: not found". The Dockerfile now pins the Debian base image
  literally in FROM.

## 0.2.0 — 2026-11-30

- Packaged as a GitHub add-on repository app (was a hand-installed local app).
- Gadget code updated from the October 11, 2026 build to Muse Gadget SDK
  main at 11995aab (2026-11-30), pinned in the Dockerfile and installed at
  image build time.
- HA chat panel bridge baked into the image and started by run.sh, so it
  survives restarts and rebuilds (previously a manual process inside the
  app container that died on every restart).
- New `bridge_secret` option feeds the bridge's shared-secret check.
- Pairing on first start is an explicit option (`pair_on_start`).
