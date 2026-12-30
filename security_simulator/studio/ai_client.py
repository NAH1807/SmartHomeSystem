"""Read the local V2 inference API."""
from dataclasses import dataclass
from http.client import HTTPConnection
from ipaddress import IPv4Address
import json
from pathlib import Path

from network_config import NetworkConfig, launcher_network_path, probe_host, read_json, read_video_settings
from security_ai.live.server import API, operator_token_path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "security_simulator"
RESOURCES = {"health", "overview", "xgboost-shadow", "collector-features", "devices"}


@dataclass
class Deployment:
    settings: dict
    ai_config: dict
    video_config: dict
    host: str
    interface: str
    ai_port: int | None
    broker_port: int
    video_host: str
    video_port: int
    state_path: Path
    poll_seconds: float
    ai_host: str = "127.0.0.1"
    broker_host: str | None = None

    @classmethod
    def read(cls, config):
        opts = read_json(config)
        launcher = read_json(ROOT / opts["launcher"])
        ai = launcher.get("ai")
        network_path = launcher_network_path(launcher)
        network = NetworkConfig.read(network_path) if network_path else None
        video = read_video_settings(ROOT / launcher["video"]["config"], network=network)
        model = read_json(ROOT / ai["config"]) if ai else {}
        state_path = ROOT / opts["state_path"]
        poll_seconds = max(0.5, min(10, float(opts["poll_seconds"])))
        if network is not None:
            return cls(opts, model, video, network.ai_capture_host, network.ai_interface if ai else "",
                       network.ai_port if ai else None, network.mqtt_port, network.video_host, network.video_port,
                       state_path, poll_seconds, ai_host=network.ai_host, broker_host=network.mqtt_host)
        video_host = str(IPv4Address(video["http_host"]))
        host = str(IPv4Address(ai["live"]["host"] if ai else
                              opts.get("observed_host", video_host if video_host != "0.0.0.0" else "127.0.0.1")))
        return cls(opts, model, video, host, ai["live"]["interface"] if ai else "",
                   int(ai["port"]) if ai else None, int(opts.get("broker_port", 1883)),
                   host if video_host == "0.0.0.0" else video_host,
                   int(video["http_port"]), state_path, poll_seconds,
                   ai_host=probe_host(ai.get("bind_host", "127.0.0.1")) if ai else "127.0.0.1")


class AiClient:
    def __init__(self, deployment, token_file=None):
        self.deployment = deployment
        self.token_file = token_file or operator_token_path()

    def get(self, resource):
        if resource not in RESOURCES:
            raise ValueError("Unknown read-only resource")
        if self.deployment.ai_port is None:
            raise ValueError("No live AI runtime is configured")
        token = self.token_file.read_text(encoding="ascii").strip()
        conn = HTTPConnection(self.deployment.ai_host, self.deployment.ai_port, timeout=2)
        try:
            conn.request("GET", API + resource, headers={"Authorization": f"Bearer {token}"})
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(f"AI API {resource}: HTTP {response.status}")
            content = response.read(4 * 1024**2 + 1)
            if len(content) > 4 * 1024**2:
                raise ValueError("AI API response exceeds 4 MiB")
            return json.loads(content)
        finally:
            conn.close()

    def sample(self):
        responses = {name: self.get(name) for name in ("xgboost-shadow", "collector-features", "overview")}
        self.verify_model(responses["xgboost-shadow"])
        return responses

    def verify_model(self, prediction):
        actual = prediction.get("model", {})
        expected = self.deployment.ai_config["xgboost_shadow"]
        for key in ("run_id", "sha256", "feature_order", "window_packets", "benchmark_threshold"):
            if actual.get(key) != expected.get(key):
                raise ValueError(f"Model identity mismatch between launcher config and active API: {key}")
        if expected.get("label_mapping") and actual.get("label_mapping") != expected["label_mapping"]:
            raise ValueError("Active model class labels differ from the launcher configuration")
        if actual.get("idle_thresholds", {}) != expected.get("idle_thresholds", {}):
            raise ValueError("Applied idle thresholds differ from launcher configuration")
