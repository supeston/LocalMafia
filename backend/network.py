import logging
from contextlib import contextmanager
from ipaddress import IPv4Address

from zeroconf import IPVersion, NonUniqueNameException, ServiceInfo, Zeroconf

log = logging.getLogger("mafia")
DOMAIN = "localmafia.local"


@contextmanager
def announce(ip, port):
    """Одно и то же имя сайта для браузера в каждой домашней сети."""
    address = IPv4Address(ip)
    if address.is_loopback:
        yield None
        return
    server = None
    try:
        try:
            server = Zeroconf(interfaces=[ip], ip_version=IPVersion.V4Only)
            info = ServiceInfo("_http._tcp.local.", "LocalMafia._http._tcp.local.",
                               addresses=[address.packed], server=DOMAIN + ".", port=port)
            server.register_service(info, ttl=30)
        except (OSError, NonUniqueNameException, RuntimeError):
            log.debug("Не удалось объявить локальное имя", exc_info=True)
            log.warning("Локальное имя недоступно. Подключайся по IP.")
            yield None
        else:
            yield f"http://{DOMAIN}:{port}"
    finally:
        if server:
            server.close()
