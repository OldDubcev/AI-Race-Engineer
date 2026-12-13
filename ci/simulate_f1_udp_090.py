"""Local-only synthetic F1 25 2026-shaped UDP stream for ARE 0.9 testing.

This is NOT telemetry measured by the game. A strictly isolated QA generator:
loopback only, finite duration, no profiles, replay, archives, storage writes,
arbitrary target address or simulated auto-activation by the production app.
"""
import argparse
import math
import socket
import struct
import time

# Same binary sizes as the validated 0.9 decoder. No dependency on race.py.
SIZES = {1:926, 2:1399, 4:1470, 6:1448, 7:1445, 10:1133}
SOURCE_UID = b"ARESIM09"
PLAYER = 3
CARS = 20


def _header(packet_id, seconds):
    b = bytearray(SIZES[packet_id])
    struct.pack_into("<H", b, 0, 2026)
    b[5] = 1
    b[6] = packet_id
    b[7:15] = SOURCE_UID
    struct.pack_into("<f", b, 15, seconds)
    b[27] = PLAYER
    return b


def make_packets(elapsed):
    """Six packet types covering session, own car, tyres, damage, peloton."""
    if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("Invalid elapsed simulation time")
    phase = elapsed * .38
    lap = 3 + int(elapsed // 18)
    speed = max(60, min(320, round(190 + 110*math.sin(phase))))
    gear = min(8, max(2, round(speed / 42)))
    rpm = min(14_000, 6_000 + speed*22)
    fuel = max(0.0, 45.0 - elapsed * .025)
    wear = min(96.0, 12.0 + elapsed * .065)
    nowlap = int((elapsed % 18)/18 * 94_000)

    session = _header(1, elapsed)
    session[30] = 31  # C track temp (legacy projection)
    session[31] = 22  # C air temp
    session[32] = 29  # example total session laps
    session[35] = 15  # Race
    session[36] = 30  # Miami ID from session_metadata
    telemetry = _header(6, elapsed)
    o = 29 + PLAYER*59
    struct.pack_into("<H", telemetry, o, speed)
    struct.pack_into("<f", telemetry, o+2, max(0.0,min(1.0, .6+.35*math.sin(phase))))
    struct.pack_into("<f", telemetry, o+10, max(0.0,min(1.0, .35*math.cos(phase))))
    struct.pack_into("<b", telemetry, o+15, gear)
    struct.pack_into("<H", telemetry, o+16, rpm)
    telemetry[o+30:o+34] = bytes([82,85,81,83])
    telemetry[o+34:o+38] = bytes([90,92,89,91])

    timing = _header(2, elapsed)
    for i in range(CARS):
        q = 29 + i*57
        struct.pack_into("<I", timing, q, 94_000 + i*135)
        struct.pack_into("<I", timing, q+4, nowlap)
        # Every 20 seconds the two leading drivers exchange positions.
        # Classifications stay unique and stable between updates.
        change = int(elapsed // 20) % 2
        position = (i ^ 1) + 1 if change and i < 2 else i + 1
        timing[q+32] = position
        timing[q+33] = lap
        gap = 0 if position == 1 else 850 + position*250
        struct.pack_into("<H", timing, q+14, gap)
        timing[q+16] = 0
        struct.pack_into("<H", timing, q+17, (position-1)*1250)
        timing[q+19] = 0

    names = _header(4, elapsed)
    names[29] = CARS
    for i in range(CARS):
        # Synthetic names always make their provenance obvious.
        name = f"SIM DRIVER {i+1:02d}".encode("ascii")
        names[40+i*60:40+i*60+len(name)] = name

    tyres = _header(7, elapsed)
    for i in range(CARS):
        q = 29 + i*59
        tyres[q+26] = (16,17,18)[i%3]
        tyres[q+27] = min(250, int(elapsed//18)+2)
    q = 29+PLAYER*59
    struct.pack_into("<f", tyres, q+5, fuel)
    struct.pack_into("<f", tyres, q+13, 1.5)
    struct.pack_into("<f", tyres, q+37, 1_800_000 + 1_000_000*math.sin(phase))

    damage = _header(10, elapsed)
    q = 29+PLAYER*46
    struct.pack_into("<4f", damage, q, *(wear+i*.5 for i in range(4)))
    damage[q+24:q+30] = bytes([5,2,0,1,1,0])
    damage[q+38:q+44] = bytes([4,3,2,3,5,4])
    return tuple(bytes(packet) for packet in
                 (session, timing, names, telemetry, tyres, damage))


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="ONLY synthetic F1 25 UDP loopback for ARE 0.9 QA")
    p.add_argument("--simulate", action="store_true", help="Explicit consent to emit synthetic packets")
    p.add_argument("--seconds", type=int, default=60, help="Duration: 1..600 seconds (default 60)")
    p.add_argument("--hz", type=int, default=10, help="Cycles per second: 1..30 (default 10)")
    args = p.parse_args(argv)
    if not args.simulate:
        p.error("Synthetic UDP sender requires explicit --simulate")
    if not 1 <= args.seconds <= 600 or not 1 <= args.hz <= 30:
        p.error("--seconds must be 1..600 and --hz must be 1..30")
    return args


def send_loop(args, *, socket_factory=None, clock=time.monotonic, sleep=time.sleep):
    sock = (socket_factory or (lambda: socket.socket(socket.AF_INET,socket.SOCK_DGRAM)))()
    count = 0
    start = clock()
    try:
        # Enforced inside the tool: no external IP, multicast or PS5 spoofing.
        destination = ("127.0.0.1",20777)
        while True:
            elapsed = clock() - start
            if elapsed >= args.seconds:
                break
            for packet in make_packets(elapsed):
                sock.sendto(packet,destination)
                count += 1
            sleep(max(0.0, 1.0/args.hz))
    finally:
        sock.close()
    return count


def main(argv=None):
    args = parse_args(argv)
    # Windows CI may have a legacy cp1252 console. The sender's log output
    # must never abort UDP transmission due to non-ASCII characters.
    print("SIMULATION / SYNTHETIC - 127.0.0.1:20777 - "
          f"{args.seconds} sec - {args.hz} cycles/sec. NOT real PS5 data.",
          flush=True)
    try:
        count = send_loop(args)
    except KeyboardInterrupt:
        print("SIMULATION interrupted.", flush=True)
        return
    print(f"SIMULATION completed; sent {count} synthetic UDP packets.", flush=True)


if __name__=="__main__":
    main()
