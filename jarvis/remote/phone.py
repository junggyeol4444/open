"""휴대폰에서 채팅 창 열기.

- 같은 와이파이: PC 의 집 안 주소(예: 192.168.0.5)로 채팅 창을 연다.
- 밖에서: Tailscale(개인 요금제 무료, 기기 수 제한 없음 - tailscale.com 요금 안내)을 PC 와 휴대폰에 깔면
  PC 의 100.x.x.x 주소로 같은 채팅 창이 열린다. 공유기 포트를 열 필요 없고 연결이 암호화된다.
- 주소에 비밀 키(k=...)가 들어 있어서 그 링크를 가진 기기만 열 수 있다. 링크는 PC 에서만 보여 준다.
"""

from __future__ import annotations

import ipaddress
import socket


def lan_addresses() -> list[tuple[str, str]]:
    """[(주소, 설명)] 집 안 주소와 Tailscale 주소."""
    out = []
    try:
        import psutil

        for name, addrs in psutil.net_if_addrs().items():
            for a in addrs:
                if a.family != socket.AF_INET:
                    continue
                ip = ipaddress.ip_address(a.address)
                if ip.is_loopback or ip.is_link_local:
                    continue
                if ip in ipaddress.ip_network("100.64.0.0/10"):
                    out.append((a.address, f"Tailscale ({name}) - 밖에서"))
                elif ip.is_private:
                    out.append((a.address, f"집 안 네트워크 ({name}) - 같은 와이파이"))
    except Exception:
        pass
    out.sort(key=lambda x: (not x[1].startswith("Tailscale"), x[0]))
    return out


def qr_svg(text: str) -> str:
    """QR 코드 SVG (qrcode, BSD). 없으면 빈 글."""
    try:
        import io

        import qrcode
        import qrcode.image.svg

        img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue().decode("utf-8")
    except Exception:
        return ""
