#!/usr/bin/python3
"""Compatibility entry point for existing LinuxWinamp launchers and imports."""

if __name__ == "__main__":
    import runpy

    runpy.run_module("linxamp", run_name="__main__", alter_sys=True)
else:
    import sys

    import linxamp

    sys.modules[__name__] = linxamp
