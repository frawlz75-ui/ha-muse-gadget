# Changelog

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
