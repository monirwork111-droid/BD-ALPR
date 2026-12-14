"""Desktop Live Recognition workflow page backed by the authenticated local API."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Callable


def create_live_recognition_page(parent=None):
    """Build a non-blocking media upload, pipeline-run and persisted-history page."""
    try:
        from PySide6.QtCore import QThread, Signal, Qt
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import (
            QFileDialog,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QPushButton,
            QPlainTextEdit,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:
        raise RuntimeError("The Live Recognition page requires PySide6.") from exc

    from bdalpr.desktop.api_client import LocalApiClient

    class _Task(QThread):
        succeeded = Signal(object)
        failed = Signal(str)

        def __init__(self, operation: Callable[[], object], parent=None) -> None:
            super().__init__(parent)
            self._operation = operation

        def run(self) -> None:
            try:
                self.succeeded.emit(self._operation())
            except Exception as exc:
                self.failed.emit(str(exc))

    class LiveRecognitionPage(QWidget):
        task_finished = Signal()

        def __init__(self, page_parent=None) -> None:
            super().__init__(page_parent)
            self._selected_path: Path | None = None
            self._task: _Task | None = None
            self._last_run_id: str | None = None
            self._pending_frame_preview = False
            self._pending_stage_preview = False

            layout = QVBoxLayout(self)
            heading = QLabel("Live Recognition — Media Workflow")
            heading.setStyleSheet("font-size: 18px; font-weight: 600;")
            layout.addWidget(heading)

            notice = QLabel(
                "This page uploads source media, creates a persisted run and displays all 14 stage "
                "results. The current default pipeline has no trained detection/OCR models, so it "
                "will honestly report not_implemented/skipped; it does not recognize a plate yet."
            )
            notice.setWordWrap(True)
            layout.addWidget(notice)

            endpoint_row = QHBoxLayout()
            endpoint_row.addWidget(QLabel("Local API"))
            self._endpoint = QLineEdit("http://127.0.0.1:8765")
            self._endpoint.setPlaceholderText("http://127.0.0.1:8765")
            endpoint_row.addWidget(self._endpoint, 1)
            endpoint_row.addWidget(QLabel("Optional API token"))
            self._token = QLineEdit()
            self._token.setEchoMode(QLineEdit.EchoMode.Password)
            self._token.setPlaceholderText("Uses current user's Credential Manager when blank")
            self._token.setToolTip("Token is used for this session only and is never saved in settings.")
            endpoint_row.addWidget(self._token, 1)
            layout.addLayout(endpoint_row)

            media_row = QHBoxLayout()
            self._choose_button = QPushButton("Choose image/video")
            self._choose_button.clicked.connect(self._choose_media)
            media_row.addWidget(self._choose_button)
            self._selected_label = QLabel("No media selected.")
            self._selected_label.setWordWrap(True)
            media_row.addWidget(self._selected_label, 1)
            self._run_button = QPushButton("Upload and run pipeline")
            self._run_button.setEnabled(False)
            self._run_button.clicked.connect(self._process_media)
            media_row.addWidget(self._run_button)
            self._sample_button = QPushButton("Sample video frames")
            self._sample_button.setEnabled(False)
            self._sample_button.clicked.connect(self._sample_video_frames)
            media_row.addWidget(self._sample_button)
            layout.addLayout(media_row)

            history_row = QHBoxLayout()
            history_row.addWidget(QLabel("Saved runs"))
            self._refresh_button = QPushButton("Refresh history")
            self._refresh_button.clicked.connect(self._refresh_history)
            history_row.addWidget(self._refresh_button)
            self._open_button = QPushButton("Open selected run")
            self._open_button.clicked.connect(self._open_selected_run)
            self._open_button.setEnabled(False)
            history_row.addWidget(self._open_button)
            history_row.addStretch(1)
            layout.addLayout(history_row)

            self._history = QTableWidget(0, 5)
            self._history.setHorizontalHeaderLabels(
                ["Run ID", "Status", "Media", "Created", "Pipeline"]
            )
            self._history.setColumnWidth(0, 245)
            self._history.horizontalHeader().setStretchLastSection(True)
            self._history.itemSelectionChanged.connect(
                lambda: self._open_button.setEnabled(bool(self._history.selectedItems()))
            )
            layout.addWidget(self._history, 1)

            self._status = QLabel("Start the local API with 'bd-alpr-api' after configuring PostgreSQL.")
            self._status.setWordWrap(True)
            layout.addWidget(self._status)

            self._stages = QTableWidget(0, 6)
            self._stages.setHorizontalHeaderLabels(
                ["Stage", "Status", "Confidence", "Quality", "Time (ms)", "Model"]
            )
            self._stages.horizontalHeader().setStretchLastSection(True)
            self._stages.itemSelectionChanged.connect(self._preview_selected_stage)
            layout.addWidget(self._stages, 2)
            self._stage_preview = QLabel(
                "Select a completed stage with visual evidence to inspect its overlay."
            )
            self._stage_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._stage_preview.setMinimumHeight(220)
            self._stage_preview.setWordWrap(True)
            layout.addWidget(self._stage_preview, 2)

            self._frames = QTableWidget(0, 5)
            self._frames.setHorizontalHeaderLabels(
                ["Frame", "Timestamp (ms)", "Dimensions", "SHA-256", "Stored asset"]
            )
            self._frames.horizontalHeader().setStretchLastSection(True)
            self._frames.itemSelectionChanged.connect(self._preview_selected_frame)
            layout.addWidget(self._frames, 1)
            self._frame_preview = QLabel("Select a sampled frame to preview its stored image.")
            self._frame_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._frame_preview.setMinimumHeight(180)
            self._frame_preview.setWordWrap(True)
            layout.addWidget(self._frame_preview)

            self._details = QPlainTextEdit()
            self._details.setReadOnly(True)
            self._details.setPlaceholderText(
                "Select a saved run to inspect stage outputs, warnings, errors and metrics."
            )
            layout.addWidget(self._details, 2)

        def is_busy(self) -> bool:
            return self._task is not None and self._task.isRunning()

        def _client(self) -> LocalApiClient:
            token = self._token.text().strip() or None
            return LocalApiClient(base_url=self._endpoint.text().strip(), token=token)

        def _choose_media(self) -> None:
            filename, _ = QFileDialog.getOpenFileName(
                self,
                "Select source image or video",
                "",
                "Supported media (*.jpg *.jpeg *.png *.webp *.gif *.mp4 *.avi);;All files (*.*)",
            )
            if not filename:
                return
            self._selected_path = Path(filename)
            self._selected_label.setText(
                f"{self._selected_path.name} ({self._selected_path.stat().st_size:,} bytes)"
            )
            self._run_button.setEnabled(True)
            self._sample_button.setEnabled(self._selected_path.suffix.lower() in {".mp4", ".avi"})

        def _set_busy(self, busy: bool, message: str) -> None:
            self._choose_button.setEnabled(not busy)
            self._run_button.setEnabled(not busy and self._selected_path is not None)
            is_video = self._selected_path is not None and self._selected_path.suffix.lower() in {".mp4", ".avi"}
            self._sample_button.setEnabled(not busy and is_video)
            self._refresh_button.setEnabled(not busy)
            self._open_button.setEnabled(not busy and bool(self._history.selectedItems()))
            self._status.setText(message)

        def _start_task(self, operation: Callable[[], object], on_success, label: str) -> None:
            if self._task is not None and self._task.isRunning():
                return
            self._set_busy(True, label)
            task = _Task(operation, self)
            self._task = task
            task.succeeded.connect(on_success)
            task.failed.connect(self._task_failed)
            task.finished.connect(self._task_finished)
            task.start()

        def _task_failed(self, message: str) -> None:
            self._set_busy(False, f"Workflow failed: {message}")

        def _task_finished(self) -> None:
            task = self._task
            self._task = None
            if task is not None:
                task.deleteLater()
            self._set_busy(False, self._status.text())
            if self._pending_stage_preview:
                self._pending_stage_preview = False
                self._preview_selected_stage()
            if self._pending_frame_preview:
                self._pending_frame_preview = False
                self._preview_selected_frame()
            self.task_finished.emit()

        def _process_media(self) -> None:
            if self._selected_path is None:
                return
            path = self._selected_path
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start_task(
                lambda: LocalApiClient(base_url=endpoint, token=token).process_media(path),
                self._show_run,
                "Uploading media and executing the 14-stage workflow...",
            )

        def _sample_video_frames(self) -> None:
            if self._selected_path is None or self._selected_path.suffix.lower() not in {".mp4", ".avi"}:
                return
            path = self._selected_path
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start_task(
                lambda: LocalApiClient(base_url=endpoint, token=token).process_video_frames(path),
                self._show_sampled_frames,
                "Uploading video, decoding bounded frames and saving derived assets...",
            )

        def _show_sampled_frames(self, payload: dict) -> None:
            frames = payload.get("frames", [])
            self._frames.setRowCount(len(frames))
            for row, frame in enumerate(frames):
                dimensions = f"{frame.get('width', '?')} × {frame.get('height', '?')}"
                values = [
                    frame.get("frame_index", ""),
                    frame.get("timestamp_ms"),
                    dimensions,
                    frame.get("sha256", ""),
                    frame.get("relative_path", ""),
                ]
                for column, value in enumerate(values):
                    item = QTableWidgetItem("—" if value is None else str(value))
                    if column == 4:
                        item.setData(Qt.ItemDataRole.UserRole, frame.get("asset_id"))
                    self._frames.setItem(row, column, item)
            if frames:
                self._frames.setCurrentCell(0, 0)
                self._pending_frame_preview = True
            self._status.setText(
                f"Video sampling completed: {len(frames)} derived frame asset(s) registered. "
                "This is frame extraction, not ALPR inference."
            )
            self._details.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))

        def _preview_selected_stage(self) -> None:
            selected = self._stages.selectedItems()
            if not selected:
                return
            row = selected[0].row()
            stage_item = self._stages.item(row, 0)
            status_item = self._stages.item(row, 1)
            if stage_item is None or status_item is None:
                return
            status = status_item.text().strip().lower()
            evidence = stage_item.data(Qt.ItemDataRole.UserRole)
            if not isinstance(evidence, dict) or not evidence:
                self._stage_preview.setPixmap(QPixmap())
                self._stage_preview.setText(
                    f"No visual evidence for {stage_item.text()} ({status}). "
                    "No detection overlay is generated for this stage."
                )
                return
            if status not in {"completed", "review_required"}:
                self._stage_preview.setPixmap(QPixmap())
                self._stage_preview.setText(
                    f"Visual evidence is blocked for stage status '{status}'."
                )
                return
            if self.is_busy():
                self._pending_stage_preview = True
                return
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None

            def load_overlay() -> bytes:
                from PIL import Image
                from bdalpr.pipeline.visualization import (
                    StageVisualization,
                    render_stage_overlay,
                )

                asset_id = evidence.get("image_asset_id")
                if not isinstance(asset_id, str):
                    raise ValueError("Stage evidence has no registered image asset UUID.")
                content = LocalApiClient(base_url=endpoint, token=token).get_asset_content(asset_id)
                digest = hashlib.sha256(content).hexdigest()
                visualization = StageVisualization.from_mapping(evidence)
                if digest != visualization.image_sha256:
                    raise ValueError("Stored preview image SHA-256 does not match stage evidence.")
                with Image.open(io.BytesIO(content)) as source:
                    source.load()
                    rendered = render_stage_overlay(
                        source,
                        visualization,
                        image_sha256=digest,
                    )
                output = io.BytesIO()
                rendered.save(output, format="PNG", optimize=True)
                return output.getvalue()

            self._start_task(
                load_overlay,
                self._show_stage_preview,
                f"Loading visual evidence for {stage_item.text()}...",
            )

        def _show_stage_preview(self, content: bytes) -> None:
            pixmap = QPixmap()
            if not pixmap.loadFromData(content, "PNG"):
                self._stage_preview.setPixmap(QPixmap())
                self._stage_preview.setText("The stage overlay could not be decoded.")
                return
            self._stage_preview.setText("")
            self._stage_preview.setPixmap(
                pixmap.scaled(
                    self._stage_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

        def _preview_selected_frame(self) -> None:
            selected = self._frames.selectedItems()
            if not selected:
                return
            row = selected[0].row()
            asset_item = self._frames.item(row, 4)
            asset_id = asset_item.data(Qt.ItemDataRole.UserRole) if asset_item else None
            if not asset_id:
                return
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start_task(
                lambda: LocalApiClient(base_url=endpoint, token=token).get_asset_content(asset_id),
                self._show_frame_preview,
                f"Loading sampled frame {self._frames.item(row, 0).text()}...",
            )

        def _show_frame_preview(self, content: bytes) -> None:
            pixmap = QPixmap()
            if not pixmap.loadFromData(content):
                self._frame_preview.setText("The stored asset could not be decoded for preview.")
                return
            self._frame_preview.setPixmap(
                pixmap.scaled(
                    self._frame_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

        def _refresh_history(self) -> None:
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start_task(
                lambda: LocalApiClient(base_url=endpoint, token=token).list_runs(limit=50),
                self._show_history,
                "Loading persisted run history...",
            )

        def _show_history(self, payload: dict) -> None:
            runs = payload.get("runs", [])
            self._history.setRowCount(len(runs))
            for row, run in enumerate(runs):
                values = [
                    run.get("id", ""),
                    run.get("status", ""),
                    run.get("relative_path", ""),
                    run.get("created_at", ""),
                    run.get("pipeline_version", ""),
                ]
                for column, value in enumerate(values):
                    self._history.setItem(row, column, QTableWidgetItem(str(value)))
            self._status.setText(f"Loaded {len(runs)} saved run(s).")
            self._stages.setRowCount(0)
            self._stage_preview.setPixmap(QPixmap())
            self._stage_preview.setText(
                "Select a completed stage with visual evidence to inspect its overlay."
            )
            self._details.clear()

        def _open_selected_run(self) -> None:
            selected = self._history.selectedItems()
            if not selected:
                return
            run_id = self._history.item(selected[0].row(), 0).text()
            endpoint = self._endpoint.text().strip()
            token = self._token.text().strip() or None
            self._start_task(
                lambda: LocalApiClient(base_url=endpoint, token=token).get_run(run_id),
                self._show_run,
                f"Loading run {run_id}...",
            )

        def _show_run(self, payload: dict) -> None:
            self._last_run_id = payload.get("id")
            stages = payload.get("stages", [])
            self._stages.setRowCount(len(stages))
            for row, stage in enumerate(stages):
                values = [
                    stage.get("module_key", ""),
                    stage.get("status", ""),
                    stage.get("confidence"),
                    stage.get("quality"),
                    stage.get("processing_ms"),
                    stage.get("model_version"),
                ]
                for column, value in enumerate(values):
                    display = "—" if value is None else str(value)
                    item = QTableWidgetItem(display)
                    if column == 0:
                        item.setData(Qt.ItemDataRole.UserRole, stage.get("data", {}).get("visualization"))
                    self._stages.setItem(row, column, item)
            self._stage_preview.setPixmap(QPixmap())
            self._stage_preview.setText(
                "Select a completed stage with visual evidence to inspect its overlay."
            )
            if stages:
                self._stages.setCurrentCell(0, 0)
            status = payload.get("status", "unknown")
            self._status.setText(
                f"Run {self._last_run_id or 'unknown'} — {status}. "
                f"{len(stages)} persisted stage record(s)."
            )
            self._details.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))
            if self._last_run_id and self._history.findItems(
                self._last_run_id, Qt.MatchFlag.MatchExactly
            ):
                return
            asset = payload.get("asset", {})
            values = [
                self._last_run_id or "",
                status,
                asset.get("relative_path", ""),
                payload.get("created_at", ""),
                payload.get("pipeline_version", ""),
            ]
            self._history.insertRow(0)
            for column, value in enumerate(values):
                self._history.setItem(0, column, QTableWidgetItem(str(value or "")))

    return LiveRecognitionPage(parent)
