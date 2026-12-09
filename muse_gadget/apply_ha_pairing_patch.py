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
