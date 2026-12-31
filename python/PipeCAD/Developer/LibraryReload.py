from PythonQt.QtCore import *
from PythonQt.QtGui import *

import os
import importlib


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
        
        self.PythonLibraries = _python_library_paths()
        self.PythonFiles = []
        self.iconsLibraryPath = os.path.join(
            QCoreApplication.applicationDirPath(), "icons"
        )
        print("Icon folder path: {}".format(self.iconsLibraryPath))
        
        self.setupUi()
    # __init__

    def setupUi(self):
        
        self.setWindowTitle(self.tr("PipeCAD - Reload Python Libraries"))
        
        self.txtSearch = QLineEdit("")
        
        self.btnFilterClear = QPushButton("")
        self.btnFilterClear.setToolTip(self.tr("Clear Filter"))
        self.btnFilterClear.setIcon(
            QIcon(os.path.join(self.iconsLibraryPath, "common", "filter_clear.svg"))
        )
        self.btnFilterClear.setIconSize( QSize( 16, 16 ) )
        self.btnFilterClear.setMinimumSize( 24, 24 )  
        self.btnFilterClear.setMaximumSize( 24, 24 )  
        
        self.lstLibrariesFiles = QListWidget()
        self.lstLibrariesFiles.setSelectionMode(1)
        self.lstLibrariesFiles.setMinimumSize( 350, 300 )  
        self.lstLibrariesFiles.setMaximumSize( 350, 300 )  
        
        
        self.btnReload = QPushButton(self.tr("Reload"))
        self.btnReload.setMinimumSize( 350, 24 )  
        self.btnReload.setMaximumSize( 350, 24 )  
        
        self.hBoxLayFilter = QHBoxLayout()
        self.hBoxLayFilter.addWidget(self.txtSearch)
        self.hBoxLayFilter.addWidget(self.btnFilterClear)
        
        self.vBoxLayMain = QVBoxLayout(self)
        self.vBoxLayMain.addLayout(self.hBoxLayFilter)
        self.vBoxLayMain.addWidget(self.lstLibrariesFiles)
        self.vBoxLayMain.addWidget(self.btnReload)
        
        self.callCollect()
         
        # Callbacks
        self.txtSearch.textChanged.connect(self.callSearch)
        self.btnFilterClear.clicked.connect(self.callFilterClear)
        self.btnReload.clicked.connect(self.callReload)
        
    def callReload(self):
        for item in self.lstLibrariesFiles.selectedItems():
            importlib.reload(importlib.import_module(item.text()))
            print(_module_reloaded_message(item.text()))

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
    
    def callFilterClear(self):
        self.lstLibrariesFiles.clear()
        self.txtSearch.clear()

        for macro in self.PythonFiles:
            if self.txtSearch.text.upper() in macro.upper():
                self.lstLibrariesFiles.addItem(macro)
            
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
   