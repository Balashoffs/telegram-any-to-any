from unittest.mock import patch

import pytest

from app.util.errors import BlockedUrl, InvalidUrl
from app.util.ssrf import validate_url


async def test_rejects_non_http_scheme() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("ftp://example.com/x")


async def test_rejects_malformed_url() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("not-a-url")


async def test_rejects_missing_host() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("http:///path")


@pytest.mark.parametrize("ip", [
    "127.0.0.1",
    "10.0.0.1",
    "172.16.0.1",
    "192.168.1.1",
    "169.254.169.254",   # AWS/GCP metadata
    "::1",
    "fe80::1",
    "fc00::1",
])
async def test_rejects_private_and_loopback_ips(ip: str) -> None:
    with patch("app.util.ssrf._resolve", return_value=[ip]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://whatever.example/x")


@pytest.mark.parametrize("ip", ["8.8.8.8", "1.1.1.1", "2001:4860:4860::8888"])
async def test_allows_public_ips(ip: str) -> None:
    with patch("app.util.ssrf._resolve", return_value=[ip]):
        await validate_url("https://public.example/x")  # no raise


async def test_rejects_when_any_resolved_ip_is_private() -> None:
    with patch("app.util.ssrf._resolve", return_value=["8.8.8.8", "10.0.0.1"]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://mixed.example/x")


async def test_rejects_multicast() -> None:
    with patch("app.util.ssrf._resolve", return_value=["224.0.0.1"]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://mc.example/x")
