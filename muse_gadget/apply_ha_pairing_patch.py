"""Apply audited HAOS-specific changes to the pinned upstream SDK.

Fail the image build if any upstream anchor no longer matches. The installed
package remains based on Meta's pinned commit and its auth code is untouched.
"""
from pathlib import Path
import importlib.util
import shutil

EDITS = [
    ("pair.py", "class _SystemNetwork:\n    is_online = staticmethod(network.is_online)\n    current_connection_entry = staticmethod(network.current_connection_entry)", "from musegadget.ha_network import CachedNetwork as _SystemNetwork"),
    ("pair.py", "    controller = SetupController(", "    connection = _SystemNetwork()\n    controller = SetupController("),
    ("pair.py", "        network=_SystemNetwork(),", "        network=connection,"),
    ("pair.py", "    on_open(SetupWindow(ident.ble_name, timeout_s, has_sdk_token=bool(sdk_token)))\n    controller.start()\n    window.start()\n    try:\n        server.run()\n    except KeyboardInterrupt:\n        pass\n    finally:\n        window.cancel()\n        controller.stop()", "    connection.start()\n    try:\n        if not connection.wait_ready():\n            log.warning(\"HA pairing postponed: Muse API not reachable; retrying on next window\")\n            return PairResult(PairOutcome.WINDOW_CLOSED)\n        on_open(SetupWindow(ident.ble_name, timeout_s, has_sdk_token=bool(sdk_token)))\n        controller.start()\n        window.start()\n        try:\n            server.run()\n        except KeyboardInterrupt:\n            pass\n    finally:\n        window.cancel()\n        controller.stop()\n        connection.stop()"),
    ("ble_server.py", "import logging\nimport signal", "import logging\nimport os\nimport signal"),
    ("ble_server.py", "    for path, ifaces in objects.items():\n        if ADAPTER_IFACE in ifaces:\n            return path\n    raise RuntimeError(\"no Bluetooth adapter found\")", "    wanted = os.environ.get(\"MUSEGADGET_BLE_ADAPTER\", \"\").strip().upper()\n    for path, ifaces in objects.items():\n        if not all(iface in ifaces for iface in\n                   (ADAPTER_IFACE, GATT_MANAGER_IFACE, LE_ADV_MANAGER_IFACE)):\n            continue\n        address = str(ifaces[ADAPTER_IFACE].get(\"Address\", \"\")).upper()\n        if not wanted or address == wanted:\n            log.info(\"HA pairing selected Bluetooth adapter %s (%s)\", path, address)\n            return path\n    if wanted:\n        raise RuntimeError(\"configured Bluetooth adapter unavailable or lacks GATT/advertising support\")\n    raise RuntimeError(\"no Bluetooth adapter with GATT and advertising support found\")"),
    ("ble_server.py", "            arg0=DEVICE_IFACE,\n            path_keyword=\"path\",", "            arg0=DEVICE_IFACE,\n            bus_name=BLUEZ_SERVICE,\n            path_keyword=\"path\","),
    ("ble_server.py", "    def _handle_device_change(self, interface, changed, invalidated, path=None):\n        if \"Connected\" in changed:", "    def _handle_device_change(self, interface, changed, invalidated, path=None):\n        if not path or not str(path).startswith(self._adapter_path + \"/dev_\"):\n            return\n        if \"Connected\" in changed:"),
    ("ble_server.py", "                ours = self._device_path in (None, path)", "                ours = self._device_path is not None and self._device_path == str(path)"),
    ("ble_server.py", "        self._device_path: str | None = None", "        self._device_path: str | None = None\n        self._client_epoch = 0\n        self._packet_cap = max(64, min(MAX_PACKET_BYTES, int(os.environ.get(\"MUSEGADGET_BLE_PACKET_BYTES\", \"160\"))))"),
    ("ble_server.py", "            return self._mtu\n\n    def send_packets", "            return min(self._mtu, self._packet_cap + 3)\n\n    def send_packets"),
    ("ble_server.py", "        for i, packet in enumerate(packets):\n            if i:\n                time.sleep(CHUNK_STAGGER_S)\n            GLib.idle_add(self._tx.notify, packet)\n\n    def disconnect(self, delay: float) -> None:\n        GLib.timeout_add(int(delay * 1000), self._disconnect_now)", "        with self._lock:\n            epoch, path = self._client_epoch, self._device_path\n        log.info(\"HA BLE TX queued: epoch=%d packets=%d bytes=%d\", epoch, len(packets), sum(map(len, packets)))\n        for i, packet in enumerate(packets):\n            if i:\n                time.sleep(CHUNK_STAGGER_S)\n            GLib.idle_add(self._notify_current, epoch, path, packet, i + 1, len(packets))\n\n    def _notify_current(self, epoch, path, packet, index, total):\n        with self._lock:\n            current = path is not None and path == self._device_path and epoch == self._client_epoch\n        if not current or self._tx is None or not self._tx.notifying:\n            log.info(\"HA BLE TX dropped: epoch=%d packet=%d/%d current=%s subscribed=%s\",\n                     epoch, index, total, current, bool(self._tx and self._tx.notifying))\n            return False\n        self._tx.notify(packet)\n        log.info(\"HA BLE TX emitted: epoch=%d packet=%d/%d bytes=%d\", epoch, index, total, len(packet))\n        return False\n\n    def disconnect(self, delay: float) -> None:\n        with self._lock:\n            epoch, path = self._client_epoch, self._device_path\n        GLib.timeout_add(int(delay * 1000), self._disconnect_current, epoch, path)\n\n    def _disconnect_current(self, epoch, path):\n        with self._lock:\n            current = path is not None and path == self._device_path and epoch == self._client_epoch\n        if current:\n            log.info(\"HA BLE SDK requested disconnect: epoch=%d\", epoch)\n            return self._disconnect_now()\n        log.info(\"HA BLE stale disconnect suppressed: epoch=%d\", epoch)\n        return False"),
    ("ble_server.py", "    def StopNotify(self):\n        self.notifying = False", "    def StopNotify(self):\n        self.notifying = False\n        log.info(\"HA BLE client unsubscribed\")"),
    ("ble_server.py", "        with self._lock:\n            if \"mtu\" in options and int(options[\"mtu\"]) != self._mtu:", "        with self._lock:\n            path = str(options.get(\"device\", \"\"))\n            if not path or not path.startswith(self._adapter_path + \"/dev_\"):\n                log.warning(\"HA BLE RX ignored: missing or foreign device\")\n                return\n            if self._device_path is not None and path != self._device_path:\n                log.warning(\"HA BLE RX ignored: another setup client active\")\n                return\n            if self._device_path is None:\n                self._client_epoch += 1\n            if \"mtu\" in options and int(options[\"mtu\"]) != self._mtu:"),
    ("ble_server.py", "            if \"device\" in options:\n                self._device_path = str(options[\"device\"])\n        self._on_write(value)", "            self._device_path = path\n            epoch = self._client_epoch\n        if len(value) >= 3 and value[0] == 0xFE:\n            log.info(\"HA BLE RX: epoch=%d bytes=%d chunk=%d/%d\", epoch, len(value), value[1] + 1, value[2])\n        else:\n            log.info(\"HA BLE RX: epoch=%d bytes=%d unframed\", epoch, len(value))\n        self._on_write(value)"),
    ("ble_server.py", "                    self._device_path = None\n                    self._mtu = _ASSUMED_MTU", "                    self._device_path = None\n                    self._client_epoch += 1\n                    self._mtu = _ASSUMED_MTU"),
    ("ble_setup.py", "        self.send_encrypted_json({\"type\": \"wifi_scan_result\", \"networks\": networks})", "        log.info(\"HA wifi_scan: entries=%d secure=%s\", len(networks),\n                 networks[0].get(\"secure\") if networks else None)\n        self.send_encrypted_json({\"type\": \"wifi_scan_result\", \"networks\": networks})"),
    ("ble_setup.py", "        log.debug(\"TX %d bytes in %d packets (mtu %d)\", len(text), len(packets), self._transport.mtu())", "        log.info(\"HA BLE message: bytes=%d packets=%d effective_mtu=%d\", len(text.encode(\"utf-8\")), len(packets), self._transport.mtu())"),
]


def main():
    root = Path(importlib.util.find_spec("musegadget").origin).parent
    changed = {}
    for filename, old, new in EDITS:
        source = changed.get(filename)
        if source is None:
            source = (root / filename).read_text()
        if source.count(old) != 1:
            raise RuntimeError(f"SDK patch anchor mismatch in {filename}: {old[:80]}")
        changed[filename] = source.replace(old, new, 1)
    for filename, source in changed.items():
        compile(source, filename, "exec")
    helper = Path(__file__).with_name("ha_network.py")
    compile(helper.read_text(), str(helper), "exec")
    for filename, source in changed.items():
        (root / filename).write_text(source)
    shutil.copyfile(helper, root / "ha_network.py")


if __name__ == "__main__":
    main()
