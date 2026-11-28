"""
theme.py

Modern Windows 11-inspired Dark and Light QSS themes for PySide6.
"""

from __future__ import annotations

DARK_QSS = """
QMainWindow, QDialog, QWidget#RootContainer {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QWidget {
    color: #e2e8f0;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
}

QFrame#Sidebar {
    background-color: #111827;
    border-right: 1px solid #1f2937;
}

QLabel#BrandTitle {
    font-size: 15px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#BrandSubtitle {
    font-size: 11px;
    color: #94a3b8;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#NavButton:hover {
    background-color: #1e293b;
    color: #f8fafc;
}

QPushButton#NavButton[active="true"] {
    background-color: #1d4ed8;
    color: #ffffff;
}

QFrame#Card {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 12px;
}

QLabel#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#SectionTitle, QLabel#DialogTitle {
    font-size: 15px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#CardTitle {
    font-size: 12px;
    font-weight: 600;
    color: #94a3b8;
}

QLabel#CardValue {
    font-size: 17px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#MutedText {
    color: #94a3b8;
    font-size: 12px;
}

QLabel#StatusBadge {
    padding: 5px 12px;
    border-radius: 12px;
    font-weight: 700;
    font-size: 12px;
}

QPushButton {
    background-color: #334155;
    color: #f8fafc;
    border: 1px solid #475569;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #475569;
}

QPushButton:disabled {
    background-color: #1e293b;
    color: #64748b;
    border-color: #334155;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    border: 1px solid #3b82f6;
    color: #ffffff;
}

QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#PrimaryButton:disabled {
    background-color: #1e3a8a;
    color: #93c5fd;
    border-color: #1e3a8a;
}

QPushButton#DangerButton {
    background-color: #dc2626;
    border: 1px solid #ef4444;
    color: #ffffff;
}

QPushButton#DangerButton:hover {
    background-color: #b91c1c;
}

QPushButton#DangerButton:disabled {
    background-color: #450a0a;
    color: #fca5a5;
    border-color: #450a0a;
}

QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: #2563eb;
}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #3b82f6;
}

QHeaderView::section {
    background-color: #1e293b;
    color: #cbd5e1;
    border: none;
    border-bottom: 1px solid #334155;
    padding: 6px 8px;
    font-weight: 600;
}

QTableWidget {
    gridline-color: #1e293b;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
}

QScrollBar:vertical {
    background: #0f172a;
    width: 10px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

LIGHT_QSS = """
QMainWindow, QDialog, QWidget#RootContainer {
    background-color: #f1f5f9;
    color: #0f172a;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QWidget {
    color: #0f172a;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
}

QFrame#Sidebar {
    background-color: #ffffff;
    border-right: 1px solid #e2e8f0;
}

QLabel#BrandTitle {
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#BrandSubtitle {
    font-size: 11px;
    color: #64748b;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #475569;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#NavButton:hover {
    background-color: #f1f5f9;
    color: #0f172a;
}

QPushButton#NavButton[active="true"] {
    background-color: #2563eb;
    color: #ffffff;
}

QFrame#Card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}

QLabel#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#SectionTitle, QLabel#DialogTitle {
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#CardTitle {
    font-size: 12px;
    font-weight: 600;
    color: #64748b;
}

QLabel#CardValue {
    font-size: 17px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#MutedText {
    color: #64748b;
    font-size: 12px;
}

QLabel#StatusBadge {
    padding: 5px 12px;
    border-radius: 12px;
    font-weight: 700;
    font-size: 12px;
}

QPushButton {
    background-color: #e2e8f0;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #cbd5e1;
}

QPushButton:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    border: 1px solid #2563eb;
    color: #ffffff;
}

QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#PrimaryButton:disabled {
    background-color: #bfdbfe;
    color: #ffffff;
    border-color: #bfdbfe;
}

QPushButton#DangerButton {
    background-color: #dc2626;
    border: 1px solid #dc2626;
    color: #ffffff;
}

QPushButton#DangerButton:hover {
    background-color: #b91c1c;
}

QPushButton#DangerButton:disabled {
    background-color: #fecaca;
    color: #ffffff;
    border-color: #fecaca;
}

QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: #2563eb;
}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #2563eb;
}

QHeaderView::section {
    background-color: #f8fafc;
    color: #334155;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 6px 8px;
    font-weight: 600;
}

QTableWidget {
    gridline-color: #e2e8f0;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QCheckBox {
    spacing: 8px;
    color: #0f172a;
}

QScrollBar:vertical {
    background: #f1f5f9;
    width: 10px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


def get_stylesheet(theme_name: str) -> str:
    return LIGHT_QSS if (theme_name or "").lower() == "light" else DARK_QSS
