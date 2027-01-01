"""Run separately with X11 or Wayland and Qt OpenGL widgets."""

from PyQt6.QtTest import QTest

import appearance_tools
from skin import MODERN
from test_linxamp import WindowCase


class OpenGLDisplay(WindowCase):
    def test_gl_window(self):
        self.w.set_skin(MODERN)
        panel = self.w.desk.panels["main"]
        appearance_tools.toggle_gpu(panel)
        QTest.qWait(250)
        self.assertTrue(panel.visual_window.gpu.isValid())
        self.assertFalse(panel.visual_window.gpu.grabFramebuffer().isNull())
        appearance_tools.toggle_gpu(panel)
        panel.visual_window.close()
