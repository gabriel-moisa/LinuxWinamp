"""Player tools that stay open across tray visibility changes."""

from PyQt6 import sip
from PyQt6.QtCore import QEventLoop, Qt
from PyQt6.QtWidgets import QDialog


class PlayerDialog(QDialog):
    in_tray = False

    def exec(self):
        # QDialog.exec() exits on *hide*, discarding a settings edit. Wait
        # for a decision instead, even if the whole player is hidden meanwhile.
        loop = QEventLoop()
        self.finished.connect(loop.quit)
        self.destroyed.connect(loop.quit)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.show()
        if self.isVisible():
            loop.exec()
        return self.DialogCode.Rejected if sip.isdeleted(self) else self.result()

    def done(self, result):
        self.in_tray = False
        super().done(result)
