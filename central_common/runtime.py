"""Load a Central library object only on explicit use of the optional database."""
from threading import Lock


_startup_lock = Lock()


def central_object(name):
    import jpype

    with _startup_lock:
        if not jpype.isJVMStarted():
            jpype.startJVM()
    return jpype.JClass(name).INSTANCE
