import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from app.util.errors import BlockedUrl, InvalidUrl

_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})


async def validate_url(url: str) -> None:
    """Raise InvalidUrl or BlockedUrl; return None if the URL is safe to fetch.

    Checks: scheme whitelist, hostname presence, and that every IP the host
    resolves to is a globally-routable public address.
    """
    parsed = urlparse(url)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise InvalidUrl(f"scheme must be http or https, got {parsed.scheme!r}")
    if not parsed.hostname:
        raise InvalidUrl("URL has no host component")

    ips = await _resolve(parsed.hostname)
    if not ips:
        raise BlockedUrl(f"no IPs resolved for host {parsed.hostname!r}")
    for ip_str in ips:
        if not _is_public(ip_str):
            raise BlockedUrl(f"host {parsed.hostname!r} resolves to non-public IP {ip_str}")


async def _resolve(hostname: str) -> list[str]:
    """Resolve A and AAAA records. Returns list of IP strings."""
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM
        )
    except socket.gaierror:
        return []
    seen: set[str] = set()
    for family, _, _, _, sockaddr in infos:
        raw = sockaddr[0]  # getaddrinfo stubs declare this as str | int; real value is always str for AF_INET/AF_INET6
        ip = str(raw)
        if family == socket.AF_INET6 and "%" in ip:
            ip = ip.split("%")[0]
        seen.add(ip)
    return list(seen)


def _is_public(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return not (
        ip.is_loopback or ip.is_private or ip.is_link_local
        or ip.is_multicast or ip.is_reserved or ip.is_unspecified
    )
