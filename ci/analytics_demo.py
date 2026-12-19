"""Explicit Windows QA demo. No simulated data in the installed app."""
import socket
import struct
import time
from tkinter import messagebox

from simulate_f1_udp_090 import PLAYER, make_packets

DURATION = 24
TARGET = ("127.0.0.1", 20777)


def demo_packets(elapsed):
    """Drive both exact thresholds, recovery and a dip inside cooldown."""
    if not 0 <= elapsed < DURATION:
        return ()
    fuel, percent = (5.0, 45)
    if 5 <= elapsed < 10:
        percent = 15
    elif 10 <= elapsed < 15:
        fuel, percent = 2.0, 12
    elif elapsed >= 19:
        fuel, percent = 1.5, 1
    packets = []
    for packet in make_packets(elapsed):
        if packet[6] == 7:
            car = 29 + PLAYER * 59
            packet = bytearray(packet)
            struct.pack_into("<f", packet, car + 5, fuel)
            struct.pack_into("<f", packet, car + 37, percent * 40_000)
        packets.append(bytes(packet))
    return tuple(packets)


def start_demo(host):
    """Run on the Tk timer only while the original QA receiver owns the port."""
    live = host.live
    if (live.host, live.port) != TARGET:
        raise ValueError("The demo requires the local QA receiver")
    host.screens.simulation = True
    host.shell.select("live_analytics")
    host.root.title("ARE v0.9.0-dev · LIVE ANALYTICS · СИМУЛЯЦИЯ UDP · 24 с")
    started = time.monotonic()

    def tick():
        if host.live is not live or live.error:
            return
        packets = demo_packets(time.monotonic() - started)
        if not packets:
            host.root.title("ARE v0.9.0-dev · LIVE ANALYTICS · СИМУЛЯЦИЯ ЗАВЕРШЕНА")
            return
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                for packet in packets:
                    sender.sendto(packet, TARGET)
        except OSError as exc:
            messagebox.showerror("Симуляция UDP", str(exc), parent=host.root)
            return
        host.root.after(100, tick)

    host.root.after_idle(tick)
