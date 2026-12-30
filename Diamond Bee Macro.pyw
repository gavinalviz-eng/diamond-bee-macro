import multiprocessing
import os
import sys
import traceback

# The .exe unpacks itself into a temporary folder, so its data goes next to the .exe instead.
HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))

# The detection process imports this file too, so nothing may run outside this check.
if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        from diamondbee.window import main
        main(os.path.join(HERE, "data"))
    except Exception:
        # There is no console window, so say what went wrong.
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, traceback.format_exc()[-1500:],
                                         "Diamond Bee Macro", 0x10)