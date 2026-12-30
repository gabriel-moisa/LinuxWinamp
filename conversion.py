"""Convert one audio track without exposing a partial result."""

from pathlib import Path

from PyQt6.QtCore import QFile, QProcess, QTemporaryDir, pyqtSignal

from replaygain import FIELDS as GAIN_FIELDS


def _single_metadata():
    # Vorbis comments live on the audio stream. ID3 and MP4 tags are global.
    # Preserve both, except measurements that describe the old samples.
    keys = (*GAIN_FIELDS, "replaygain-reference-loudness", "iTunNORM")
    names = {name for key in keys for name in (key, key.replace("-", "_"))}
    args = ["-map_metadata", "0", "-map_metadata", "0:s:a:0"]
    for key in sorted(names):
        args.extend(("-metadata", key + "=", "-metadata:s:a:0", key + "="))
    return args


def encoding_args(src, output, options=None):
    """Use only the first audio stream and fail on decoding errors or empty output."""
    return [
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
        "-protocol_whitelist",
        "file",
        "-i",
        str(src),
        "-map",
        "0:a:0",
        "-vn",
        *(_single_metadata() if options is None else options),
        str(output),
    ]


def percentage(line, seconds):
    key, _, value = line.partition(b"=")
    if seconds and key == b"out_time_us" and value.strip().isdigit():
        return min(99, int(int(value) / (seconds * 10000)))
    return None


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
        self.start("ffmpeg", encoding_args(src, self.output))

    def cancel(self):
        self.cancelled = True
        if self.state() == QProcess.ProcessState.Starting:
            self.started.connect(self.kill)
        else:
            self.kill()

    def read_progress(self):
        while self.canReadLine():
            value = percentage(bytes(self.readLine()), self.seconds)
            if value is not None:
                self.progress.emit(value)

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
