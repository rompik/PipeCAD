from PythonQt.QtCore import *
from PythonQt.QtGui import *

import os
import importlib
import traceback

from PipeCAD.Style import apply_widget_style
from PipeCAD.Developer.FilterControls import create_filter_controls


def _python_library_paths():
    return [
        path
        for path in os.getenv("PYTHONPATH", "").split(os.pathsep)
        if path and "site-packages" not in path
    ]


def _module_name(file_path, library_path):
    relative_path = os.path.relpath(file_path, library_path)
    module_path, extension = os.path.splitext(relative_path)
    if extension != ".py":
        return None
    return ".".join(module_path.split(os.sep))


def _module_reloaded_message(module):
    return QCoreApplication.translate(
        "Common", "<module '%s' is reloaded>"
    ) % module


class LibrariesDialog(QDialog):
    def __init__(self, parent = None):
        QDialog.__init__(self, parent)
        apply_widget_style(self)
        
        self.PythonLibraries = _python_library_paths()
        self.PythonFiles = []
        self.pendingReload = None
        self.iconsLibraryPath = os.path.join(
            QCoreApplication.applicationDirPath(), "icons"
        )
       
        self.setupUi()
    # __init__

    def setupUi(self):
        
        self.setWindowTitle(self.tr("PipeCAD - Reload Python Libraries"))
        
        self.txtSearch, self.btnFilterClear = create_filter_controls(
            self, os.path.join(self.iconsLibraryPath, "common"), self.callSearch,
            self.tr("Filter Python libraries"), self.tr("Clear"), self.tr("Clear Filter"),
        )
        
        self.lstLibrariesFiles = QListWidget()
        self.lstLibrariesFiles.setSelectionMode(1)
        self.lstLibrariesFiles.setMinimumSize( 350, 300 )  
        self.lstLibrariesFiles.setMaximumSize( 350, 300 )  
        
        
        self.btnReload = QPushButton(self.tr("Reload"))
        self.btnReload.setObjectName("primary")
        self.btnReload.setMinimumWidth(350)
        self.reloadStatus = QLabel(self)
        self.reloadStatus.setObjectName("muted")
        self.reloadStatus.setWordWrap(True)

        self.reloadTimer = QTimer(self)
        self.reloadTimer.setSingleShot(True)
        self.reloadTimer.timeout.connect(self._finishReload)
        
        self.hBoxLayFilter = QHBoxLayout()
        self.hBoxLayFilter.addWidget(self.txtSearch)
        self.hBoxLayFilter.addWidget(self.btnFilterClear)
        
        self.vBoxLayMain = QVBoxLayout(self)
        self.vBoxLayMain.addLayout(self.hBoxLayFilter)
        self.vBoxLayMain.addWidget(self.lstLibrariesFiles)
        self.vBoxLayMain.addWidget(self.btnReload)
        self.vBoxLayMain.addWidget(self.reloadStatus)
        
        self.callCollect()
         
        # Callbacks
        self.btnReload.clicked.connect(self.callReload)
        self.lstLibrariesFiles.itemSelectionChanged.connect(self._selectionChanged)
        self._selectionChanged()
        
    def _updateReloadButton(self):
        self.btnReload.setEnabled(
            self.pendingReload is None and bool(self.lstLibrariesFiles.selectedItems())
        )

    def _selectionChanged(self, *args):
        self._updateReloadButton()
        if self.pendingReload is None:
            items = self.lstLibrariesFiles.selectedItems()
            if items:
                self.reloadStatus.setText(self.tr("Ready to reload: %s") % items[0].text())
            else:
                self.reloadStatus.setText(self.tr("Select a library to reload."))

    def callReload(self, *args):
        if self.pendingReload is not None:
            return
        items = self.lstLibrariesFiles.selectedItems()
        if not items:
            self._selectionChanged()
            return
        self.pendingReload = str(items[0].text())
        self._updateReloadButton()
        self.reloadStatus.setText(self.tr("Reloading: %s...") % self.pendingReload)
        self.reloadStatus.repaint()
        self.btnReload.repaint()
        self.reloadTimer.start(0)

    def _finishReload(self):
        name = self.pendingReload
        error_message = None
        try:
            importlib.reload(importlib.import_module(name))
        except Exception as error:
            traceback.print_exc()
            self.reloadStatus.setText(self.tr("Reload failed: %s") % name)
            error_message = "%s: %s" % (type(error).__name__, error)
        else:
            self.reloadStatus.setText(self.tr("Reloaded: %s") % name)
            print(_module_reloaded_message(name))
        finally:
            self.pendingReload = None
            self._updateReloadButton()
        if error_message is not None:
            QMessageBox.critical(
                self, self.tr("Reload Python Libraries"),
                self.tr("Could not reload %s:\n%s") % (name, error_message),
            )

    def callSearch(self):
        self.lstLibrariesFiles.clear()
        for macro in self.PythonFiles:
            if self.txtSearch.text.upper() in macro.upper():
                self.lstLibrariesFiles.addItem(macro)

    def callCollect(self):
        for sLib in self.PythonLibraries:
            full_file_paths = self.get_filepaths(sLib)
            for macro in full_file_paths:
                module = _module_name(macro, sLib)
                if module is not None:
                    self.PythonFiles.append(module)
                    self.lstLibrariesFiles.addItem(module)
        self.lstLibrariesFiles.sortItems()

    def tr(self, text, comment=None):
        return QCoreApplication.translate(self.__class__.__name__, text, comment)
    
            
    def get_filepaths(self, directory):
        """
        This function will generate the file names in a directory 
        tree by walking the tree either top-down or bottom-up. For each 
        directory in the tree rooted at directory top (including top itself), 
        it yields a 3-tuple (dirpath, dirnames, filenames).
        """
        file_paths = []  # List which will store all of the full filepaths.

        # Walk the tree.
        for root, _, files in os.walk(directory):
            for filename in files:
                if filename.endswith(".py") and "__.py" not in filename:
                    # Join the two strings in order to form the full filepath.
                    filepath = os.path.join(root, filename)
                    file_paths.append(filepath)  # Add it to the list.

        return file_paths  # Self-explanatory.
        # Types dictionary 

# Singleton Instance.
aLibraryReload = LibrariesDialog()
          
def show():
    aLibraryReload.show()
# Show

def reload():  
    PythonLibraries = _python_library_paths()
    for sLib in PythonLibraries:
        full_file_paths = aLibraryReload.get_filepaths(sLib)
        for macro in full_file_paths:
            module = _module_name(macro, sLib)
            if module is None:
                continue
            importlib.reload(importlib.import_module(module))
            print(_module_reloaded_message(module))
   