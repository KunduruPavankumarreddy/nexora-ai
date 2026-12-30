"""Process-local cooldown for optional replicas. Never wrap authoritative writes."""

import time
from threading import Lock


class Cooldown:
    def __init__(self, delay=15, clock=time.monotonic):
        self.delay = delay
        self.clock = clock
        self.lock = Lock()
        self.until = None
        self.probing = False

    def allowed(self):
        with self.lock:
            if self.until is None:
                return True
            if self.clock() < self.until or self.probing:
                return False
            self.probing = True
            return True

    def finish(self, success):
        with self.lock:
            if not success:
                self.until = self.clock() + self.delay
            elif self.probing:
                self.until = None
            self.probing = False
