"""Launch Video Server, live AI V2 and Xiaozhi Gateway from JSON configuration."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit

from network_config import NetworkConfig, checked_port, launcher_network_path, probe_host, read_json
from recording_service.service import load_config as load_video_config

ROOT = Path(__file__).resolve().parent
GATEWAY_VARIABLES = {"MQTT_HOST", "MQTT_PORT", "MQTT_USER", "MQTT_PASSWORD", "STATUS_MAX_AGE", "MCP_ENDPOINT"}
ENV_ASSIGNMENT = re.compile(
    r"""\s*\$env:(\w+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'#;]+))\s*(?:#.*)?""",
    re.IGNORECASE,
)
TERMINAL_TITLES = {"video": "Video Server", "ai": "AI Server", "xiaozhi": "Xiaozhi Gateway"}


def path_from(value):
    return (ROOT / os.path.expandvars(value)).resolve()


def read_gateway_variables(path, network=None):
    """Read literal assignments from the gateway's PowerShell startup notes."""
    values = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.lstrip().lower().startswith("$env:"):
            continue
        match = ENV_ASSIGNMENT.fullmatch(line)
        if match is None:
            raise ValueError(f"Invalid environment assignment at {path}:{number}")
        name, *literals = match.groups()
        if name.upper() in GATEWAY_VARIABLES:
            values[name.upper()] = next(value for value in literals if value is not None)
    if network is not None:
        values.update(MQTT_HOST=network.gateway_mqtt_host, MQTT_PORT=str(network.gateway_mqtt_port))
    elif "MQTT_HOST" not in values or "MQTT_PORT" not in values:
        defaults = NetworkConfig.read()
        values.setdefault("MQTT_HOST", defaults.gateway_mqtt_host)
        values.setdefault("MQTT_PORT", str(defaults.gateway_mqtt_port))
    missing = GATEWAY_VARIABLES - values.keys()
    if missing:
        raise ValueError(f"Missing variables in {path}: {', '.join(sorted(missing))}")
    try:
        checked_port(int(values["MQTT_PORT"]))
        int(values["STATUS_MAX_AGE"])
    except ValueError:
        raise ValueError(f"Invalid MQTT_PORT or STATUS_MAX_AGE in {path}") from None
    try:
        endpoint = urlsplit(values["MCP_ENDPOINT"])
        valid_endpoint = endpoint.scheme in ("ws", "wss") and bool(endpoint.hostname)
    except ValueError:
        valid_endpoint = False
    if not valid_endpoint:
        raise ValueError(f"MCP_ENDPOINT must be a WebSocket URL in {path}")
    return values


@dataclass
class Service:
    name: str
    bind: str
    port: int
    route: str
    command: list
    env: dict = field(repr=False)
    artifact: Path | None = None
    cwd: Path = ROOT
    gateway_server: str | None = None

    @property
    def probe_host(self):
        return probe_host(self.bind)

    def probe(self):
        connection = HTTPConnection(self.probe_host, self.port, timeout=1)
        try:
            connection.request("GET", self.route)
            response = connection.getresponse()
            if response.status != 200:
                return None
            data = json.loads(response.read(256 * 1024))
        except (OSError, HTTPException, ValueError):
            return None
        finally:
            connection.close()
        if not isinstance(data, dict):
            return None
        if self.name == "ai":
            ready = (data.get("mode") == "LIVE_V2"
                     and (data.get("worker") == "READY" or data.get("reason") == "MODEL_ARTIFACT_NOT_FOUND")
                     and data.get("capture") in ("ACTIVE", "WAITING_FOR_TRAFFIC"))
            return data if ready else None
        if self.gateway_server is not None:
            servers = data.get("servers")
            matches_gateway = (isinstance(servers, list) and len(servers) == 1 and isinstance(servers[0], dict)
                               and servers[0].get("name") == self.gateway_server
                               and type(servers[0].get("connected")) is bool)
            return data if matches_gateway and data.get("status") in ("ok", "degraded") else None
        return data if all(key in data for key in ("service", "cameras", "ffmpeg_available")) else None

    def verify_port_available(self):
        with socket.socket() as sock:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                sock.bind((self.bind, self.port))
            except OSError as exc:
                raise RuntimeError(f"{self.name}: cannot bind {self.bind}:{self.port}. Check the IP or port owner.") from exc


def get_gateway_service(settings, env, network=None):
    notes = path_from(settings["start_command"])
    variables = read_gateway_variables(notes, network)
    cwd = notes.parent
    scripts = cwd / ".venv/Scripts"
    executable = scripts / "python.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"Xiaozhi Gateway Python executable not found: {executable}")
    config = cwd / "mcp_config.json"
    name = settings["server"]
    server = read_json(config)["mcpServers"].get(name)
    if not isinstance(server, dict) or server.get("disabled"):
        raise ValueError(f"Xiaozhi Gateway server {name!r} must be enabled in {config}")
    port = network.gateway_metrics_port if network else checked_port(settings["metrics_port"])
    bind = network.gateway_metrics_host if network else "127.0.0.1"
    command = [str(executable), "-B", "-m", "mcp2xiaozhi", "--config", str(config),
               "run", name, "--metrics-host", bind, "--metrics-port", str(port)]
    gateway_env = {**env, **variables, "PATH": os.pathsep.join([str(scripts), env.get("PATH", "")])}
    return Service("xiaozhi", bind, port, "/health", command, gateway_env, cwd=cwd, gateway_server=name)


def get_services(settings):
    network_path = launcher_network_path(settings)
    network = NetworkConfig.read(network_path) if network_path else None
    network_args = ["--network-config", str(network_path)] if network_path else []
    video = settings["video"]
    video_config = path_from(video["config"])
    video_settings = load_video_config(video_config, network=network)
    video_port = checked_port(video_settings.get("http_port", 8765))
    video_bind = str(IPv4Address(video_settings.get("http_host", "127.0.0.1")))
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    bin_paths = [str(path_from(p)) for p in video.get("path_entries", [])]
    video_env = {**env, "PATH": os.pathsep.join([*bin_paths, env.get("PATH", "")])}
    video_python = path_from(video["python"])
    if not video_python.is_file():
        raise FileNotFoundError(f"Python executable not found: {video_python}")

    service = Service("video", video_bind, video_port, "/health",
                      [str(video_python), "-B", "-m", "recording_service", "--config", str(video_config),
                       *network_args], video_env)
    services = [service]
    if ai := settings.get("ai"):
        config_path = path_from(ai["config"])
        ai_settings = read_json(config_path)["xgboost_shadow"]
        artifact = path_from(ai_settings["artifact"])
        worker_python = path_from(ai_settings["python"])
        if not worker_python.is_file():
            raise FileNotFoundError(f"AI worker Python executable not found: {worker_python}")
        executable = path_from(ai["python"])
        if not executable.is_file():
            raise FileNotFoundError(f"Python executable not found: {executable}")
        port = network.ai_port if network else checked_port(ai["port"])
        bind = network.ai_bind_host if network else str(IPv4Address(ai.get("bind_host", "127.0.0.1")))
        command = [str(executable), "-B", "-m", "security_ai.live.server", "--config", str(config_path),
                   "--video-config", str(video_config), *network_args]
        if network is None:
            live = ai["live"]
            command.extend(["--host", str(IPv4Address(live["host"])), "--interface", live["interface"],
                            "--port", str(port), "--bind-host", bind])
        services.append(Service("ai", bind, port, "/health", command, env, artifact))
    if gateway := settings.get("xiaozhi"):
        services.append(get_gateway_service(gateway, env, network))
    for index, service in enumerate(services):
        for other in services[:index]:
            if service.port == other.port and (service.bind == other.bind or
                                               "0.0.0.0" in (service.bind, other.bind)):
                raise ValueError(f"The configured {service.name} and {other.name} endpoints conflict")
    return services, video_settings


def verify_video_tools(service, settings):
    for tool in ("ffmpeg", "ffprobe"):
        executable = settings.get(tool + "_path", tool)
        if not shutil.which(executable, path=service.env["PATH"]):
            raise FileNotFoundError(f"{tool} not found. Set video.path_entries in the launcher JSON.")


@contextmanager
def launch_lock(logs):
    import msvcrt

    with (logs / "launcher.lock").open("a+b") as file:
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another server launch is already in progress") from exc
        try:
            yield
        finally:
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def report_started(service, health, *, existing=False):
    stage = "already running" if existing else "ready"
    detail = ""
    if service.gateway_server is not None:
        stage = "already running" if existing else "started"
        detail = (" (Xiaozhi WebSocket connected)" if health["servers"][0]["connected"]
                  else " (waiting for Xiaozhi WebSocket)")
    elif health.get("reason") == "MODEL_ARTIFACT_NOT_FOUND":
        detail = " (capture only; model is missing)" if existing else f" (capture only; missing {service.artifact})"
    print(f"{service.name.upper()} {stage} at {service.probe_host}:{service.port}{detail}", flush=True)


def run_service_console(title, log_path, command):
    import ctypes

    console = ctypes.windll.kernel32
    console.SetConsoleTitleW(ctypes.c_wchar_p(title))
    console.SetConsoleCtrlHandler(None, False)
    print(f"{title} · {log_path}", flush=True)
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    with log_path.open("a", encoding="utf-8", buffering=1) as log:
        try:
            process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        except OSError as error:
            print(error, file=log)
            raise
        with process:
            # The service receives Ctrl+C in this console. Keep draining its shutdown logs.
            signal.signal(signal.SIGINT, lambda *_: None)
            for line in process.stdout:
                log.write(line)
                print(line, end="", flush=True)
            return process.wait()


def start_service(service, log_path, terminals):
    if terminals:
        title = TERMINAL_TITLES[service.name]
        command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "start_servers.py"),
                   "--service-console", title, str(log_path), *service.command]
        return subprocess.Popen(command, cwd=service.cwd, env=service.env,
                                creationflags=subprocess.CREATE_NEW_CONSOLE)
    with log_path.open("ab") as stream:
        return subprocess.Popen(service.command, cwd=service.cwd, env=service.env,
                                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)


def launch(services, video_settings, logs, timeout, *, terminals=False):
    logs.mkdir(parents=True, exist_ok=True)
    with launch_lock(logs):
        pending = []
        for service in services:
            health = service.probe()
            if health is not None:
                report_started(service, health, existing=True)
                continue
            service.verify_port_available()
            if service.name == "video":
                verify_video_tools(service, video_settings)
            pending.append(service)
        children = []
        for service in pending:
            log_path = logs / f"{service.name}.startup.log"
            process = start_service(service, log_path, terminals)
            children.append((service, process, log_path))
        deadline = time.monotonic() + timeout
        failures = []
        while children and time.monotonic() < deadline:
            for item in children[:]:
                service, process, log_path = item
                health = service.probe()
                if health is not None:
                    report_started(service, health)
                elif process.poll() is None:
                    continue
                else:
                    failures.append(f"{service.name} exited ({process.returncode}); see {log_path}")
                children.remove(item)
            if children:
                time.sleep(.25)
        failures += [f"{service.name} startup not confirmed; see {log_path}"
                     for service, _, log_path in children]
        if failures:
            raise RuntimeError("\n".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "servers.launch.json")
    parser.add_argument("--check", action="store_true", help="Validate config and tools without starting processes")
    parser.add_argument("--terminals", action="store_true", help="Open a terminal with live logs for each new service")
    parser.add_argument("--service-console", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.service_console is not None:
            if len(args.service_console) < 3:
                parser.error("--service-console requires a title, log path and command")
            title, log_path, *command = args.service_console
            return run_service_console(title, Path(log_path), command)
        settings = read_json(args.config)
        services, video_settings = get_services(settings)
        timeout = settings.get("startup_timeout_seconds", 45)
        if type(timeout) is not int or not 1 <= timeout <= 300:
            raise ValueError("startup_timeout_seconds must be an integer from 1 to 300")
        if args.check:
            verify_video_tools(services[0], video_settings)
            for service in services:
                print(subprocess.list2cmdline(service.command))
            absent = [service.artifact for service in services if service.artifact is not None and not service.artifact.is_file()]
            for artifact in absent:
                print(f"AI model artifact not found: {artifact}", file=sys.stderr)
            return int(bool(absent))
        launch(services, video_settings, path_from(settings["logs_dir"]), timeout, terminals=args.terminals)
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
