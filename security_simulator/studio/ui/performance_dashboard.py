"""Live AI Server resource usage and inference measurements by traffic lane."""
from collections import deque
from time import monotonic

from PySide6 import QtWidgets as Qt
import pyqtgraph as pg

from .presentation import card, cpu_percent, label, lane_name, latency_ms, ram_mib, status


class PerformanceDashboard(Qt.QWidget):
    HISTORY_SECONDS = 90
    SERVER = ""

    def __init__(self, scopes, table, fill, *, configured):
        super().__init__()
        self.configured = configured
        self.fill = fill
        self.history = {self.SERVER: deque(maxlen=200)}
        self.last_samples = {}
        self.connected = False
        layout = Qt.QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(label("Toàn bộ AI Server", "sectionTitle"))
        cards = Qt.QHBoxLayout()
        self.overview = []
        for title in ("CPU tổng", "RAM tổng (RSS)", "Lượt dự đoán gần nhất"):
            widget, value = card(title)
            cards.addWidget(widget, 1)
            self.overview.append(value)
        layout.addLayout(cards)
        self.summary = label("", "muted")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        layout.addWidget(label("Hiệu năng theo luồng", "sectionTitle"))
        self.table = table(("Luồng", "CPU dự đoán", "Thay đổi RAM", "Thời gian dự đoán"))
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(Qt.QHeaderView.ResizeMode.Stretch)
        self.table.setFixedHeight(145)
        layout.addWidget(self.table)
        scope_note = label(
            "CPU tính theo chu kỳ đo. RAM theo luồng là thay đổi RSS trong lượt dự đoán, do các luồng dùng chung model.",
            "muted")
        scope_note.setWordWrap(True)
        layout.addWidget(scope_note)

        controls = Qt.QHBoxLayout()
        controls.addWidget(label("Biểu đồ 90 giây gần nhất", "sectionTitle"))
        self.scope = Qt.QComboBox()
        self.scope.addItem("Toàn bộ AI Server", self.SERVER)
        for scope in scopes:
            self.add_scope(scope)
        controls.addStretch()
        controls.addWidget(self.scope)
        layout.addLayout(controls)

        charts = Qt.QHBoxLayout()
        self.plots = []
        for title, unit, color in (("CPU", "%", "#08737b"), ("RAM", "MiB", "#3c5ea0"),
                                   ("Thời gian dự đoán", "ms", "#985817")):
            chart = pg.PlotWidget(background="#ffffff")
            chart.setMinimumHeight(160)
            chart.setTitle(title, color="#274b60", size="11pt")
            chart.setLabel("left", unit, color="#36556a")
            chart.setLabel("bottom", "Giây so với hiện tại", color="#36556a")
            for side in ("left", "bottom"):
                axis = chart.getAxis(side)
                axis.setPen("#8297a8")
                axis.setTextPen("#36556a")
                axis.enableAutoSIPrefix(False)
            chart.setMouseEnabled(x=False, y=False)
            chart.showGrid(x=True, y=True, alpha=.15)
            chart.setXRange(-self.HISTORY_SECONDS, 0, padding=0)
            curve = chart.plot(pen=pg.mkPen(color, width=2), symbol="o", symbolSize=4,
                               symbolBrush=color, symbolPen=None)
            charts.addWidget(chart, 1)
            self.plots.append((chart, curve))
        layout.addLayout(charts, 1)
        self.scope.currentIndexChanged.connect(self.render_charts)
        self.update_snapshot()

    def add_scope(self, scope):
        self.history[scope] = deque(maxlen=200)
        self.scope.addItem(lane_name(scope), scope)

    def append_sample(self, scope, stamp, values):
        if stamp is not None and stamp > self.last_samples.get(scope, -float("inf")):
            self.history[scope].append((stamp, values))
            self.last_samples[scope] = stamp

    def update_snapshot(self, prediction=None):
        now = monotonic()
        server = (prediction or {}).get("server_performance") or {}
        worker = (prediction or {}).get("performance") or {}
        lanes = worker.get("lanes", {})
        live = bool(server)
        if self.connected and not live:
            for scope in self.history:
                self.append_sample(scope, now, None)
        self.connected = live

        total_cpu, total_ram = server.get("cpu_percent"), server.get("rss_bytes")
        last_prediction = worker.get("prediction_seconds")
        self.append_sample(self.SERVER, server.get("sampled_at"), (total_cpu, total_ram, last_prediction))
        for scope, values in lanes.items():
            if scope not in self.history:
                self.add_scope(scope)
            active = values.get("prediction_rows", 0) > 0
            self.append_sample(scope, worker.get("sampled_at"),
                               (values.get("cpu_percent"), values.get("rss_delta_bytes") if active else None,
                                values.get("prediction_seconds") if active else None))
        for scope in self.history:
            if scope != self.SERVER and scope not in lanes and self.last_samples.get(scope) is not None:
                self.append_sample(scope, server.get("sampled_at"), None)

        for widget, value in zip(self.overview, (cpu_percent(total_cpu), ram_mib(total_ram),
                                                 latency_ms(last_prediction)), strict=True):
            widget.setText(value)
        if live:
            message = f"Gồm tiến trình chính và các tiến trình con của AI Server · XGBoost {status(prediction['worker'])}"
        elif not self.configured:
            message = "Chưa cấu hình AI Server."
        elif prediction is None:
            message = "Đang chờ số đo từ AI Server."
        else:
            message = "AI Server chưa gửi số đo tổng. Cần phiên bản AI Server có hỗ trợ số đo hiệu năng."
        self.summary.setText(message)
        rows = []
        for scope in self.history:
            if scope != self.SERVER:
                values = lanes.get(scope, {})
                rows.append((lane_name(scope), cpu_percent(values.get("cpu_percent")),
                             ram_mib(values.get("rss_delta_bytes"), signed=True),
                             latency_ms(values.get("prediction_seconds"))))
        self.fill(self.table, rows)
        self.render_charts()

    def render_charts(self):
        now = monotonic()
        scope = self.scope.currentData()
        for samples in self.history.values():
            while samples and samples[0][0] < now - self.HISTORY_SECONDS:
                samples.popleft()
        samples = self.history[scope]
        self.plots[1][0].setTitle("RAM tổng" if scope == self.SERVER else "Thay đổi RAM",
                                 color="#274b60", size="11pt")
        for index, ((chart, curve), factor) in enumerate(zip(self.plots, (1, 1 / 1024**2, 1000), strict=True)):
            # Cycles without a measurement add no point. Unavailable data breaks the trace.
            stamps, values = [], []
            for stamp, point in samples:
                if point is not None and point[index] is None:
                    continue
                stamps.append(stamp - now)
                values.append(float("nan") if point is None else point[index] * factor)
            curve.setData(stamps, values, connect="finite")
            if not any(point is not None and point[index] is not None for _, point in samples):
                chart.setYRange(0, 1, padding=0)
            else:
                chart.enableAutoRange(axis="y")
