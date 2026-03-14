from __future__ import annotations

import logging
import platform
import socket
import subprocess

from app.config import settings

logger = logging.getLogger(__name__)


def create_magic_packet(mac: str) -> bytes:
    """根据 MAC 地址构造 WOL 魔术包。

    用途：
        生成 Wake-on-LAN 所需的标准广播数据包。
    参数：
        mac: 目标设备的 MAC 地址。
    返回值：
        可直接通过 UDP 广播发送的字节串。
    异常/边界：
        MAC 地址格式非法时抛出 ValueError。
    """
    clean = mac.replace(":", "").replace("-", "").lower()
    if len(clean) != 12 or any(c not in "0123456789abcdef" for c in clean):
        raise ValueError(f"Invalid MAC address: {mac}")
    return bytes.fromhex("ff" * 6 + clean * 16)


def is_host_online() -> bool:
    """检查目标主机当前是否在线。

    用途：
        在开启在线检测时，通过 ping 结果决定是否跳过发送 WOL。
    参数：
        无。
    返回值：
        主机在线返回 True，否则返回 False。
    异常/边界：
        未配置目标主机时直接返回 False；部分设备可能在线但不响应 ping。
    """
    if not settings.target_host:
        return False
    flag = "-n" if platform.system().lower() == "windows" else "-c"
    cmd = ["ping", flag, "1", settings.target_host]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode == 0


def send_wol() -> None:
    """发送 Wake-on-LAN 广播包。

    用途：
        按配置的广播地址、端口和重复次数向目标网段发送 WOL 魔术包。
    参数：
        无。
    返回值：
        无。
    异常/边界：
        MAC 地址非法或网络发送失败时会抛出异常。
    """
    packet = create_magic_packet(settings.mac_address)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for idx in range(settings.wol_repeat_count):
            s.sendto(packet, (settings.broadcast_ip, settings.wol_port))
            logger.info(
                "🚀 已发送 WOL 魔术包（%s/%s）：%s:%s",
                idx + 1,
                settings.wol_repeat_count,
                settings.broadcast_ip,
                settings.wol_port,
            )
