"""Per-player routing via GStreamer's PulseAudio and PipeWire-Pulse clients."""

import os

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst

UNAVAILABLE = "Audio output unavailable. Using the system default."


def testing():
    return bool(
        os.getenv("LINXAMP_TEST_SINK")
        or os.getenv("LINUXWINAMP_TEST_SINK")
        or os.getenv("UNDA_TEST_SINK")
    )


def description(name):
    """Keep device names out of GStreamer's pipeline description parser."""
    if testing():
        return "fakesink name=test-output sync=true"
    return "pulsesink name=audio-output" if name else "autoaudiosink name=audio-output"


def pulse_sink(audio):
    """Find either the explicit sink or the one autoaudiosink already opened."""
    sink = audio.get_by_name("audio-output")
    if sink and sink.get_factory().get_name() == "autoaudiosink":
        sink = sink.get_child_by_index(0)
    if sink and sink.get_factory().get_name() == "pulsesink":
        return sink
    return None


def route(audio, name):
    sink = pulse_sink(audio)
    if sink is None:
        return not name
    # Setting None would only clear the preferred target for the next stream.
    # This special PulseAudio name moves an already running or corked stream.
    sink.props.device = name or "@DEFAULT_SINK@"
    return True


def _devices(provider):
    result = {}
    for device in provider.get_devices():
        if device.get_device_class() != "Audio/Sink":
            continue
        sink = device.create_element(None)
        if not sink:
            continue
        # The Pulse name is stable across server restarts, unlike the index.
        name = sink.props.device
        if name and len(name) <= 255 and name.isprintable():
            result[name] = device.get_display_name() or name
    labels = list(result.values())
    return {
        name: f"{label} ({name})" if labels.count(label) > 1 else label
        for name, label in sorted(result.items(), key=lambda item: item[1].casefold())
    }


class Outputs:
    """Only subscribe to hardware changes while a device is explicitly selected."""

    def __init__(self):
        self.provider = None

    def devices(self, *, watch=False):
        if testing():
            return {}
        try:
            if self.provider:
                return _devices(self.provider)
            provider = Gst.DeviceProviderFactory.get_by_name("pulsedeviceprovider")
            if not provider:
                return {}
            if watch:
                if not provider.start():
                    return {}
                self.provider = provider
            return _devices(provider)
        except (GLib.Error, OSError, RuntimeError, TypeError):
            return {}

    def missing(self, name):
        if not self.provider:
            return False
        # The provider maintains a live snapshot. Drain device events once,
        # without probing hardware on each playback tick.
        bus = self.provider.get_bus()
        if not bus.pop():
            return False
        while bus.pop():
            pass
        return name not in self.devices()

    def close(self):
        if self.provider:
            self.provider.stop()
            self.provider = None
