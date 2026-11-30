import importlib.util
import ntpath
import os
import posixpath
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


MODULE = (
    Path(__file__).resolve().parents[1]
    / "python" / "PipeCAD" / "Design" / "Piping" / "PipeExtracts.py"
)


class TableItem:
    def __init__(self, value):
        self.value = value
        self.stored = None

    def setData(self, role, value):
        self.stored = value

    def data(self, role):
        return self.stored

    def setText(self, value):
        self.value = value


class Table:
    def __init__(self):
        self.rows = []
        self.sorting = True
        self.rowCount = 0

    def item(self, row, column):
        return self.rows[row][column]

    def isSortingEnabled(self):
        return self.sorting

    def setSortingEnabled(self, value):
        self.sorting = value

    def insertRow(self, row):
        self.rows.insert(row, [None] * 4)
        self.rowCount = len(self.rows)

    def setItem(self, row, column, item):
        self.rows[row][column] = item

    def selectedItems(self):
        return []

    def resizeColumnsToContents(self):
        pass


class Control:
    def __init__(self, value=None):
        self.value = value
        self.enabled = True
        self.text = value

    def isChecked(self):
        return self.value

    def setText(self, value):
        self.value = value

    def setRange(self, minimum, maximum):
        pass

    def setValue(self, value):
        self.value = value

    def setEnabled(self, value):
        self.enabled = value


def load_dialog():
    qt_core = types.ModuleType("PythonQt.QtCore")
    qt_core.Qt = types.SimpleNamespace(UserRole=32)
    qt_core.QCoreApplication = types.SimpleNamespace(processEvents=lambda: None)
    qt_gui = types.ModuleType("PythonQt.QtGui")
    for name in (
        "QAbstractItemView", "QCheckBox", "QDialog", "QFileDialog",
        "QGridLayout", "QGroupBox", "QHBoxLayout", "QLabel", "QLineEdit",
        "QMessageBox", "QProgressBar", "QPushButton", "QTableWidget",
        "QTableWidgetItem", "QVBoxLayout",
    ):
        setattr(qt_gui, name, type(name, (), {}))
    qt_gui.QTableWidgetItem = TableItem
    qt_gui.QMessageBox.information = lambda *args: None
    qt_gui.QMessageBox.critical = lambda *args: None
    exporter = types.ModuleType("PipeCAD.Design.Piping.PipeExtract3DExporter")
    exporter.CONVERTER_ENVIRONMENT_VARIABLE = "PIPECAD_PDF3D_CONVERTER"
    exporter.PipeExtract3DExportError = type("PipeExtract3DExportError", (Exception,), {})
    exporter.export_pdf3d = lambda *args: None
    modules = {
        "PythonQt": types.ModuleType("PythonQt"),
        "PythonQt.QtCore": qt_core,
        "PythonQt.QtGui": qt_gui,
        "PipeCAD.Design.Piping.PipeExtract3DExporter": exporter,
    }
    spec = importlib.util.spec_from_file_location("pipe_extracts_dialog", MODULE)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class PipeExtractsDialogTests(unittest.TestCase):
    def test_isoalgo_directory_default_and_selection(self):
        module = load_dialog()
        cases = (
            (ntpath, "C:/PipeCAD", "C:\\PipeCAD\\IsoAlgo", "D:/Tools/IsoAlgo", "D:\\Tools\\IsoAlgo"),
            (posixpath, "/opt/PipeCAD", "/opt/PipeCAD/IsoAlgo", "/opt/IsoAlgo", "/opt/IsoAlgo"),
        )
        for path_module, app_dir, expected, chosen, expected_chosen in cases:
            with self.subTest(path_module=path_module.__name__):
                dialog = module.PipeExtractsDialog.__new__(module.PipeExtractsDialog)
                dialog.tr = lambda text: text
                core = types.SimpleNamespace(applicationDirPath=lambda: app_dir)
                fake_os = types.SimpleNamespace(path=path_module)
                with patch.object(module, "os", fake_os), \
                     patch.object(module, "MainWindow", object()), \
                     patch.object(module, "QCoreApplication", core), \
                     patch.object(module, "QGroupBox", MagicMock()), \
                     patch.object(module, "QHBoxLayout", MagicMock()), \
                     patch.object(module, "QLineEdit", MagicMock()) as line_edit, \
                     patch.object(module, "QPushButton", MagicMock()), \
                     patch.object(module.QFileDialog, "getExistingDirectory",
                                  side_effect=[chosen, ""], create=True) as browse:
                    dialog._create_isoalgo_directory()
                    self.assertEqual(line_edit.call_args.args[0], expected)
                    dialog.buttonBrowseIsoAlgo.clicked.connect.assert_called_once_with(
                        dialog.selectIsoAlgoDirectory
                    )
                    dialog.selectIsoAlgoDirectory()
                    browse.assert_called_with(
                        dialog, "Select IsoAlgo Directory", dialog.textIsoAlgoDirectory.text
                    )
                    dialog.textIsoAlgoDirectory.setText.assert_called_once_with(expected_chosen)
                    dialog.selectIsoAlgoDirectory()
                    dialog.textIsoAlgoDirectory.setText.assert_called_once_with(expected_chosen)

    def test_output_directory_uses_native_separators(self):
        module = load_dialog()
        cases = (
            (ntpath, "C:/PipeCAD", "C:\\PipeCAD\\PipeExtracts", "C:/Exports", "C:\\Exports"),
            (posixpath, "/opt/PipeCAD", "/opt/PipeCAD/PipeExtracts", "/tmp/exports", "/tmp/exports"),
        )
        for path_module, app_dir, expected, chosen, expected_chosen in cases:
            with self.subTest(path_module=path_module.__name__):
                dialog = module.PipeExtractsDialog.__new__(module.PipeExtractsDialog)
                dialog.tr = lambda text: text
                core = types.SimpleNamespace(applicationDirPath=lambda: app_dir)
                fake_os = types.SimpleNamespace(path=path_module)
                with patch.object(module, "os", fake_os), \
                     patch.object(module, "MainWindow", object()), \
                     patch.object(module, "QCoreApplication", core), \
                     patch.object(module, "QGroupBox", MagicMock()), \
                     patch.object(module, "QHBoxLayout", MagicMock()), \
                     patch.object(module, "QLineEdit", MagicMock()) as line_edit, \
                     patch.object(module, "QPushButton", MagicMock()), \
                     patch.object(module.QFileDialog, "getExistingDirectory",
                                  return_value=chosen, create=True):
                    dialog._create_output_directory()
                    self.assertEqual(line_edit.call_args.args[0], expected)
                    dialog.selectOutputDirectory()
                    dialog.textOutputDirectory.setText.assert_called_once_with(expected_chosen)

    def test_add_and_export_with_pythonqt_properties(self):
        module = load_dialog()
        dialog = module.PipeExtractsDialog.__new__(module.PipeExtractsDialog)
        dialog.tr = lambda text: text
        dialog.tablePipes = Table()
        dialog.checkPdf3D = Control(True)
        dialog.textOutputDirectory = Control("output")
        dialog.labelStatus = Control()
        dialog.progressBar = Control()
        dialog.buttonExtractNow = Control()
        exports = []
        dialog._pdf3d_exporter = lambda *args: exports.append(args)
        pipe = types.SimpleNamespace(
            Name="/PIPE-1", IsValid=True, Owner=None, Revision=""
        )

        self.assertTrue(dialog._add_pipe(pipe))
        self.assertFalse(dialog._add_pipe(pipe))
        self.assertEqual(dialog._selected_rows(), [0])
        dialog.extractNow()

        expected = os.path.abspath(os.path.join("output", "PIPE-1.pdf"))
        self.assertEqual(exports, [(pipe, None, expected)])
        self.assertEqual(dialog.tablePipes.item(0, 3).value, "Exported")
        self.assertEqual(dialog.labelStatus.value, "Completed")
        self.assertTrue(dialog.buttonExtractNow.enabled)


if __name__ == "__main__":
    unittest.main()
