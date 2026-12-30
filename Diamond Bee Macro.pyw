import os
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))

# The detection process imports this file too, so nothing may run outside this check.
if __name__ == "__main__":
    try:
        from diamondbee.window import main
        main(os.path.join(HERE, "data"))
    except Exception:
        # There is no console window, so say what went wrong.
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, traceback.format_exc()[-1500:],
                                         "Diamond Bee Macro", 0x10)