from __future__ import annotations


class DetectorError(Exception):
    def __init__(self, error_class: str, message: str) -> None:
        self.error_class = error_class
        self.message = message
        super().__init__(message)


class DetectorUnavailable(DetectorError):
    pass
