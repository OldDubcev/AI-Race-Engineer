"""Synthetic G2 QA completion markers, loopback ONLY.

Used exclusively after local simulated 2026 race data, not evidence that
real PS5 successfully ended a session. No arbitrary network targets.
"""
import argparse
import socket
import struct
import time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from simulate_f1_udp_090 import SOURCE_UID, PLAYER
from live_protocol_090 import RAW_PACKET_SIZES


def make_event(code, *, uid=SOURCE_UID, player=PLAYER, clock=12.0):
    if code not in (b"CHQF", b"SEND", b"RCWN"):
        raise ValueError("Only verified synthetic terminal events allowed in QA")
    packet=bytearray(RAW_PACKET_SIZES[3])
    struct.pack_into("<H",packet,0,2026)
    packet[5]=1
    packet[6]=3
    packet[7:15]=uid
    struct.pack_into("<f",packet,15,clock)
    packet[27]=player
    packet[29:33]=code
    return bytes(packet)


def make_final_classification(*, uid=SOURCE_UID, player=PLAYER):
    packet=bytearray(RAW_PACKET_SIZES[8])
    struct.pack_into("<H",packet,0,2026)
    packet[5]=1
    packet[6]=8
    packet[7:15]=uid
    struct.pack_into("<f",packet,15,12.0)
    packet[27]=player
    packet[29]=20
    return bytes(packet)


def main(argv=None):
    parser=argparse.ArgumentParser()
    parser.add_argument("--simulate",action="store_true")
    args=parser.parse_args(argv)
    if not args.simulate:
        parser.error("Synthetic completion requires --simulate")
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
        for packet in (make_event(b"CHQF"),make_final_classification(),
                       make_event(b"SEND")):
            sender.sendto(packet,("127.0.0.1",20777))
            time.sleep(.15)
    print("SYNTHETIC_G2_QA_COMPLETION_SENT",flush=True)


if __name__=="__main__":
    main()
