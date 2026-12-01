#!/usr/bin/env python3
"""Port Status Checker: reports whether one TCP port on a system is open.

Only check systems that you own or have permission to test.

Usage:
    python port_checker.py                      (asks for input)
    python port_checker.py 80                   (checks this computer)
    python port_checker.py 443 --host example.com
"""

import argparse
import errno
import socket
import sys

DEFAULT_HOST = "127.0.0.1"   # this computer
DEFAULT_TIMEOUT = 3.0        # seconds to wait for each address

OPEN = "OPEN"
CLOSED = "CLOSED"
NO_RESPONSE = "NO RESPONSE"
ERROR = "ERROR"


def parse_port(text: str) -> int:
    """Convert text to a valid port number, or raise ValueError."""
    try:
        port = int(text.strip())
    except ValueError:
        raise ValueError(f"'{text}' is not a whole number.") from None
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    return port


def check_address(family, address, timeout: float):
    """Try a TCP connection to one address. Returns (status, detail)."""
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(address)
        return OPEN, "The connection was accepted."
    except ConnectionRefusedError:
        return CLOSED, "The connection was refused."
    except socket.timeout:
        return NO_RESPONSE, ("No reply in time. A firewall may be blocking it, "
                             "or the system may be offline or slow.")
    except OSError as exc:
        if exc.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH):
            return ERROR, "The system or network is unreachable."
        return ERROR, f"Could not check the port: {exc}"


def check_port(host: str, port: int, timeout: float = DEFAULT_TIMEOUT):
    """Check a port on every address the host name resolves to."""
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError):
        return ERROR, f"Could not find the host '{host}'."

    results = []
    for family, _, _, _, address in addresses:
        result = check_address(family, address, timeout)
        if result[0] == OPEN:
            return result
        results.append(result)

    # Nothing was open: report the most informative result.
    priority = [CLOSED, NO_RESPONSE, ERROR]
    return min(results, key=lambda r: priority.index(r[0]))


def service_name(port: int) -> str:
    """The service usually found on this port (not proof of what is running)."""
    try:
        return socket.getservbyport(port, "tcp")
    except OSError:
        return "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Check one TCP port.")
    parser.add_argument("port", nargs="?", help="port number (1-65535)")
    parser.add_argument("--host", help=f"host name or IP (default {DEFAULT_HOST})")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                        help="seconds to wait (default 3)")
    args = parser.parse_args()

    if not 0 < args.timeout <= 60:
        parser.error("timeout must be more than 0 and at most 60 seconds")

    host, port_text = args.host, args.port
    try:
        if port_text is None:
            print("=== Port Status Checker ===")
            print("Only check systems you own or have permission to test.\n")
            if host is None:
                host = input(f"Host [{DEFAULT_HOST}]: ")
            port_text = input("Port number: ")
        port = parse_port(port_text)
    except ValueError as exc:
        print(f"Invalid input: {exc}")
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        return 2

    host = (host or "").strip() or DEFAULT_HOST
    try:
        status, detail = check_port(host, port, args.timeout)
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 2

    print(f"\nHost:           {host}")
    print(f"Port:           {port}/TCP")
    print(f"Usual service:  {service_name(port)}")
    print(f"Status:         {status}")
    print(f"Details:        {detail}")
    # Exit code: 0 = open, 1 = not confirmed open, 2 = bad input
    return 0 if status == OPEN else 1


if __name__ == "__main__":
    sys.exit(main())
