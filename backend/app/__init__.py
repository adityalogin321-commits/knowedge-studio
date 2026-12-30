"""knowedge Studio backend package — global Windows zero-CMD-flash guard."""
import sys
import subprocess as _sp

if sys.platform == "win32" and not getattr(_sp.Popen, "_knowedge_silent", False):
    _orig_popen = _sp.Popen

    class _SilentPopen(_orig_popen):
        _knowedge_silent = True

        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000
            if kwargs.get("startupinfo") is None:
                si = _sp.STARTUPINFO()
                si.dwFlags |= _sp.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                kwargs["startupinfo"] = si
            super().__init__(*args, **kwargs)

    _sp.Popen = _SilentPopen
