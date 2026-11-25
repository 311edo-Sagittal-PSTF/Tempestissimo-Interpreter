class TempestError(Exception):
    pass


class LexError(TempestError):
    def __init__(self, msg, line, col):
        super().__init__(msg)
        self.line = line
        self.col = col


class ParseError(TempestError):
    def __init__(self, msg, line, col):
        super().__init__(msg)
        self.line = line
        self.col = col


class TempestRuntimeError(TempestError):
    def __init__(self, msg, line=None, col=None):
        super().__init__(msg)
        self.line = line
        self.col = col


class TempestThrow(TempestError):
    def __init__(self, value):
        super().__init__()
        self.value = value