# Changelog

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
