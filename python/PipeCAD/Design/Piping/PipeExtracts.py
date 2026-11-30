# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::
# :: PipeCAD - Piping Design Software                          ::
# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

import os
import re

from PythonQt.QtCore import QCoreApplication, Qt
from PythonQt.QtGui import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

try:
    from PipeCAD.Database import DbElement, Project
    from PipeCAD.GUI import MainWindow
except ImportError:
    DbElement = Project = MainWindow = None

from PipeCAD.Design.Piping.PipeExtract3DExporter import (
    CONVERTER_ENVIRONMENT_VARIABLE,
    PipeExtract3DExportError,
    export_pdf3d,
)


_dialog = None


class PipeExtractsDialog(QDialog):
    """Graphical shell for selecting pipes and extraction formats."""

    def __init__(self, parent=None, pdf3d_exporter=export_pdf3d):
        QDialog.__init__(self, parent)
        self._pdf3d_exporter = pdf3d_exporter
        self.setWindowTitle(self.tr("Pipe Extracts"))
        self.resize(900, 650)
        self._build_ui()

    def tr(self, text, comment=None):
        return QCoreApplication.translate(
            self.__class__.__name__, text, comment
        )

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        root.addWidget(self._create_pipe_list())
        root.addWidget(self._create_extraction_types())
        root.addWidget(self._create_output_directory())
        root.addWidget(self._create_isoalgo_directory())

        actions = QHBoxLayout()
        self.buttonExtractNow = QPushButton(self.tr("Extract Now"), self)
        self.buttonExtractNow.setMinimumHeight(32)
        self.buttonExtractNow.clicked.connect(self.extractNow)
        actions.addWidget(self.buttonExtractNow)
        root.addLayout(actions)

        status = QHBoxLayout()
        self.labelStatus = QLabel(self.tr("Ready"), self)
        self.progressBar = QProgressBar(self)
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(0)
        status.addWidget(self.labelStatus, 1)
        status.addWidget(self.progressBar, 2)
        root.addLayout(status)

    def _create_pipe_list(self):
        group = QGroupBox(self.tr("Pipes List"), self)
        layout = QVBoxLayout(group)

        self.tablePipes = QTableWidget(group)
        self.tablePipes.setColumnCount(4)
        self.tablePipes.setHorizontalHeaderLabels([
            self.tr("Line Name"),
            self.tr("Pipe Name"),
            self.tr("Revision"),
            self.tr("Status"),
        ])
        self.tablePipes.setAlternatingRowColors(True)
        self.tablePipes.setSortingEnabled(True)
        self.tablePipes.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablePipes.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tablePipes.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tablePipes)

        buttons = QHBoxLayout()
        self.buttonAdd = QPushButton(self.tr("Add Pipe"), group)
        self.buttonRemove = QPushButton(self.tr("Remove"), group)
        self.buttonClear = QPushButton(self.tr("Clear"), group)
        self.buttonSelectAll = QPushButton(self.tr("Select All"), group)
        self.buttonAdd.clicked.connect(self.addCurrentPipe)
        self.buttonRemove.clicked.connect(self.removeSelectedPipes)
        self.buttonClear.clicked.connect(self.clearPipes)
        self.buttonSelectAll.clicked.connect(self.tablePipes.selectAll)
        buttons.addWidget(self.buttonAdd)
        buttons.addWidget(self.buttonRemove)
        buttons.addWidget(self.buttonClear)
        buttons.addStretch(1)
        buttons.addWidget(self.buttonSelectAll)
        layout.addLayout(buttons)
        return group

    def _create_extraction_types(self):
        group = QGroupBox(self.tr("Type of Files for Extraction"), self)
        layout = QGridLayout(group)

        self.checkPdf3D = QCheckBox(self.tr(".PDF (3D)"), group)
        self.checkPdf = QCheckBox(self.tr(".PDF"), group)
        self.checkDxf = QCheckBox(self.tr(".DXF"), group)
        self.checkIdf = QCheckBox(self.tr(".IDF"), group)
        self.checkPcf = QCheckBox(self.tr(".PCF"), group)

        checks = (
            self.checkPdf3D,
            self.checkPdf,
            self.checkDxf,
            self.checkIdf,
            self.checkPcf,
        )
        for index, check in enumerate(checks):
            layout.addWidget(check, 0, index)
        self.checkPdf3D.setChecked(True)
        unavailable = (
            self.checkPdf,
            self.checkDxf,
            self.checkIdf,
            self.checkPcf,
        )
        for check in unavailable:
            check.setEnabled(False)
            check.setToolTip(self.tr("Not implemented"))
        return group

    @staticmethod
    def _default_directory(name):
        application_path = (
            QCoreApplication.applicationDirPath()
            if MainWindow is not None
            else os.getcwd()
        )
        return os.path.normpath(os.path.join(application_path, name))

    def _create_output_directory(self):
        group = QGroupBox(self.tr("Output Directory"), self)
        layout = QHBoxLayout(group)
        self.textOutputDirectory = QLineEdit(
            self._default_directory("PipeExtracts"), group
        )
        self.buttonBrowseOutput = QPushButton("...", group)
        self.buttonBrowseOutput.clicked.connect(self.selectOutputDirectory)
        layout.addWidget(self.textOutputDirectory)
        layout.addWidget(self.buttonBrowseOutput)
        return group

    def _create_isoalgo_directory(self):
        group = QGroupBox(self.tr("IsoAlgo Directory"), self)
        layout = QHBoxLayout(group)
        self.textIsoAlgoDirectory = QLineEdit(
            self._default_directory("IsoAlgo"), group
        )
        self.buttonBrowseIsoAlgo = QPushButton("...", group)
        self.buttonBrowseIsoAlgo.clicked.connect(self.selectIsoAlgoDirectory)
        layout.addWidget(self.textIsoAlgoDirectory)
        layout.addWidget(self.buttonBrowseIsoAlgo)
        return group

    @staticmethod
    def _valid(element):
        return element is not None and bool(getattr(element, "IsValid", False))

    def _pipe_from_current(self, element):
        if not self._valid(element):
            return None
        element_type = str(getattr(element, "Type", "")).upper()
        if element_type == "PIPE":
            return element
        if element_type == "BRAN" and self._valid(getattr(element, "Owner", None)):
            return element.Owner
        return None

    def _contains_pipe(self, pipe):
        target = str(getattr(pipe, "Name", ""))
        for row in range(self.tablePipes.rowCount):
            first_item = self.tablePipes.item(row, 0)
            if first_item:
                stored = first_item.data(Qt.UserRole)
                if stored is pipe or str(getattr(stored, "Name", "")) == target:
                    return True
        return False

    def _add_pipe(self, pipe):
        if not self._valid(pipe) or self._contains_pipe(pipe):
            return False
        sorting = self.tablePipes.isSortingEnabled()
        self.tablePipes.setSortingEnabled(False)
        row = self.tablePipes.rowCount
        self.tablePipes.insertRow(row)
        line = getattr(pipe, "Owner", None)
        values = (
            str(getattr(line, "Name", "") or ""),
            str(getattr(pipe, "Name", "") or ""),
            str(getattr(pipe, "Revision", "") or ""),
            self.tr("Ready"),
        )
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            if column == 0:
                item.setData(Qt.UserRole, pipe)
            self.tablePipes.setItem(row, column, item)
        self.tablePipes.setSortingEnabled(sorting)
        self.tablePipes.resizeColumnsToContents()
        return True

    def addCurrentPipe(self, *args):
        if DbElement is None:
            QMessageBox.warning(
                self,
                self.tr("Pipe Extracts"),
                self.tr("PipeCAD database is not available."),
            )
            return
        pipe = self._pipe_from_current(DbElement.Current)
        if pipe is None:
            QMessageBox.warning(
                self,
                self.tr("Pipe Extracts"),
                self.tr("Please select PIPE or BRANCH to extract."),
            )
            return
        if not self._add_pipe(pipe):
            QMessageBox.information(
                self,
                self.tr("Pipe Extracts"),
                self.tr("The selected pipe is already in the list."),
            )

    def removeSelectedPipes(self, *args):
        rows = sorted(
            {item.row() for item in self.tablePipes.selectedItems()},
            reverse=True,
        )
        for row in rows:
            self.tablePipes.removeRow(row)

    def clearPipes(self, *args):
        self.tablePipes.setRowCount(0)
        self.progressBar.setValue(0)
        self.labelStatus.setText(self.tr("Ready"))

    def selectOutputDirectory(self, *args):
        directory = QFileDialog.getExistingDirectory(
            self,
            self.tr("Select Output Directory"),
            self.textOutputDirectory.text,
        )
        if directory:
            self.textOutputDirectory.setText(os.path.normpath(directory))

    def selectIsoAlgoDirectory(self, *args):
        directory = QFileDialog.getExistingDirectory(
            self,
            self.tr("Select IsoAlgo Directory"),
            self.textIsoAlgoDirectory.text,
        )
        if directory:
            self.textIsoAlgoDirectory.setText(os.path.normpath(directory))

    @staticmethod
    def _safe_filename(pipe):
        value = str(getattr(pipe, "Name", "pipe") or "pipe")
        value = re.sub(r"^[/\\]+", "", value)
        return re.sub(r'[<>:"/\\|?*]+', "_", value) + ".pdf"

    def _selected_rows(self):
        selected = sorted(
            {item.row() for item in self.tablePipes.selectedItems()}
        )
        if not selected:
            selected = list(range(self.tablePipes.rowCount))
        return selected

    def extractNow(self, *args):
        if not self.checkPdf3D.isChecked():
            QMessageBox.warning(
                self,
                self.tr("Pipe Extracts"),
                self.tr("Select .PDF (3D) for extraction."),
            )
            return
        rows = self._selected_rows()
        if not rows:
            QMessageBox.warning(
                self,
                self.tr("Pipe Extracts"),
                self.tr("Please add at least one pipe."),
            )
            return
        world = getattr(Project, "World", None) if Project is not None else None
        output_directory = os.path.abspath(self.textOutputDirectory.text)
        self.progressBar.setRange(0, len(rows))
        self.progressBar.setValue(0)
        self.buttonExtractNow.setEnabled(False)
        try:
            for position, row in enumerate(rows):
                item = self.tablePipes.item(row, 0)
                pipe = item.data(Qt.UserRole) if item is not None else None
                if not self._valid(pipe):
                    raise PipeExtract3DExportError(
                        self.tr("Pipe data is no longer valid.")
                    )
                output = os.path.join(
                    output_directory, self._safe_filename(pipe)
                )
                self.labelStatus.setText(
                    self.tr("Exporting %s")
                    % str(getattr(pipe, "Name", "") or "")
                )
                self._pdf3d_exporter(pipe, world, output)
                self.tablePipes.item(row, 3).setText(self.tr("Exported"))
                self.progressBar.setValue(position + 1)
                QCoreApplication.processEvents()
        except (OSError, PipeExtract3DExportError, TypeError, ValueError) as ex:
            self.labelStatus.setText(self.tr("Export failed"))
            QMessageBox.critical(
                self, self.tr("3D PDF Export"), str(ex)
            )
            return
        finally:
            self.buttonExtractNow.setEnabled(True)

        self.labelStatus.setText(self.tr("Completed"))
        QMessageBox.information(
            self,
            self.tr("Pipe Extracts"),
            self.tr("3D PDF export completed."),
        )


def Show():
    global _dialog
    _dialog = PipeExtractsDialog(MainWindow)
    _dialog.setAttribute(Qt.WA_DeleteOnClose)
    _dialog.show()
    return _dialog
