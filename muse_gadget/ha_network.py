"""Home Assistant pairing-only network readiness monitor.

A single daemon worker samples the real SDK check. BLE request handlers never
perform DNS, socket or subprocess operations. A failed or expired sample is
not online. Credential verification remains in upstream pair._verify_and_save.
"""
import logging
import os
import threading
import time

from musegadget import network

log = logging.getLogger("musegadget")


class CachedNetwork:
    def __init__(self, probe=network.is_online, clock=time.monotonic,
                 interval=2.0, max_age=8.0):
        label = os.environ.get("MUSEGADGET_PAIRING_SSID", "")
        self._ssid = label if 0 < len(label.encode("utf-8")) <= 32 else network.CURRENT_CONNECTION_LABEL
        if label and self._ssid != label:
            log.warning("HA pairing SSID invalid; using current-connection label")
        log.info("HA pairing Wi-Fi label: %s", "configured SSID" if self._ssid != network.CURRENT_CONNECTION_LABEL else "default")
        self._probe = probe
        self._clock = clock
        self._interval = interval
        self._max_age = max_age
        self._lock = threading.Lock()
        self._last_success = None
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._worker = None

    def _probe_once(self):
        started = self._clock()
        try:
            # The SDK's timeout is per socket operation, not an overall
            # DNS/connect deadline; the worker is isolated from BLE either way.
            online = bool(self._probe(timeout=1.0))
        except Exception:
            online = False
        now = self._clock()
        with self._lock:
            previously_online = self._last_success is not None
            # Slow results are not fresh enough to use.
            self._last_success = now if online and now - started <= self._max_age else None
            if self._last_success is None:
                self._ready.clear()
            else:
                self._ready.set()
            if previously_online != (self._last_success is not None):
                log.info("HA pairing network readiness: %s (probe %.3fs)",
                         "ready" if self._last_success is not None else "not ready",
                         now - started)

    def _run(self):
        while not self._stop.is_set():
            self._probe_once()
            self._stop.wait(self._interval)

    def start(self):
        if self._worker is not None:
            raise RuntimeError("network monitor already started")
        self._worker = threading.Thread(target=self._run, name="ha-pair-network", daemon=True)
        self._worker.start()

    def stop(self):
        # Do not join: a stuck system resolver must not prevent process exit.
        self._stop.set()

    def wait_ready(self, timeout=8.0):
        return self._ready.wait(timeout) and self.is_online()

    def is_online(self):
        with self._lock:
            return (self._last_success is not None
                    and self._clock() - self._last_success <= self._max_age)

    def current_connection_entry(self):
        # HAOS owns network configuration; the gadget uses the current
        # connection rather than attempting to manage Wi-Fi from its container.
        return {"ssid": self._ssid, "rssi": -40, "secure": False}
