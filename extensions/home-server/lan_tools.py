#!/usr/bin/env python3
"""Local SSH-only LAN tools. No persistent process or public endpoint."""
import argparse
import ipaddress
import json
import re
import socket
import subprocess

def magic_packet(mac):
    if not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", mac):
        raise ValueError("invalid MAC")
    raw = bytes.fromhex(mac.replace(":", ""))
    if raw[0] & 1 or raw == bytes(6):
        raise ValueError("not a unicast MAC")
    return b"\xff" * 6 + raw * 16

def wake(mac, interface, network):
    subnet = ipaddress.IPv4Network(network, strict=True)
    if subnet.prefixlen > 30 or not subnet.is_private:
        raise ValueError("expected private broadcast subnet")
    links = json.loads(subprocess.check_output(
        ["ip", "-j", "-4", "addr", "show", "dev", interface], timeout=3))
    if not any(ipaddress.IPv4Interface(
        f"{a['local']}/{a['prefixlen']}").network == subnet
        for link in links for a in link.get("addr_info", [])):
        raise ValueError("subnet not directly attached")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE,
                        interface.encode() + b"\0")
        sock.sendto(magic_packet(mac), (str(subnet.broadcast_address), 9))

def neighbors(interface):
    rows = json.loads(subprocess.check_output(
        ["ip", "-j", "neigh", "show", "dev", interface], timeout=3))
    return [{"ip": r["dst"], "mac": r["lladdr"], "state": r.get("state", [])}
            for r in rows if "dst" in r and "lladdr" in r]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interface", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("neighbors")
    w = sub.add_parser("wake")
    w.add_argument("--mac", required=True)
    w.add_argument("--network", required=True)
    args = parser.parse_args()
    if args.command == "neighbors":
        print(json.dumps(neighbors(args.interface)))
    else:
        wake(args.mac, args.interface, args.network)

if __name__ == "__main__":
    main()
