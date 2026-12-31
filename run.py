"""Двойной щелчок запускает игру. Параметры — python run.py --help."""

import argparse
import importlib.util
import ipaddress
import logging
import logging.handlers
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import webbrowser

HOME = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local" / "share")) / "LocalMafia"
LOG = HOME / "logs" / "game.log"
ROOT = Path(__file__).resolve().parent


def setup_log():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    file = logging.handlers.RotatingFileHandler(LOG, maxBytes=1024 * 1024, backupCount=4, encoding="utf-8")
    file.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(name)s  %(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[file], force=True)
    logging.captureWarnings(True)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "asyncio", "websockets"):
        logging.getLogger(name).setLevel(logging.WARNING)
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    game = logging.getLogger("mafia")
    game.setLevel(logging.DEBUG)
    game.addHandler(console)


def dependencies():
    modules = ("fastapi", "uvicorn", "websockets", "qrcode", "zeroconf")
    if getattr(sys, "frozen", False) or all(importlib.util.find_spec(m) for m in modules):
        return
    import venv
    folder = HOME / f"python{sys.version_info.major}{sys.version_info.minor}"
    exe = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if Path(sys.prefix) == folder:
        raise RuntimeError("Не хватает модулей в окружении игры.")
    if not exe.exists():
        print("Первый запуск · готовлю окружение…", flush=True)
        venv.create(folder, with_pip=True)
    with LOG.open("a", encoding="utf-8") as out:
        subprocess.run([str(exe), "-m", "pip", "install", "--disable-pip-version-check",
                        "--no-input", "-q", "-r", str(ROOT / "requirements.txt")],
                       stdout=out, stderr=out, check=True, timeout=180)
    raise SystemExit(subprocess.call([str(exe), str(Path(__file__).resolve()), *sys.argv[1:]]))


def address():
    local = socket.gethostbyname_ex(socket.gethostname())[2]
    for prefix in ("192.168.", "10.", "172.", ""):
        for ip in local:
            addr = ipaddress.ip_address(ip)
            if ip.startswith(prefix) and addr.is_private and not (addr.is_loopback or addr.is_link_local):
                return ip
    return "127.0.0.1"


def start():
    parser = argparse.ArgumentParser(description="Мафия за одним столом")
    parser.add_argument("--port", type=int, default=8000, help="порт сервера")
    parser.add_argument("--ip", type=ipaddress.IPv4Address, help="адрес сети для QR-кода")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    args = parser.parse_args()
    setup_log()
    dependencies()
    import uvicorn
    from backend.main import app
    from backend.network import announce

    ip = str(args.ip or address())
    with socket.socket() as sock:
        sock.bind(("0.0.0.0", args.port))
        port = sock.getsockname()[1]
        url = app.state.address = f"http://{ip}:{port}"
        print(f"\n  МАФИЯ  ·  Телефоны в той же сети Wi-Fi\n  {url}")
        if ip == "127.0.0.1":
            print("  Локальная сеть не найдена. Укажи --ip для телефонов.")
        print(f"  Журнал  {LOG}\n  Остановить  Ctrl+C\n", flush=True)

        config = uvicorn.Config(app, log_config=None, access_log=False, ws="auto",
                                ws_max_size=4096, ws_ping_interval=12, ws_ping_timeout=12,
                                proxy_headers=False, loop="asyncio", http="h11")
        with announce(ip, port) as stable:
            app.state.stable = stable
            if stable:
                print(f"  Адрес для профиля  {stable}\n", flush=True)
            if not args.no_browser:
                threading.Timer(1, webbrowser.open, args=(f"http://127.0.0.1:{port}",)).start()
            uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    os.environ["PYTHONUTF8"] = "1"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        start()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        logging.exception("Ошибка запуска")
        print(f"Не удалось запустить игру. {exc}\nПодробности в {LOG}")
        if sys.stdin.isatty() and len(sys.argv) == 1:
            input("Нажми Enter, чтобы закрыть окно.")
        sys.exit(1)
