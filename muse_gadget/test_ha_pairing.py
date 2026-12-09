"""Offline build-time tests for the HA pairing changes."""
import os
import unittest
from unittest.mock import Mock, patch

from musegadget.ha_network import CachedNetwork
from musegadget import ble_server, network


class NetworkTests(unittest.TestCase):
    def test_success_failure_expiration_and_no_io_in_handler(self):
        clock = Mock(return_value=100.0)
        probe = Mock(side_effect=[True, False, True])
        cache = CachedNetwork(probe=probe, clock=clock)
        self.assertFalse(cache.is_online())
        cache._probe_once()
        self.assertTrue(cache.is_online())
        for _ in range(20):
            self.assertTrue(cache.is_online())
        self.assertEqual(probe.call_count, 1)
        cache._probe_once()
        self.assertFalse(cache.is_online())
        cache._probe_once()
        self.assertTrue(cache.is_online())
        clock.return_value = 109.0
        self.assertFalse(cache.is_online())
        self.assertEqual(cache.current_connection_entry()["ssid"],
                         network.CURRENT_CONNECTION_LABEL)

    def test_probe_exception_is_offline(self):
        cache = CachedNetwork(probe=Mock(side_effect=OSError("offline")))
        cache._probe_once()
        self.assertFalse(cache.is_online())

    def test_slow_success_not_fresh(self):
        cache = CachedNetwork(probe=Mock(return_value=True),
                              clock=Mock(side_effect=[1.0, 10.0]))
        cache._probe_once()
        self.assertFalse(cache.is_online())

    def test_worker_preflight(self):
        cache = CachedNetwork(probe=Mock(return_value=True))
        cache.start()
        try:
            self.assertTrue(cache.wait_ready(timeout=1.0))
        finally:
            cache.stop()


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.bus = Mock()
        self.bus.get_object.return_value.GetManagedObjects.return_value = {
            "/org/bluez/hci0": {ble_server.ADAPTER_IFACE: {"Address": "AA:00:00:00:00:01"}},
            "/org/bluez/hci1": {
                ble_server.ADAPTER_IFACE: {"Address": "AA:00:00:00:00:02"},
                ble_server.GATT_MANAGER_IFACE: {},
                ble_server.LE_ADV_MANAGER_IFACE: {},
            },
        }

    def test_auto_ignores_incapable_adapter(self):
        with patch.dict(os.environ, {"MUSEGADGET_BLE_ADAPTER": ""}):
            self.assertEqual(ble_server._find_adapter(self.bus), "/org/bluez/hci1")

    def test_explicit_mac_matches_case_insensitively(self):
        with patch.dict(os.environ, {"MUSEGADGET_BLE_ADAPTER": "aa:00:00:00:00:02"}):
            self.assertEqual(ble_server._find_adapter(self.bus), "/org/bluez/hci1")

    def test_invalid_selection_never_falls_back(self):
        with patch.dict(os.environ, {"MUSEGADGET_BLE_ADAPTER": "AA:00:00:00:00:01"}):
            with self.assertRaises(RuntimeError):
                ble_server._find_adapter(self.bus)

    def test_disconnect_only_active_client(self):
        callback = Mock()
        server = ble_server.BleServer("test", Mock(), callback)
        server._adapter_path = "/org/bluez/hci1"
        target = "/org/bluez/hci1/dev_AA"
        def disconnect(path):
            server._handle_device_change(ble_server.DEVICE_IFACE, {"Connected": False}, [], path)
        disconnect(target)
        callback.assert_not_called()
        server._device_path = target
        disconnect("/org/bluez/hci0/dev_AA")
        disconnect("/org/bluez/hci1/dev_BB")
        callback.assert_not_called()
        disconnect(target)
        callback.assert_called_once_with()
        self.assertIsNone(server._device_path)


if __name__ == "__main__":
    unittest.main()
