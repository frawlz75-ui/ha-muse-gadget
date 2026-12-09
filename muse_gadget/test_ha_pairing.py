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

    def test_configured_ssid_preserves_spaces_and_never_requires_password(self):
        with patch.dict(os.environ, {"MUSEGADGET_PAIRING_SSID": " Home WiFi "}):
            self.assertEqual(CachedNetwork().current_connection_entry(),
                             {"ssid": " Home WiFi ", "rssi": -40, "secure": False})

    def test_oversize_ssid_falls_back(self):
        with patch.dict(os.environ, {"MUSEGADGET_PAIRING_SSID": "é" * 17}):
            self.assertEqual(CachedNetwork().current_connection_entry()["ssid"],
                             network.CURRENT_CONNECTION_LABEL)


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


    def test_packet_cap_respects_negotiated_mtu(self):
        with patch.dict(os.environ, {"MUSEGADGET_BLE_PACKET_BYTES": "80"}):
            server = ble_server.BleServer("test", Mock(), Mock())
        server._mtu = 517
        self.assertEqual(server.mtu(), 83)
        server._mtu = 23
        self.assertEqual(server.mtu(), 23)

    def test_stale_notification_and_disconnect_do_not_reach_reconnect(self):
        server = ble_server.BleServer("test", Mock(), Mock())
        server._adapter_path = "/org/bluez/hci1"
        path = "/org/bluez/hci1/dev_AA"
        server._tx = Mock(notifying=True)
        server._disconnect_now = Mock(return_value=False)
        server._handle_write(b"first", {"device": path, "mtu": 517})
        epoch = server._client_epoch
        server._handle_device_change(ble_server.DEVICE_IFACE, {"Connected": False}, [], path)
        server._handle_write(b"second", {"device": path, "mtu": 517})
        server._notify_current(epoch, path, b"old", 1, 1)
        server._disconnect_current(epoch, path)
        server._tx.notify.assert_not_called()
        server._disconnect_now.assert_not_called()
        server._notify_current(server._client_epoch, path, b"new", 1, 1)
        server._tx.notify.assert_called_once_with(b"new")

    def test_unsubscribed_notification_is_dropped(self):
        server = ble_server.BleServer("test", Mock(), Mock())
        server._device_path = "/org/bluez/hci1/dev_AA"
        server._tx = Mock(notifying=False)
        server._notify_current(server._client_epoch, server._device_path, b"test", 1, 1)
        server._tx.notify.assert_not_called()

    def test_second_client_cannot_replace_active_path(self):
        callback = Mock()
        server = ble_server.BleServer("test", callback, Mock())
        server._adapter_path = "/org/bluez/hci1"
        server._handle_write(b"first", {"device": "/org/bluez/hci1/dev_AA"})
        server._handle_write(b"second", {"device": "/org/bluez/hci1/dev_BB"})
        server._handle_write(b"foreign", {"device": "/org/bluez/hci0/dev_CC"})
        callback.assert_called_once_with(b"first")
        self.assertEqual(server._device_path, "/org/bluez/hci1/dev_AA")


if __name__ == "__main__":
    unittest.main()
