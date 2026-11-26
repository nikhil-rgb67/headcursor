"""Receives head pose over UDP in the opentrack format: 6 little-endian doubles
(x, y, z in cm, then yaw, pitch, roll in degrees). Any IMU board, phone app or tracker that can
speak 'opentrack UDP' works, regardless of which headphones you own."""
from __future__ import annotations

import math
import socket
import struct
import time

from .base import Sample, Source


class UdpSource(Source):
    def _run(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self.cfg.udp_host, self.cfg.udp_port))
        sock.settimeout(0.2)
        try:
            while not self.stop_event.is_set():
                try:
                    data = sock.recv(1024)
                except socket.timeout:
                    continue
                if len(data) < 48:
                    continue
                _x, _y, _z, yaw, pitch, roll = struct.unpack("<6d", data[:48])
                if all(math.isfinite(v) for v in (yaw, pitch, roll)):
                    self.push(Sample(time.monotonic(), yaw, pitch, roll))
        finally:
            sock.close()
