"""Bind before launching, so checks cannot target an unrelated local listener."""

import os
import socket
import time
from contextlib import contextmanager
from threading import Thread
from unittest.mock import patch

import uvicorn


@contextmanager
def serving(app, env, port):
    with patch.dict(os.environ, env, clear=True), socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="warning")
        )
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                if not worker.is_alive():
                    raise RuntimeError("API startup failed")
                time.sleep(0.2)
            else:
                raise RuntimeError("API startup timed out")
            yield
        finally:
            server.should_exit = True
            worker.join(12)
            if worker.is_alive():
                raise RuntimeError("Server did not stop")
