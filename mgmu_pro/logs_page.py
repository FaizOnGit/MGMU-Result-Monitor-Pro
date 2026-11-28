"""
logs_page.py

Dedicated Logs & Monitoring History page with search, level filter,
detail viewer, export, and clear actions.
"""

from __future__ import annotations

from typing import Callable, List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from logger import AppLogger, LogEntry

LEVEL_COLORS = {
    "info": "#94a3b8",
    "success": "#22c55e",
    "warning": "#f59e0b",
    "error": "#ef4444",
}


class LogsPage(QWidget):
    """Logs & History view."""

    def __init__(
        self,
        logger: AppLogger,
        on_export: Callable[[], None],
        on_open_folder: Callable[[], None],
    ) -> None:
        super().__init__()
        self._logger = logger
        self._on_export = on_export
        self._on_open_folder = on_open_folder
        self._entries: List[LogEntry] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        title = QLabel("Logs & Monitoring History")
        title.setObjectName("PageTitle")
        header.addWidget(title)
        header.addStretch(1)

        open_dir_btn = QPushButton("Open Data Folder")
        open_dir_btn.clicked.connect(self._on_open_folder)
        header.addWidget(open_dir_btn)

        export_btn = QPushButton("Export Logs")
        export_btn.clicked.connect(self._on_export)
        header.addWidget(export_btn)

        clear_btn = QPushButton("Clear Logs")
        clear_btn.setObjectName("DangerButton")
        clear_btn.clicked.connect(self._clear_logs)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        # Filter bar
        filter_card = QFrame()
        filter_card.setObjectName("Card")
        filter_layout = QHBoxLayout(filter_card)
        filter_layout.setContentsMargins(12, 10, 12, 10)
        filter_layout.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search logs (e.g. login, result, error, Telegram)...")
        self.search_edit.textChanged.connect(self._apply_filter)
        filter_layout.addWidget(self.search_edit, 1)

        filter_layout.addWidget(QLabel("Level:"))
        self.level_combo = QComboBox()
        self.level_combo.addItems(["All", "Success", "Info", "Warning", "Error"])
        self.level_combo.currentTextChanged.connect(self._apply_filter)
        filter_layout.addWidget(self.level_combo)

        layout.addWidget(filter_card)

        # Table
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Time", "Level", "Category", "Message"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        layout.addWidget(self.table, 1)

        # Detail viewer
        detail_label = QLabel("Selected Event Details")
        detail_label.setObjectName("CardTitle")
        layout.addWidget(detail_label)

        self.detail_box = QPlainTextEdit()
        self.detail_box.setReadOnly(True)
        self.detail_box.setMaximumHeight(90)
        self.detail_box.setPlaceholderText("Select any log row above to inspect full timestamp and details.")
        layout.addWidget(self.detail_box)

        self.reload()

    def reload(self) -> None:
        self._entries = self._logger.live.all()
        self._apply_filter()

    def append_entry(self, entry: LogEntry) -> None:
        self._entries.append(entry)
        if len(self._entries) > 1000:
            self._entries = self._entries[-1000:]
        if self._matches_filter(entry):
            self._insert_row(entry)
            self.table.scrollToBottom()

    def _matches_filter(self, entry: LogEntry) -> bool:
        query = self.search_edit.text().strip().lower()
        level_filter = self.level_combo.currentText().lower()
        if level_filter != "all" and entry.level.lower() != level_filter:
            return False
        if query and query not in entry.message.lower() and query not in entry.category.lower():
            return False
        return True

    def _apply_filter(self) -> None:
        self.table.setRowCount(0)
        for entry in self._entries:
            if self._matches_filter(entry):
                self._insert_row(entry)
        self.table.scrollToBottom()

    def _insert_row(self, entry: LogEntry) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)

        time_item = QTableWidgetItem(entry.full_timestamp)
        time_item.setData(Qt.ItemDataRole.UserRole, entry)

        lvl_item = QTableWidgetItem(entry.level.upper())
        lvl_item.setForeground(QColor(LEVEL_COLORS.get(entry.level, "#94a3b8")))

        cat_item = QTableWidgetItem(entry.category.capitalize())
        msg_item = QTableWidgetItem(entry.message)

        self.table.setItem(row, 0, time_item)
        self.table.setItem(row, 1, lvl_item)
        self.table.setItem(row, 2, cat_item)
        self.table.setItem(row, 3, msg_item)

    def _on_row_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        item = self.table.item(rows[0].row(), 0)
        if item is None:
            return
        entry: LogEntry = item.data(Qt.ItemDataRole.UserRole)
        text = f"[{entry.full_timestamp}] [{entry.level.upper()}] ({entry.category})\n{entry.message}"
        if entry.details:
            text += f"\n\nDetails:\n{entry.details}"
        self.detail_box.setPlainText(text)

    def _clear_logs(self) -> None:
        reply = QMessageBox.question(
            self,
            "Clear Logs",
            "Are you sure you want to clear all monitoring logs?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._logger.clear_logs()
            self._entries.clear()
            self.table.setRowCount(0)
            self.detail_box.clear()
