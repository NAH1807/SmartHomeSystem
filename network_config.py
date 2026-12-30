"""Shared installation addresses for the SmartHome services and desktop clients."""
from dataclasses import dataclass
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
DEFAULT_NETWORK_CONFIG = ROOT / "system.network.json"
DEFAULT_VIDEO_CONFIG = ROOT / "recording_service/config.json"
NETWORK_CONFIG_ENV = "SMARTHOME_NETWORK_CONFIG"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def network_config_path(path=None):
    configured = path or os.environ.get(NETWORK_CONFIG_ENV) or DEFAULT_NETWORK_CONFIG
    return (ROOT / os.path.expandvars(os.fspath(configured))).resolve()


def launcher_network_path(settings):
    configured = os.environ.get(NETWORK_CONFIG_ENV) or settings.get("network_config")
    return network_config_path(configured) if configured else None


def video_network(config_path, path=None):
    if path or os.environ.get(NETWORK_CONFIG_ENV) or Path(config_path).resolve() == DEFAULT_VIDEO_CONFIG:
        return NetworkConfig.read(path)
    return None


def read_video_settings(path, *, network=None):
    config = read_json(path)
    network = network or video_network(path)
    return network.recording_settings(config) if network else config


def checked_port(value):
    if type(value) is not int or not 1 <= value <= 65535:
        raise ValueError("Invalid server port")
    return value


def probe_host(bind):
    return "127.0.0.1" if bind == "0.0.0.0" else bind


def mqtt_endpoint(override, default_host, default_port):
    host, port = override.get("host"), override.get("port")
    return (str(IPv4Address(host)) if host is not None else default_host,
            checked_port(port) if port is not None else default_port)


@dataclass(frozen=True)
class NetworkConfig:
    mqtt_host: str
    mqtt_port: int
    video_bind_host: str
    video_host: str
    video_port: int
    ai_host: str
    ai_bind_host: str
    ai_capture_host: str
    ai_port: int
    ai_interface: str
    gateway_metrics_host: str
    gateway_metrics_port: int
    gateway_mqtt_host: str
    gateway_mqtt_port: int
    appdemo_mqtt_host: str
    appdemo_mqtt_port: int
    camera_streams: dict[str, str]

    @classmethod
    def read(cls, path=None):
        path = network_config_path(path)
        settings = read_json(path)
        try:
            mqtt, video, ai, gateway = (settings[key] for key in ("mqtt", "video", "ai", "xiaozhi"))
            old_host = settings.get("server_host")
            mqtt_host = str(IPv4Address(mqtt.get("host", old_host)))
            mqtt_port = checked_port(mqtt["port"])
            video_bind = str(IPv4Address(video.get("bind_host", video.get("host", old_host))))
            video_host = str(IPv4Address(video.get("host", old_host if video_bind == "0.0.0.0" else video_bind)))
            ai_bind = str(IPv4Address(ai.get("bind_host", ai.get("host", old_host))))
            ai_host = str(IPv4Address(ai.get("host", probe_host(ai_bind))))
            gateway_mqtt_host, gateway_mqtt_port = mqtt_endpoint(gateway.get("mqtt_broker", {}), mqtt_host, mqtt_port)
            appdemo_mqtt_host, appdemo_mqtt_port = mqtt_endpoint(
                settings.get("appdemo", {}).get("mqtt_broker", {}), mqtt_host, mqtt_port)
            interface = ai["interface"]
            if not isinstance(interface, str) or not interface.strip():
                raise ValueError("AI interface must be a nonempty string")
            streams = settings["camera_streams"]
            if not isinstance(streams, dict):
                raise ValueError("camera_streams must map camera IDs to HTTP URLs")
            for camera_id, url in streams.items():
                if not isinstance(url, str):
                    raise ValueError(f"Invalid stream URL for camera {camera_id}")
                endpoint = urlsplit(url)
                if endpoint.scheme not in ("http", "https") or not endpoint.hostname:
                    raise ValueError(f"Invalid stream URL for camera {camera_id}")
                if endpoint.port is not None:
                    checked_port(endpoint.port)
            return cls(
                mqtt_host=mqtt_host, mqtt_port=mqtt_port,
                video_bind_host=video_bind, video_host=video_host,
                video_port=checked_port(video["port"]),
                ai_host=ai_host, ai_bind_host=ai_bind,
                ai_capture_host=str(IPv4Address(ai.get("capture_host", old_host or video_host))),
                ai_port=checked_port(ai["port"]), ai_interface=interface.strip(),
                gateway_metrics_host=str(IPv4Address(gateway.get("host", gateway.get("metrics_host")))),
                gateway_metrics_port=checked_port(gateway["metrics_port"]),
                gateway_mqtt_host=gateway_mqtt_host, gateway_mqtt_port=gateway_mqtt_port,
                appdemo_mqtt_host=appdemo_mqtt_host, appdemo_mqtt_port=appdemo_mqtt_port,
                camera_streams=streams,
            )
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid network settings in {path}: {exc}") from exc

    def recording_settings(self, config):
        cameras = config.get("cameras")
        if not isinstance(cameras, list) or not all(isinstance(camera, dict) for camera in cameras):
            raise ValueError("Video configuration must contain a cameras list")
        cameras = [{**camera, "stream_url": self.camera_streams.get(
            str(camera.get("camera_id", "")).strip(), camera.get("stream_url"))}
            for camera in cameras]
        return {**config, "http_host": self.video_bind_host, "http_port": self.video_port, "cameras": cameras}
