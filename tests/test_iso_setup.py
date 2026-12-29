import importlib.util
import json
import ntpath
import posixpath
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "python" / "PipeCAD" / "Design" / "Piping" / "IsoSetup.py"


def load_module():
    core = types.ModuleType("PythonQt.QtCore")
    core.QCoreApplication = type("QCoreApplication", (), {})
    gui = types.ModuleType("PythonQt.QtGui")
    for name in (
        "QAbstractItemView", "QCheckBox", "QComboBox", "QDialog",
        "QFileDialog", "QFormLayout", "QGroupBox", "QHeaderView", "QHBoxLayout",
        "QInputDialog", "QLabel", "QLineEdit", "QListWidget", "QMessageBox",
        "QPlainTextEdit", "QPushButton", "QScrollArea", "QTableWidget",
        "QTableWidgetItem", "QVBoxLayout", "QWidget",
    ):
        setattr(gui, name, type(name, (), {}))
    gui.QAbstractItemView = type(
        "QAbstractItemView", (), {
            "AllEditTriggers": 1, "SelectRows": 2, "SingleSelection": 3,
        },
    )
    gui.QHeaderView = type("QHeaderView", (), {"ResizeToContents": 1})
    pipe_gui = types.ModuleType("PipeCAD.GUI")
    pipe_gui.MainWindow = None
    modules = {
        "PythonQt": types.ModuleType("PythonQt"),
        "PythonQt.QtCore": core,
        "PythonQt.QtGui": gui,
        "PipeCAD.GUI": pipe_gui,
    }
    spec = importlib.util.spec_from_file_location("iso_setup", MODULE)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class IsoSetupTests(unittest.TestCase):
    def test_path_label_uses_native_separators_at_each_update(self):
        module = load_module()
        for path_module, path, expected in (
            (ntpath, "C:/PipeCAD/IsoAlgo/IsoAlgo.opt", r"C:\PipeCAD\IsoAlgo\IsoAlgo.opt"),
            (posixpath, "/opt/PipeCAD/IsoAlgo/IsoAlgo.opt", "/opt/PipeCAD/IsoAlgo/IsoAlgo.opt"),
        ):
            with self.subTest(platform=path_module.__name__):
                dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
                dialog.tr = lambda text: text
                dialog.option_path = path
                dialog.options = {}
                dialog._refresh_sections = MagicMock()
                fake_os = MagicMock()
                fake_os.sep = path_module.sep
                with patch.object(module, "os", fake_os), \
                     patch.object(module, "QVBoxLayout", return_value=MagicMock()), \
                     patch.object(module, "QHBoxLayout", return_value=MagicMock()), \
                     patch.object(module, "QLabel", return_value=MagicMock()) as label, \
                     patch.object(module, "QPushButton", side_effect=lambda *args: MagicMock()), \
                     patch.object(module, "QListWidget", return_value=MagicMock()), \
                     patch.object(module, "QScrollArea", return_value=MagicMock()), \
                     patch.object(module, "_read_options", return_value=(b"{}", {})), \
                     patch.object(module, "_write_options", return_value=b"{}"):
                    dialog.setupUi()
                    label.assert_called_once_with(expected, dialog)
                    self.assertTrue(dialog.load())
                    dialog.pathLabel.setText.assert_called_with(expected)
                    dialog.pathLabel.setText.reset_mock()
                    self.assertTrue(dialog._save_options(path, b"{}"))
                    dialog.pathLabel.setText.assert_called_once_with(expected)
                    self.assertEqual(dialog.option_path, path)

    def test_default_configuration_path_uses_application_directory(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.setWindowTitle = MagicMock()
        dialog.resize = MagicMock()
        dialog.setupUi = MagicMock()
        with patch.object(module.QDialog, "__init__", return_value=None), \
             patch.object(module.QCoreApplication, "applicationDirPath",
                          return_value=r"D:\Apps\PipeCAD", create=True) as app_dir:
            dialog.__init__()
            self.assertEqual(
                dialog.option_path,
                str(Path(r"D:\Apps\PipeCAD") / "IsoAlgo" / "IsoAlgo.opt"),
            )
            app_dir.reset_mock()
            dialog.__init__(option_path="custom.opt")
            self.assertEqual(dialog.option_path, "custom.opt")
            app_dir.assert_not_called()

    def test_save_buttons_are_left_aligned_in_order_and_connected(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.option_path = "current.opt"
        dialog.reject = MagicMock(side_effect=lambda: None)
        layouts = [MagicMock(), MagicMock(), MagicMock()]
        outer = MagicMock()
        with patch.object(module, "QVBoxLayout", return_value=outer), \
             patch.object(module, "QHBoxLayout", side_effect=layouts), \
             patch.object(module, "QLabel", side_effect=lambda *args: MagicMock()), \
             patch.object(module, "QPushButton", side_effect=lambda *args: MagicMock()), \
             patch.object(module, "QListWidget", return_value=MagicMock()), \
             patch.object(module, "QScrollArea", return_value=MagicMock()):
            dialog.setupUi()

        self.assertEqual(layouts[0].mock_calls, [
            unittest.mock.call.addWidget(dialog.pathLabel, 1),
            unittest.mock.call.addWidget(dialog.chooseFileButton),
        ])
        buttons = layouts[2]
        self.assertEqual(buttons.mock_calls, [
            unittest.mock.call.addWidget(dialog.saveButton),
            unittest.mock.call.addWidget(dialog.saveAsButton),
            unittest.mock.call.addStretch(1),
            unittest.mock.call.addWidget(dialog.cancelButton),
        ])
        outer.addLayout.assert_any_call(buttons)
        dialog.saveButton.clicked.connect.assert_called_once_with(dialog.accept)
        dialog.saveAsButton.clicked.connect.assert_called_once_with(dialog.saveAs)
        cancel_handler = dialog.cancelButton.clicked.connect.call_args.args[0]
        cancel_handler(False)
        dialog.reject.assert_called_once_with()

    def test_file_options_are_authoritative_and_unknown_fields_survive(self):
        module = load_module()
        original = {
            "SheetLayout": {"LineThickness": 0.75},
            "Extra": {"Nested": ["kept", {"NewField": True}]},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IsoAlgo.opt"
            path.write_text(json.dumps(original), encoding="utf-8")
            content, options = module._read_options(path)
            module._set_value(options, ["SheetLayout", "LineThickness"], 1.25)
            module._write_options(path, content, options)
            result = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["SheetLayout"], {"LineThickness": 1.25})
        self.assertEqual(result["Extra"], original["Extra"])
        self.assertNotIn("PipelineWidth", result["SheetLayout"])

    def test_write_options_creates_new_destination_and_rejects_external_creation(self):
        module = load_module()
        options = {"Welds": [{"Code": "FIELD"}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.opt"
            content = module._write_options(path, None, options)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), options)
            self.assertEqual(content, path.read_bytes())

            other_path = Path(directory) / "external.opt"
            other_path.write_text("created elsewhere", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "created externally"):
                module._write_options(other_path, None, options)
            self.assertEqual(other_path.read_text(encoding="utf-8"), "created elsewhere")

    def test_external_change_is_not_overwritten(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IsoAlgo.opt"
            path.write_text('{"value": 1}', encoding="utf-8")
            content, options = module._read_options(path)
            options["value"] = 2
            path.write_text('{"value": 3}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed externally"):
                module._write_options(path, content, options)
            self.assertEqual(path.read_text(encoding="utf-8"), '{"value": 3}')

    def test_invalid_or_duplicate_json_is_not_accepted(self):
        module = load_module()
        for text in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":1e999}', "{broken"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                module._parse_json(text)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IsoAlgo.opt"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON object"):
                module._read_options(path)
        self.assertEqual(
            module._parse_options('{"Extra":{"Unknown":[1,2]}}'),
            {"Extra": {"Unknown": [1, 2]}},
        )
        with self.assertRaisesRegex(ValueError, "JSON object"):
            module._parse_options("[]")

    def test_scalar_edit_keeps_types_and_rejects_bad_values(self):
        module = load_module()
        self.assertEqual(module._parse_value("труба\nA", "old"), "труба\nA")
        self.assertIs(module._parse_value("false", True), False)
        self.assertEqual(module._parse_value("2", 1.0), 2.0)
        self.assertIsInstance(module._parse_value("2", 1.0), float)
        for text, old in (("1", True), ("true", 1), ("1.5", 1), ("1e999", 1.0)):
            with self.subTest(text=text, old=old), self.assertRaises(ValueError):
                module._parse_value(text, old)

    def test_sheet_size_picker_applies_isoalgo_presets_and_keeps_custom_editable(self):
        module = load_module()

        class Signal:
            def __init__(self):
                self.callbacks = []

            def connect(self, callback):
                self.callbacks.append(callback)

            def emit(self, *args):
                for callback in self.callbacks:
                    callback(*args)

        class Text:
            def __init__(self):
                self.text = ""
                self.textChanged = Signal()

            def setText(self, text):
                self.text = text
                self.textChanged.emit(text)

            def setFixedWidth(self, width):
                pass

        class Combo:
            def __init__(self):
                self.items = []
                self.currentIndex = 0
                self.activated = Signal()

            def addItem(self, text):
                self.items.append(text)

            def setCurrentIndex(self, index):
                self.currentIndex = index

            def setToolTip(self, text):
                pass

            def setFixedWidth(self, width):
                pass

        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = {"SheetLayout": {
            "DwgSize": {"Index": 0, "Height": 420.0, "Width": 594, "Extra": "kept"},
        }}
        dialog.fields = []
        dialog.tables = []
        picker = Combo()
        with patch.object(module, "QLineEdit", Text), \
             patch.object(module, "QComboBox", return_value=picker), \
             patch.object(module, "QLabel", return_value=MagicMock()), \
             patch.object(module, "QHBoxLayout", side_effect=lambda: MagicMock()):
            dialog._add_option(
                MagicMock(), "SheetLayout", dialog.options["SheetLayout"], ["SheetLayout"]
            )
        self.assertEqual(picker.items, [
            "Custom / no preset", "A1 (841 x 594 mm)", "A2 (594 x 420 mm)",
            "A3 (420 x 297 mm)", "A4 (297 x 210 mm)",
        ])
        self.assertEqual(picker.currentIndex, 2)
        self.assertEqual(dialog.options["SheetLayout"]["DwgSize"]["Width"], 594)
        fields = {tuple(path): widget for path, _, widget in dialog.fields}
        for selected, width, height in (
            (1, 841, 594), (2, 594, 420), (3, 420, 297), (4, 297, 210),
        ):
            picker.currentIndex = selected
            picker.activated.emit(selected)
            self.assertEqual(picker.currentIndex, selected)
            self.assertEqual(fields[("SheetLayout", "DwgSize", "Width")].text, str(width))
            self.assertEqual(fields[("SheetLayout", "DwgSize", "Height")].text, str(height))
            self.assertTrue(dialog._collect_fields())
            self.assertEqual(dialog.options["SheetLayout"]["DwgSize"], {
                "Index": selected, "Height": float(height), "Width": width, "Extra": "kept",
            })

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sheet.opt"
            module._write_options(path, None, dialog.options)
            saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["SheetLayout"]["DwgSize"]["Index"], 4)
        self.assertEqual(saved["SheetLayout"]["DwgSize"]["Height"], 210.0)
        self.assertEqual(saved["SheetLayout"]["DwgSize"]["Width"], 297)

        fields[("SheetLayout", "DwgSize", "Width")].setText("700")
        self.assertEqual(picker.currentIndex, 0)
        self.assertTrue(dialog._collect_fields())
        self.assertEqual(dialog.options["SheetLayout"]["DwgSize"]["Width"], 700)

    def test_sheet_size_picker_does_not_invent_missing_schema(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.fields = []
        with patch.object(module, "QComboBox", return_value=MagicMock()) as combo:
            dialog._add_sheet_size_picker(
                MagicMock(), {"Width": 594, "Height": 420}, ["SheetLayout", "DwgSize"], 1
            )
        combo.assert_not_called()

    def test_existing_standard_index_is_selected_without_changing_values(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        path = ["SheetLayout", "DwgSize"]
        controls = {key: MagicMock() for key in ("Index", "Width", "Height")}
        dialog.fields = [(path + [key], 0, widget) for key, widget in controls.items()]
        with patch.object(module, "QComboBox", return_value=MagicMock()) as combo, \
             patch.object(module, "QLabel", return_value=MagicMock()), \
             patch.object(module, "QHBoxLayout", return_value=MagicMock()):
            dialog._add_sheet_size_picker(
                MagicMock(), {"Index": 0, "Width": 0, "Height": 0}, path, 1
            )
        combo.return_value.setCurrentIndex.assert_called_once_with(2)
        for control in controls.values():
            control.setText.assert_not_called()

    def test_fields_match_value_types_and_collect_nested_values(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = {"Section": {
            "Name": "old", "Width": 8.0, "Enabled": True, "Notes": "one\ntwo",
        }}
        dialog.fields = []
        dialog.tables = []

        class Text:
            def setText(self, value):
                self.text = value

            def setFixedWidth(self, value):
                self.width = value

        class Checkbox:
            def setChecked(self, value):
                self.checked = value

            def setFixedWidth(self, value):
                self.width = value

        class Multiline(Text):
            def setPlainText(self, value):
                self.plainText = value

            def setMaximumHeight(self, value):
                pass

        rows = []

        def make_row():
            row = MagicMock()
            rows.append(row)
            return row

        with patch.object(module, "QLineEdit", Text), \
             patch.object(module, "QCheckBox", Checkbox), \
             patch.object(module, "QPlainTextEdit", Multiline), \
             patch.object(module, "QLabel", MagicMock()), \
             patch.object(module, "QHBoxLayout", side_effect=make_row):
            dialog._add_option(MagicMock(), "Section", dialog.options["Section"], ["Section"])
        fields = {tuple(path): widget for path, _, widget in dialog.fields}
        self.assertIsInstance(fields[("Section", "Name")], Text)
        self.assertIsInstance(fields[("Section", "Width")], Text)
        self.assertIsInstance(fields[("Section", "Enabled")], Checkbox)
        self.assertIsInstance(fields[("Section", "Notes")], Multiline)
        self.assertEqual(len({widget.width for widget in fields.values()}), 1)
        for row, widget in zip(rows[1:], fields.values()):
            self.assertLess(
                row.mock_calls.index(unittest.mock.call.addStretch(1)),
                row.mock_calls.index(unittest.mock.call.addWidget(widget)),
            )
        fields[("Section", "Name")].text = "new"
        fields[("Section", "Width")].text = "12.5"
        fields[("Section", "Enabled")].checked = False
        self.assertTrue(dialog._collect_fields())
        self.assertEqual(dialog.options["Section"], {
            "Name": "new", "Width": 12.5, "Enabled": False, "Notes": "one\ntwo",
        })

        fields[("Section", "Name")].text = "uncommitted"
        fields[("Section", "Width")].text = "not-a-number"
        with patch.object(module.QMessageBox, "critical", create=True) as error:
            self.assertFalse(dialog._collect_fields())
        error.assert_called_once()
        self.assertEqual(dialog.options["Section"], {
            "Name": "new", "Width": 12.5, "Enabled": False, "Notes": "one\ntwo",
        })

    def test_section_change_saves_fields_or_stays_on_invalid_section(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.changing_section = False
        dialog.current_section = 0
        dialog.sectionList = MagicMock()
        dialog._show_section = MagicMock()
        dialog._collect_fields = MagicMock(return_value=False)
        dialog.sectionChanged(1)
        self.assertEqual(dialog.current_section, 0)
        dialog.sectionList.setCurrentRow.assert_called_once_with(0)
        dialog._show_section.assert_not_called()
        dialog._collect_fields.return_value = True
        dialog.sectionChanged(1)
        self.assertEqual(dialog.current_section, 1)
        dialog._show_section.assert_called_once()

    def test_load_groups_root_values_and_lists_file_sections(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.option_path = "options"
        dialog.pathLabel = MagicMock()
        dialog.sectionList = MagicMock()
        options = {"Name": "IsoAlgo", "Enabled": True, "Layout": {"Width": 10}, "Rows": []}
        with patch.object(module, "_read_options", return_value=(b"{}", options)):
            self.assertTrue(dialog.load())
        self.assertEqual(dialog.sections, [["Name", "Enabled"], "Layout", "Rows"])
        self.assertEqual(
            dialog.sectionList.addItem.call_args_list,
            [unittest.mock.call("General"), unittest.mock.call("Layout"), unittest.mock.call("Rows")],
        )
        dialog.sectionList.setCurrentRow.assert_called_once_with(0)

    def test_selecting_configuration_loads_and_displays_new_file(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            current_path = Path(directory) / "current.opt"
            selected_path = Path(directory) / "welds.opt"
            selected_path.write_text(
                json.dumps({"Welds": [{"Code": "FIELD"}]}), encoding="utf-8"
            )
            dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
            dialog.tr = lambda text: text
            dialog.option_path = str(current_path)
            dialog.options = {"Materials": [{"Code": "CS"}]}
            dialog.original = {"Materials": [{"Code": "old"}]}
            dialog.fields = []
            dialog.tables = []
            dialog.pathLabel = MagicMock()
            dialog.sectionList = MagicMock()
            with patch.object(
                module.QFileDialog, "getOpenFileName",
                return_value=(str(selected_path), "Configuration files"),
                create=True,
            ), patch.object(module.QMessageBox, "Yes", 1, create=True), \
                 patch.object(module.QMessageBox, "No", 2, create=True), \
                 patch.object(module.QMessageBox, "question", return_value=1, create=True):
                dialog.chooseOptionFile()

        self.assertEqual(dialog.option_path, str(selected_path))
        dialog.pathLabel.setText.assert_called_once_with(str(selected_path))
        self.assertEqual(dialog.options, {"Welds": [{"Code": "FIELD"}]})
        self.assertEqual(dialog.sections, ["Welds"])

    def test_save_as_creates_copy_even_without_changes(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.opt"
            source_path.write_text('{"Materials":[]}', encoding="utf-8")
            target_path = Path(directory) / "output.opt"
            dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
            dialog.tr = lambda text: text
            dialog.option_path = str(source_path)
            dialog.options = {"Materials": []}
            dialog.original = {"Materials": []}
            dialog.original_content = source_path.read_bytes()
            dialog.fields = []
            dialog.tables = []
            dialog.pathLabel = MagicMock()
            with patch.object(
                module.QFileDialog, "getSaveFileName",
                return_value=(str(target_path), "Configuration files"),
                create=True,
            ) as file_dialog, patch.object(module.QDialog, "accept", create=True) as close:
                dialog.saveAs()
            self.assertEqual(json.loads(target_path.read_text(encoding="utf-8")), dialog.options)
            self.assertEqual(source_path.read_text(encoding="utf-8"), '{"Materials":[]}')
            close.assert_called_once_with(dialog)

        self.assertEqual(file_dialog.call_args.args[2], str(source_path))
        self.assertEqual(dialog.option_path, str(target_path))
        dialog.pathLabel.setText.assert_called_once_with(str(target_path))

    def test_save_as_overwrites_selected_file_and_makes_it_active(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.opt"
            source_content = b'{"Name":"source"}'
            source_path.write_bytes(source_content)
            target_path = Path(directory) / "destination.opt"
            target_content = b'{"Name":"destination"}'
            target_path.write_bytes(target_content)
            dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
            dialog.tr = lambda text: text
            dialog.option_path = str(source_path)
            dialog.options = {"Name": "updated"}
            dialog.original = {"Name": "source"}
            dialog.original_content = source_content
            dialog.fields = []
            dialog.tables = []
            dialog.pathLabel = MagicMock()
            with patch.object(module.QDialog, "accept", create=True), \
                 patch.object(module.QFileDialog, "getSaveFileName",
                              return_value=str(target_path), create=True):
                dialog.saveAs()

            saved = json.loads(target_path.read_text(encoding="utf-8"))
            saved_content = target_path.read_bytes()
            self.assertEqual(source_path.read_bytes(), source_content)

        self.assertEqual(saved, {"Name": "updated"})
        self.assertEqual(dialog.option_path, str(target_path))
        self.assertEqual(dialog.original_content, saved_content)
        dialog.pathLabel.setText.assert_called_once_with(str(target_path))

    def test_save_writes_current_file_and_detects_external_changes(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "current.opt"
            original_content = b'{"Name":"old"}'
            path.write_bytes(original_content)
            dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
            dialog.tr = lambda text: text
            dialog.option_path = str(path)
            dialog.original_content = original_content
            dialog.original = {"Name": "old"}
            dialog.options = {"Name": "new"}
            dialog.fields = []
            dialog.tables = []
            dialog.pathLabel = MagicMock()
            with patch.object(module.QDialog, "accept", create=True) as close:
                dialog.accept()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"Name": "new"})
            close.assert_called_once_with(dialog)
            path.write_text('{"Name":"external"}', encoding="utf-8")
            with patch.object(module.QDialog, "accept", create=True) as close, \
                 patch.object(module.QMessageBox, "critical", create=True) as error:
                dialog.accept()
            close.assert_not_called()
            error.assert_called_once()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"Name": "external"})

    def test_save_as_cancel_and_same_file_preserve_current_state(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "current.opt"
            original_content = b'{"Name":"old"}'
            path.write_bytes(original_content)
            dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
            dialog.tr = lambda text: text
            dialog.option_path = str(path)
            dialog.original_content = original_content
            dialog.original = {"Name": "old"}
            dialog.options = {"Name": "new"}
            dialog.fields = []
            dialog.tables = []
            dialog.pathLabel = MagicMock()
            with patch.object(module.QFileDialog, "getSaveFileName",
                              return_value=("", ""), create=True), \
                 patch.object(module.QDialog, "accept", create=True) as close:
                dialog.saveAs()
            close.assert_not_called()
            self.assertEqual(path.read_bytes(), original_content)
            path.write_text('{"Name":"external"}', encoding="utf-8")
            with patch.object(module.QFileDialog, "getSaveFileName",
                              return_value=str(path), create=True), \
                 patch.object(module.QMessageBox, "critical", create=True) as error, \
                 patch.object(module.QDialog, "accept", create=True) as close:
                dialog.saveAs()
            close.assert_not_called()
            error.assert_called_once()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"Name": "external"})

    def test_selecting_configuration_keeps_unsaved_edits_when_discard_is_declined(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.option_path = "current.opt"
        dialog.options = {"Name": "edited"}
        dialog.original = {"Name": "original"}
        dialog.fields = []
        dialog.tables = []
        dialog.pathLabel = MagicMock()
        with patch.object(
            module.QFileDialog, "getOpenFileName", return_value="other.opt", create=True
        ), patch.object(module.QMessageBox, "Yes", 1, create=True), \
             patch.object(module.QMessageBox, "No", 2, create=True), \
             patch.object(module.QMessageBox, "question", return_value=2, create=True):
            dialog.chooseOptionFile()

        self.assertEqual(dialog.option_path, "current.opt")
        self.assertEqual(dialog.options, {"Name": "edited"})
        dialog.pathLabel.setText.assert_not_called()

    def test_failed_configuration_load_does_not_change_active_settings(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.option_path = "current.opt"
        dialog.options = {"Name": "current"}
        dialog.original = {"Name": "current"}
        dialog.original_content = b"current"
        dialog.pathLabel = MagicMock()
        with patch.object(module.QMessageBox, "critical", create=True):
            self.assertFalse(dialog.load("missing.opt"))

        self.assertEqual(dialog.option_path, "current.opt")
        self.assertEqual(dialog.options, {"Name": "current"})
        self.assertEqual(dialog.original_content, b"current")
        dialog.pathLabel.setText.assert_not_called()

    def test_add_and_remove_array_items_are_staged(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = {"Columns": [{"Title": "old"}]}
        dialog.fields = []
        dialog._show_section = MagicMock()
        with patch.object(module.QInputDialog, "getText", return_value='{"Title":"new"}', create=True):
            dialog.addItem(("Columns",))
        self.assertEqual(dialog.options["Columns"], [{"Title": "old"}, {"Title": "new"}])
        with patch.object(module.QMessageBox, "Yes", 1, create=True), \
             patch.object(module.QMessageBox, "No", 2, create=True), \
             patch.object(module.QMessageBox, "question", return_value=1, create=True):
            dialog.removeItem(("Columns", 0))
        self.assertEqual(dialog.options["Columns"], [{"Title": "new"}])

    def test_invalid_array_item_does_not_change_data(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = {"Columns": []}
        dialog.fields = []
        with patch.object(module.QInputDialog, "getText", return_value="{invalid}", create=True), \
             patch.object(module.QMessageBox, "critical", create=True) as error:
            dialog.addItem(("Columns",))
        error.assert_called_once()
        self.assertEqual(dialog.options["Columns"], [])

    def test_record_table_collects_typed_values_and_preserves_missing_fields(self):
        module = load_module()

        class Item:
            def __init__(self, value):
                self.value = value

            def text(self):
                return self.value

        class Table:
            def __init__(self, rows):
                self.rows = rows

            @property
            def rowCount(self):
                return len(self.rows)

            def item(self, row, column):
                value = self.rows[row][column]
                return None if value is None else Item(value)

        original_rows = [
            {"Code": "CS", "Count": 2, "Enabled": True},
            {"Code": "SS", "Count": 4},
        ]
        table = Table([["CS-A", "3", "false"], ["SS-A", "5", ""]])
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.options = {"Materials": original_rows}
        dialog.fields = []
        dialog.tables = [
            (("Materials",), table, json.loads(json.dumps(original_rows)),
             ["Code", "Count", "Enabled"]),
        ]

        self.assertTrue(dialog._collect_fields())
        self.assertEqual(dialog.options["Materials"], [
            {"Code": "CS-A", "Count": 3, "Enabled": False},
            {"Code": "SS-A", "Count": 5},
        ])

    def test_section_change_collects_pythonqt_table_property(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.changing_section = False
        dialog.current_section = 0
        dialog.options = {"WeldOptions": [{"Count": 1}]}
        dialog.fields = []
        item = MagicMock()
        item.text.return_value = "2"
        table = types.SimpleNamespace(rowCount=1, item=MagicMock(return_value=item))
        dialog.tables = [(("WeldOptions",), table, [{"Count": 1}], ["Count"])]
        dialog._show_section = MagicMock()
        dialog.sectionChanged(1)
        self.assertEqual(dialog.options["WeldOptions"], [{"Count": 2}])
        self.assertEqual(dialog.current_section, 1)
        dialog._show_section.assert_called_once()

    def test_record_arrays_render_as_tables_with_union_of_columns(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.scrollArea = MagicMock()
        dialog.tables = []
        records = [{"Code": "CS", "Count": 2}, {"Code": "SS"}]
        table = MagicMock()
        with patch.object(module, "QTableWidget", return_value=table) as make_table, \
             patch.object(module, "QTableWidgetItem", side_effect=lambda text: text), \
             patch.object(module, "QHBoxLayout", return_value=MagicMock()), \
             patch.object(module, "QPushButton", return_value=MagicMock()):
            dialog._add_record_table(
                MagicMock(), MagicMock(), records, ["Materials"]
            )

        make_table.assert_called_once_with(2, 2, dialog.scrollArea)
        table.setHorizontalHeaderLabels.assert_called_once_with(["Code", "Count"])
        self.assertEqual(
            table.setItem.call_args_list,
            [unittest.mock.call(0, 0, "CS"), unittest.mock.call(0, 1, "2"),
             unittest.mock.call(1, 0, "SS")],
        )
        self.assertEqual(dialog.tables[0][0], ["Materials"])

    def test_table_row_actions_add_from_template_and_reorder(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.options = {"Welds": [{"Code": "A"}, {"Code": "B"}]}
        dialog.fields = []
        dialog.tables = []
        dialog._show_section = MagicMock()

        table = MagicMock()
        table.currentRow.return_value = 0
        dialog.addTableRow(("Welds",), table)
        self.assertEqual(dialog.options["Welds"], [
            {"Code": "A"}, {"Code": "A"}, {"Code": "B"},
        ])

        table.currentRow.return_value = 2
        dialog.moveTableRow(("Welds",), table, -1)
        self.assertEqual(dialog.options["Welds"], [
            {"Code": "A"}, {"Code": "B"}, {"Code": "A"},
        ])

    def test_invalid_record_table_value_does_not_partially_update_options(self):
        module = load_module()

        class Item:
            def text(self):
                return "not-an-integer"

        class Table:
            rowCount = 1

            def item(self, row, column):
                return Item()

        original = {"General": "old", "Materials": [{"Count": 2}]}
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = json.loads(json.dumps(original))

        class Text:
            text = "new"

        dialog.fields = [(["General"], "old", Text())]
        dialog.tables = [(("Materials",), Table(), [{"Count": 2}], ["Count"])]
        with patch.object(module.QMessageBox, "critical", create=True):
            self.assertFalse(dialog._collect_fields())
        self.assertEqual(dialog.options, original)

    def test_table_error_before_first_cell_reports_table_path(self):
        module = load_module()
        dialog = module.IsoSetupDialog.__new__(module.IsoSetupDialog)
        dialog.tr = lambda text: text
        dialog.options = {"WeldOptions": []}
        dialog.fields = []
        dialog.tables = [(("WeldOptions",), types.SimpleNamespace(rowCount=None), [], [])]
        with patch.object(module.QMessageBox, "critical", create=True) as error:
            self.assertFalse(dialog._collect_fields())
        self.assertIn("WeldOptions", error.call_args.args[2])

    def test_open_reloads_only_when_dialog_is_not_visible(self):
        module = load_module()
        dialog = MagicMock()
        module.isoSetupDialog = dialog
        dialog.isVisible.return_value = True
        module.Show()
        dialog.load.assert_not_called()
        dialog.show.assert_called_once()
        dialog.reset_mock()
        dialog.isVisible.return_value = False
        dialog.load.return_value = False
        module.Show()
        dialog.load.assert_called_once()
        dialog.show.assert_not_called()

    def test_existing_design_menu_points_to_show(self):
        module = load_module()
        tree = ET.parse(ROOT / "PipeCAD.Design.xml")
        action = tree.find(".//Action[@Key='PIPING_ISOMETRICS_SETUP']")
        self.assertIsNotNone(action)
        self.assertEqual(action.get("Module"), "PipeCAD.Design.Piping.IsoSetup")
        self.assertEqual(action.get("Method"), "Show()")
        self.assertTrue(callable(module.Show))


if __name__ == "__main__":
    unittest.main()
