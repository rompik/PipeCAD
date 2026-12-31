"""Load the application-wide Qt stylesheet from the PipeCAD installation."""

from pathlib import Path

from PythonQt.QtCore import QCoreApplication
from PythonQt.QtGui import QApplication


def load_style():
    path = Path(QCoreApplication.applicationDirPath()) / "data" / "pipecad.qss"
    return path.read_text(encoding="utf-8-sig")


def apply_widget_style(widget):
    widget.setStyleSheet(load_style())


def apply_style():
    style = load_style()
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("The PipeCAD application is not available.")
    existing = str(app.styleSheet)
    app.setStyleSheet(existing + "\n" + style if existing else style)
