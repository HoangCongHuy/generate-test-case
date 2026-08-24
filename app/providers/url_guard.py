"""⭐ Chặn SSRF (SRS NFR-S9, AC-S4).

Mọi request tới điểm cuối do người dùng nhập (M2/M3) phải đi qua đây.

Nguyên tắc: **phân giải tên miền rồi mới đối chiếu IP đích** — chỉ so tên miền là bỏ lọt
tên miền công khai trỏ về IP nội bộ.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlparse

# Chặn cứng, chỉ mở khi quản trị khai báo rõ ràng trong allowed_model_host
BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("169.254.0.0/16"),  # gồm 169.254.169.254 — metadata máy ảo
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("0.0.0.0/8"),
]
PRIVATE_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("fc00::/7"),
]


class UrlBlocked(ValueError):
    def __init__(self, host: str, reason: str) -> None:
        super().__init__(f"Địa chỉ '{host}' bị từ chối: {reason}")
        self.host = host
        self.reason = reason


@dataclass(slots=True)
class HostRule:
    pattern: str
    kind: str  # domain | cidr


def _match_domain(host: str, pattern: str) -> bool:
    host = host.lower().rstrip(".")
    pattern = pattern.lower().rstrip(".")
    if pattern.startswith("*."):
        return host == pattern[2:] or host.endswith("." + pattern[2:])
    return host == pattern


def _resolve(host: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UrlBlocked(host, f"không phân giải được tên miền ({exc.strerror or exc})") from exc
    addrs = {ipaddress.ip_address(info[4][0]) for info in infos}
    return sorted(addrs, key=str)


def check_url(url: str, rules: list[HostRule]) -> str:
    """Trả về host nếu hợp lệ; ném `UrlBlocked` nếu không.

    Thứ tự kiểm tra có chủ đích: sai định dạng → không có trong allowlist → phân giải →
    IP nằm trong dải chặn cứng.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UrlBlocked(url, "chỉ chấp nhận giao thức http hoặc https")
    host = parsed.hostname or ""
    if not host:
        raise UrlBlocked(url, "URL không có tên máy chủ")

    domain_rules = [r for r in rules if r.kind == "domain"]
    cidr_rules = [r for r in rules if r.kind == "cidr"]

    allowed_by_domain = any(_match_domain(host, r.pattern) for r in domain_rules)

    # Người dùng nhập thẳng IP: đối chiếu ngay với dải cho phép
    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None

    addresses = [literal_ip] if literal_ip else _resolve(host)

    for addr in addresses:
        in_allowed_cidr = any(addr in ipaddress.ip_network(r.pattern) for r in cidr_rules)
        if any(addr in net for net in BLOCKED_NETWORKS) and not in_allowed_cidr:
            raise UrlBlocked(
                host,
                f"phân giải về địa chỉ nội bộ {addr} (loopback hoặc metadata máy ảo). "
                "Quản trị phải khai báo rõ dải này mới gọi được.",
            )
        if any(addr in net for net in PRIVATE_NETWORKS) and not in_allowed_cidr:
            raise UrlBlocked(
                host,
                f"phân giải về địa chỉ mạng riêng {addr} chưa nằm trong danh sách cho phép",
            )
        if not allowed_by_domain and not in_allowed_cidr:
            raise UrlBlocked(
                host,
                "không nằm trong danh sách miền được phép gọi tới. Liên hệ quản trị để bổ sung.",
            )
    return host
