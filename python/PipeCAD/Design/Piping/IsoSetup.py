"""Edit the installed IsoAlgo options without substituting built-in defaults."""

import copy
import json
import math
import os
import tempfile

from PythonQt.QtCore import QCoreApplication
from PythonQt.QtGui import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout,
    QFileDialog, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from PipeCAD.GUI import MainWindow


_VALUE_FIELD_WIDTH = 200
_SHEET_SIZE_PRESETS = (
    ("A1 (841 x 594 mm)", 1, 841, 594),
    ("A2 (594 x 420 mm)", 2, 594, 420),
    ("A3 (420 x 297 mm)", 3, 420, 297),
    ("A4 (297 x 210 mm)", 4, 297, 210),
)


def _reject_constant(value):
    raise ValueError("Invalid JSON number: " + value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Invalid JSON number: " + value)
    return number


def _parse_json(text):
    return json.loads(
        text, object_pairs_hook=_unique_object, parse_constant=_reject_constant,
        parse_float=_finite_float,
    )


def _parse_options(text):
    options = _parse_json(text)
    if not isinstance(options, dict):
        raise ValueError("The options file must contain a JSON object.")
    return options


def _read_options(path):
    with open(path, "rb") as file:
        content = file.read()
    return content, _parse_options(content.decode("utf-8-sig"))


def _parse_value(text, old):
    if isinstance(old, str):
        return text
    value = _parse_json(text.strip())
    if old is None:
        if value is not None:
            raise ValueError("This value must be null.")
    elif isinstance(old, bool):
        if not isinstance(value, bool):
            raise ValueError("Enter true or false.")
    elif isinstance(old, int):
        if type(value) is not int:
            raise ValueError("Enter an integer.")
    elif isinstance(old, float):
        if type(value) not in (int, float):
            raise ValueError("Enter a finite number.")
        try:
            value = float(value)
        except OverflowError:
            raise ValueError("Enter a finite number.")
        if not math.isfinite(value):
            raise ValueError("Enter a finite number.")
    else:
        raise ValueError("Select an individual value to edit.")
    return value


def _value_at(options, path):
    value = options
    for key in path:
        value = value[key]
    return value


def _set_value(options, path, value):
    _value_at(options, path[:-1])[path[-1]] = value


def _same_path(left, right):
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))


def _format_table_value(value):
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _parse_table_value(text, old):
    if isinstance(old, (dict, list)):
        value = _parse_json(text.strip())
        if not isinstance(value, type(old)):
            raise ValueError("Enter a JSON " + ("object." if isinstance(old, dict) else "array."))
        return value
    return _parse_value(text, old)


def _write_options(path, original_content, options):
    if original_content is None:
        if os.path.exists(path):
            raise ValueError("The configuration file was created externally. Reload it before saving.")
    else:
        with open(path, "rb") as file:
            if file.read() != original_content:
                raise ValueError("The options file was changed externally. Reload it before saving.")
    data = (json.dumps(options, indent=4, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(os.path.abspath(path)), delete=False) as file:
            temporary = file.name
            file.write(data)
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            os.unlink(temporary)
    return data


class IsoSetupDialog(QDialog):
    def __init__(self, parent=None, option_path=None):
        QDialog.__init__(self, parent)
        self.option_path = option_path or os.path.join(
            QCoreApplication.applicationDirPath(), "IsoAlgo", "IsoAlgo.opt",
        )
        self.options = {}
        self.original = {}
        self.original_content = b""
        self.sections = []
        self.current_section = -1
        self.changing_section = False
        self.fields = []
        self.tables = []
        self.setWindowTitle(self.tr("Isometrics Setup"))
        self.resize(800, 600)
        self.setupUi()

    def tr(self, text, comment=None):
        return QCoreApplication.translate(self.__class__.__name__, text, comment)

    def setupUi(self):
        layout = QVBoxLayout(self)
        path_row = QHBoxLayout()
        self.pathLabel = QLabel(self.option_path.replace("/", os.sep), self)
        path_row.addWidget(self.pathLabel, 1)
        self.chooseFileButton = QPushButton(self.tr("Choose configuration..."), self)
        self.chooseFileButton.clicked.connect(self.chooseOptionFile)
        path_row.addWidget(self.chooseFileButton)
        layout.addLayout(path_row)
        content = QHBoxLayout()
        self.sectionList = QListWidget(self)
        self.sectionList.setMaximumWidth(200)
        self.sectionList.currentRowChanged.connect(self.sectionChanged)
        content.addWidget(self.sectionList)
        self.scrollArea = QScrollArea(self)
        self.scrollArea.setWidgetResizable(True)
        content.addWidget(self.scrollArea, 1)
        layout.addLayout(content)
        buttons = QHBoxLayout()
        self.saveButton = QPushButton(self.tr("Save"), self)
        self.saveButton.clicked.connect(self.accept)
        buttons.addWidget(self.saveButton)
        self.saveAsButton = QPushButton(self.tr("Save as..."), self)
        self.saveAsButton.clicked.connect(self.saveAs)
        buttons.addWidget(self.saveAsButton)
        buttons.addStretch(1)
        self.cancelButton = QPushButton(self.tr("Cancel"), self)
        self.cancelButton.clicked.connect(lambda checked=False: self.reject())
        buttons.addWidget(self.cancelButton)
        layout.addLayout(buttons)

    def load(self, option_path=None):
        selected_path = option_path or self.option_path
        try:
            content, options = _read_options(selected_path)
        except (OSError, UnicodeError, ValueError) as exc:
            QMessageBox.critical(self, self.tr("Isometrics Setup"), str(exc))
            return False
        self.option_path = selected_path
        self.pathLabel.setText(self.option_path.replace("/", os.sep))
        self.original_content = content
        self.options = options
        self.original = copy.deepcopy(options)
        self._refresh_sections()
        return True

    def chooseOptionFile(self):
        result = QFileDialog.getOpenFileName(
            self, self.tr("Select isometric configuration"), self.option_path,
            self.tr("Configuration files (*.opt *.json);;All files (*)"),
        )
        selected_path = result[0] if isinstance(result, tuple) else result
        if not selected_path:
            return
        if not self._collect_fields():
            return
        if json.dumps(self.options, ensure_ascii=False) != json.dumps(
            self.original, ensure_ascii=False
        ):
            answer = QMessageBox.question(
                self, self.tr("Isometrics Setup"),
                self.tr("Discard unsaved changes and load the selected configuration?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.load(str(selected_path))

    def saveAs(self):
        if not self._collect_fields():
            return
        result = QFileDialog.getSaveFileName(
            self, self.tr("Select configuration save file"), self.option_path,
            self.tr("Configuration files (*.opt *.json);;All files (*)"),
        )
        selected_path = result[0] if isinstance(result, tuple) else result
        if not selected_path:
            return
        selected_path = str(selected_path)
        if _same_path(selected_path, self.option_path):
            content = self.original_content
        else:
            try:
                with open(selected_path, "rb") as file:
                    content = file.read()
            except FileNotFoundError:
                content = None
            except OSError as exc:
                QMessageBox.critical(self, self.tr("Isometrics Setup"), str(exc))
                return
        if self._save_options(selected_path, content):
            QDialog.accept(self)

    def _refresh_sections(self):
        self.changing_section = True
        self.sectionList.clear()
        self.sections = []
        self.fields = []
        self.tables = []
        general = [
            key for key, value in self.options.items()
            if not isinstance(value, (dict, list))
        ]
        if general:
            self.sections.append(general)
            self.sectionList.addItem(self.tr("General"))
        for key, value in self.options.items():
            if isinstance(value, (dict, list)):
                self.sections.append(key)
                self.sectionList.addItem(key)
        self.current_section = -1
        self.changing_section = False
        if self.sections:
            self.sectionList.setCurrentRow(0)
        else:
            self._show_section()

    def sectionChanged(self, row):
        if self.changing_section:
            return
        if not self._collect_fields():
            self.changing_section = True
            self.sectionList.setCurrentRow(self.current_section)
            self.changing_section = False
            return
        self.current_section = row
        self._show_section()

    def _show_section(self):
        self.fields = []
        self.tables = []
        page = QWidget(self.scrollArea)
        layout = QVBoxLayout(page)
        if 0 <= self.current_section < len(self.sections):
            section = self.sections[self.current_section]
            if isinstance(section, list):
                for key in section:
                    self._add_option(layout, key, self.options[key], [key])
            else:
                self._add_option(layout, section, self.options[section], [section])
        layout.addStretch(1)
        self.scrollArea.setWidget(page)

    def _add_option(self, layout, name, value, path, depth=0, remove_path=None):
        row = QHBoxLayout()
        row.addSpacing(depth * 16)
        label = QLabel(str(name))
        row.addWidget(label)
        if remove_path is not None:
            remove = QPushButton(self.tr("Remove"))
            remove.clicked.connect(
                lambda checked=False, item_path=tuple(remove_path): self.removeItem(item_path)
            )
            row.addWidget(remove)

        if (
            isinstance(value, list) and value and any(value)
            and all(isinstance(item, dict) for item in value)
        ):
            self._add_record_table(layout, row, value, path)
            return

        if isinstance(value, (dict, list)):
            label.setStyleSheet("font-weight: bold;")
            row.addStretch(1)
            layout.addLayout(row)
            if isinstance(value, dict):
                for key, child in value.items():
                    self._add_option(layout, key, child, path + [key], depth + 1)
                if path == ["SheetLayout", "DwgSize"]:
                    self._add_sheet_size_picker(layout, value, path, depth + 1)
            else:
                for index, child in enumerate(value):
                    self._add_option(
                        layout, str(index + 1), child, path + [index], depth + 1,
                        remove_path=path + [index],
                    )
                add = QPushButton(self.tr("Add Array Item"))
                add.clicked.connect(
                    lambda checked=False, array_path=tuple(path): self.addItem(array_path)
                )
                add_row = QHBoxLayout()
                add_row.addSpacing((depth + 1) * 16)
                add_row.addWidget(add)
                add_row.addStretch(1)
                layout.addLayout(add_row)
            return

        if isinstance(value, bool):
            widget = QCheckBox()
            widget.setChecked(value)
        elif value is None:
            widget = QLabel("null")
        elif isinstance(value, str) and "\n" in value:
            widget = QPlainTextEdit()
            widget.setPlainText(value)
            widget.setMaximumHeight(100)
        else:
            widget = QLineEdit()
            widget.setText(str(value))
        widget.setFixedWidth(_VALUE_FIELD_WIDTH)
        row.addStretch(1)
        row.addWidget(widget)
        layout.addLayout(row)
        if value is not None:
            self.fields.append((path, value, widget))

    def _add_sheet_size_picker(self, layout, size, path, depth):
        if type(size.get("Index")) is not int or any(
            type(size.get(key)) not in (int, float) for key in ("Width", "Height")
        ):
            return
        fields = {
            field_path[-1]: widget
            for field_path, _, widget in self.fields
            if field_path[:-1] == path and field_path[-1] in ("Index", "Width", "Height")
        }
        if len(fields) != 3:
            return
        row = QHBoxLayout()
        row.addSpacing(depth * 16)
        row.addWidget(QLabel(self.tr("Standard sheet size")))
        picker = QComboBox()
        picker.addItem(self.tr("Custom / no preset"))
        for label, _, _, _ in _SHEET_SIZE_PRESETS:
            picker.addItem(label)
        picker.setToolTip(self.tr(
            "A standard size sets Index, Width and Height in millimetres."
        ))
        picker.setFixedWidth(_VALUE_FIELD_WIDTH)
        index = 2 if size["Index"] == 0 else size["Index"]
        if 1 <= index <= len(_SHEET_SIZE_PRESETS):
            _, _, width, height = _SHEET_SIZE_PRESETS[index - 1]
            if (size["Width"], size["Height"]) in ((0, 0), (width, height)):
                picker.setCurrentIndex(index)
        for widget in fields.values():
            widget.textChanged.connect(lambda text, combo=picker: combo.setCurrentIndex(0))
        picker.activated.connect(
            lambda *args, combo=picker, controls=fields:
                self._apply_sheet_size(combo.currentIndex, combo, controls)
        )
        row.addStretch(1)
        row.addWidget(picker)
        layout.addLayout(row)

    def _apply_sheet_size(self, selected, picker, fields):
        if not 1 <= selected <= len(_SHEET_SIZE_PRESETS):
            return
        _, index, width, height = _SHEET_SIZE_PRESETS[selected - 1]
        fields["Index"].setText(str(index))
        fields["Width"].setText(str(width))
        fields["Height"].setText(str(height))
        picker.setCurrentIndex(selected)

    def _add_record_table(self, layout, title_row, records, path):
        columns = []
        for record in records:
            for key in record:
                if key not in columns:
                    columns.append(key)
        title_row.addStretch(1)
        layout.addLayout(title_row)

        table = QTableWidget(len(records), len(columns), self.scrollArea)
        table.setHorizontalHeaderLabels([str(column) for column in columns])
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setEditTriggers(QAbstractItemView.AllEditTriggers)
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        for row_index, record in enumerate(records):
            for column_index, column in enumerate(columns):
                if column in record:
                    item = QTableWidgetItem(_format_table_value(record[column]))
                    table.setItem(row_index, column_index, item)
        layout.addWidget(table)
        self.tables.append((path, table, copy.deepcopy(records), columns))

        actions = QHBoxLayout()
        add = QPushButton(self.tr("Add row"))
        add.setToolTip(self.tr("A new row is copied from the selected row."))
        add.clicked.connect(
            lambda checked=False, array_path=tuple(path), widget=table:
                self.addTableRow(array_path, widget)
        )
        remove = QPushButton(self.tr("Remove row"))
        remove.clicked.connect(
            lambda checked=False, array_path=tuple(path), widget=table:
                self.removeTableRow(array_path, widget)
        )
        move_up = QPushButton(self.tr("Move up"))
        move_up.clicked.connect(
            lambda checked=False, array_path=tuple(path), widget=table:
                self.moveTableRow(array_path, widget, -1)
        )
        move_down = QPushButton(self.tr("Move down"))
        move_down.clicked.connect(
            lambda checked=False, array_path=tuple(path), widget=table:
                self.moveTableRow(array_path, widget, 1)
        )
        for button in (add, remove, move_up, move_down):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

    def _collect_fields(self):
        path = ()
        try:
            values = []
            for path, old, widget in self.fields:
                if isinstance(old, bool):
                    value = bool(widget.checked)
                else:
                    text = widget.plainText if isinstance(old, str) and "\n" in old else widget.text
                    value = _parse_value(str(text), old)
                values.append((path, value))
            table_values = []
            for table_path, table, original_rows, columns in getattr(self, "tables", []):
                path = table_path
                records = []
                for row_index in range(table.rowCount):
                    record = copy.deepcopy(original_rows[row_index])
                    for column_index, column in enumerate(columns):
                        path = tuple(table_path) + (row_index, column)
                        item = table.item(row_index, column_index)
                        text = "" if item is None else str(item.text())
                        if column in record:
                            value = _parse_table_value(text, record[column])
                            record[column] = value
                        elif text:
                            record[column] = text
                    records.append(record)
                table_values.append((table_path, records))
        except (TypeError, ValueError) as exc:
            label = " / ".join(str(part) for part in path)
            message = label + ": " + str(exc) if label else str(exc)
            QMessageBox.critical(self, self.tr("Isometrics Setup"), message)
            return False
        for path, value in values:
            _set_value(self.options, path, value)
        for path, records in table_values:
            _set_value(self.options, path, records)
        return True

    def addItem(self, path):
        if not self._collect_fields():
            return
        text = QInputDialog.getText(
            self, self.tr("Add Array Item"),
            self.tr("Enter the new item as JSON (for strings, include quotation marks):"),
        )
        if not text:
            return
        try:
            value = _parse_json(str(text))
        except (TypeError, ValueError) as exc:
            QMessageBox.critical(self, self.tr("Isometrics Setup"), str(exc))
            return
        _value_at(self.options, path).append(value)
        self._show_section()

    def removeItem(self, path):
        if not self._collect_fields():
            return
        answer = QMessageBox.question(
            self, self.tr("Isometrics Setup"), self.tr("Remove the selected array item?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            del _value_at(self.options, path[:-1])[path[-1]]
            self._show_section()

    def addTableRow(self, path, table):
        if not self._collect_fields():
            return
        records = _value_at(self.options, path)
        row = table.currentRow()
        if row < 0:
            row = 0
        records.insert(row + 1, copy.deepcopy(records[row]))
        self._show_section()
        self._focus_table_row(path, row + 1)

    def removeTableRow(self, path, table):
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(
                self, self.tr("Isometrics Setup"), self.tr("Select a row first.")
            )
            return
        if not self._collect_fields():
            return
        answer = QMessageBox.question(
            self, self.tr("Isometrics Setup"), self.tr("Remove the selected table row?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            del _value_at(self.options, path)[row]
            self._show_section()
            if _value_at(self.options, path):
                self._focus_table_row(path, min(row, len(_value_at(self.options, path)) - 1))

    def moveTableRow(self, path, table, direction):
        row = table.currentRow()
        if row < 0 or not self._collect_fields():
            return
        records = _value_at(self.options, path)
        target = row + direction
        if target < 0 or target >= len(records):
            return
        records[row], records[target] = records[target], records[row]
        self._show_section()
        self._focus_table_row(path, target)

    def _focus_table_row(self, path, row):
        for table_path, table, _, _ in self.tables:
            if tuple(table_path) == tuple(path):
                table.setCurrentCell(row, 0)
                return

    def accept(self):
        if not self._collect_fields():
            return
        if self._save_options(self.option_path, self.original_content):
            QDialog.accept(self)

    def _save_options(self, path, original_content):
        try:
            content = _write_options(path, original_content, self.options)
        except (OSError, TypeError, ValueError) as exc:
            QMessageBox.critical(self, self.tr("Isometrics Setup"), str(exc))
            return False
        self.option_path = path
        self.pathLabel.setText(path.replace("/", os.sep))
        self.original_content = content
        self.original = copy.deepcopy(self.options)
        return True


isoSetupDialog = None


def Show():
    global isoSetupDialog
    if isoSetupDialog is None:
        isoSetupDialog = IsoSetupDialog(MainWindow)
    if isoSetupDialog.isVisible() or isoSetupDialog.load():
        isoSetupDialog.show()
