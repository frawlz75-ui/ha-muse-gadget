# Changelog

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
