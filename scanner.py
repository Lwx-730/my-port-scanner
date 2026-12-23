#!/usr/bin/env python3
"""A multithreaded TCP port scanner.

Design: parse CLI args -> resolve host -> generate port range ->
        scan concurrently with a thread pool -> sort & report open ports.
Pure Python standard library, no third-party dependencies.
"""

import argparse
import json
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


# ---------------------------------------------------------------------------
# Block 1: CLI arguments
# ---------------------------------------------------------------------------
def parse_args():
    """Define the command-line interface.

    argparse gives us --help, type checking, and defaults for free.
    """
    parser = argparse.ArgumentParser(
        description="Multithreaded TCP port scanner (standard library only)."
    )
    parser.add_argument("host", help="Target hostname or IP, e.g. 127.0.0.1")
    parser.add_argument("-s", "--start", type=int, default=1,
                        help="First port to scan (inclusive, default: 1)")
    parser.add_argument("-e", "--end", type=int, default=1024,
                        help="Last port to scan (inclusive, default: 1024)")
    parser.add_argument("-t", "--threads", type=int, default=100,
                        help="Max concurrent threads (default: 100)")
    parser.add_argument("--timeout", type=float, default=0.5,
                        help="Socket connect timeout in seconds (default: 0.5)")
    parser.add_argument("-o", "--output", choices=["json"],
                        help="Export results as JSON (e.g. -o json > out.json)")
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Block 2: Host resolution
# ---------------------------------------------------------------------------
def resolve_host(host):
    """Convert a hostname to an IPv4 address.

    socket.gethostbyname raises gaierror if the host cannot be resolved.
    We let main() catch it and print a friendly message.
    """
    return socket.gethostbyname(host)


# ---------------------------------------------------------------------------
# Block 3: Single-port probe (the core)
# ---------------------------------------------------------------------------
def scan_port(ip, port, timeout):
    """Return True if the TCP port is open, False otherwise.

    Three design points:
    - `with` closes the socket automatically -> no file-descriptor leak
    - settimeout(timeout) -> never hang on a filtered / silent port
    - connect_ex returns 0 on success, an error code otherwise (no exception)
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            return sock.connect_ex((ip, port)) == 0
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Block 4: Port -> service name
# ---------------------------------------------------------------------------
def get_service(port):
    """Look up well-known service name; 'unknown' if not in the system table."""
    try:
        return socket.getservbyport(port, "tcp")
    except OSError:
        return "unknown"


# ---------------------------------------------------------------------------
# Block 5: Concurrent scan
# ---------------------------------------------------------------------------
def scan_ports(ip, start, end, threads, timeout):
    """Scan ports [start, end] concurrently; return sorted list of open ports."""
    open_ports = []
    with ThreadPoolExecutor(max_workers=threads) as pool:
        futures = {pool.submit(scan_port, ip, p, timeout): p
                   for p in range(start, end + 1)}
        for fut in as_completed(futures):
            if fut.result():
                open_ports.append(futures[fut])   # map future -> its port
    return sorted(open_ports)


# ---------------------------------------------------------------------------
# Block 6: Entry point — wire everything + timing + output
# ---------------------------------------------------------------------------
def main():
    args = parse_args()
    if args.start > args.end:
        print("Error: --start must be <= --end", file=sys.stderr)
        return 1
    try:
        ip = resolve_host(args.host)
    except socket.gaierror:
        print("Error: cannot resolve host '{}'".format(args.host), file=sys.stderr)
        return 1

    print("Scanning {} ({}) ports {}-{}, {} threads, timeout {}s".format(
        args.host, ip, args.start, args.end, args.threads, args.timeout))
    t0 = time.perf_counter()
    try:
        open_ports = scan_ports(ip, args.start, args.end, args.threads, args.timeout)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    elapsed = time.perf_counter() - t0

    if args.output == "json":
        print(json.dumps({"host": args.host, "ip": ip,
                          "open_ports": [{"port": p, "service": get_service(p)}
                                         for p in open_ports],
                          "elapsed": round(elapsed, 3)}, indent=2))
    else:
        for p in open_ports:
            print("Port {}\tOpen\t({})".format(p, get_service(p)))
        print("Found {} open port(s) in {:.2f}s".format(len(open_ports), elapsed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
