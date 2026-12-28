"""Convert one audio track without exposing a partial result."""

from pathlib import Path

from PyQt6.QtCore import QFile, QProcess, QTemporaryDir, pyqtSignal


class Conversion(QProcess):
    progress = pyqtSignal(int)
    completed = pyqtSignal(str)

    def __init__(self, path, seconds, parent):
        super().__init__(parent)
        self.path = Path(path).absolute()
        self.seconds = seconds
        self.cancelled = False
        self.stderr = b""
        self.stage = QTemporaryDir(str(self.path.parent / ".linuxwinamp-XXXXXX"))
        self.readyReadStandardOutput.connect(self.read_progress)
        self.readyReadStandardError.connect(self.read_error)
        self.finished.connect(self.finish)
        self.errorOccurred.connect(self.process_error)

    def encode(self, src):
        if not self.stage.isValid():
            return self.completed.emit(self.stage.errorString())
        self.output = self.stage.filePath("audio" + self.path.suffix.lower())
        self.start(
            "ffmpeg",
            [
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-xerror",
                "-abort_on",
                "empty_output",
                "-progress",
                "pipe:1",
                "-nostats",
                "-i",
                src,
                "-map",
                "0:a:0",
                "-vn",
                self.output,
            ],
        )

    def cancel(self):
        self.cancelled = True
        if self.state() == QProcess.ProcessState.Starting:
            self.started.connect(self.kill)
        else:
            self.kill()

    def read_progress(self):
        while self.canReadLine():
            key, _, value = bytes(self.readLine()).partition(b"=")
            if self.seconds and key == b"out_time_us" and value.strip().isdigit():
                self.progress.emit(min(99, int(int(value) / (self.seconds * 10000))))

    def read_error(self):
        self.stderr = (self.stderr + bytes(self.readAllStandardError()))[-4096:]

    def process_error(self, error):
        # A crash or kill also emits finished. A missing executable does not.
        if error == QProcess.ProcessError.FailedToStart:
            self.finish(-1, QProcess.ExitStatus.CrashExit)

    def finish(self, code, status):
        message = ""
        if not self.cancelled:
            if code or status != QProcess.ExitStatus.NormalExit:
                message = self.stderr.decode(errors="replace").strip() or self.errorString()
            else:
                # The staging directory is on the target filesystem. QFile refuses
                # to rename over another file, even one created during encoding.
                output = QFile(self.output)
                if not output.rename(str(self.path)):
                    message = f"{self.path.name} · {output.errorString()}"
        self.stage.remove()
        self.completed.emit(message)
