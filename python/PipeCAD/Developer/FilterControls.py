"""Shared search and clear controls for developer dialogs."""

from pathlib import Path

from PythonQt.QtCore import QSize
from PythonQt.QtGui import QIcon, QLineEdit, QPushButton


def create_filter_controls(parent, icons_dir, on_change, placeholder, clear_label, clear_tooltip):
    icons = Path(icons_dir)
    field = QLineEdit(parent)
    field.setPlaceholderText(placeholder)
    field.setFixedHeight(42)
    field.textChanged.connect(on_change)
    search_action = field.addAction(QIcon(str(icons / "search.svg")), QLineEdit.LeadingPosition)
    search_action.triggered.connect(lambda checked=False: field.setFocus())

    clear = QPushButton(clear_label, parent)
    clear.setObjectName("filterClear")
    clear.setFixedHeight(42)
    clear.setIcon(QIcon(str(icons / "filter_clear.svg")))
    clear.setIconSize(QSize(16, 16))
    clear.setToolTip(clear_tooltip)
    clear.clicked.connect(lambda checked=False: field.clear())
    return field, clear
