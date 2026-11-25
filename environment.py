from .errors import TempestRuntimeError


class Environment:
    __slots__ = ('parent', 'vars', 'consts')

    def __init__(self, parent=None):
        self.parent = parent
        self.vars = {}
        self.consts = set()

    def get(self, name):
        if name in self.vars:
            return self.vars[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise TempestRuntimeError(f"undefined variable '{name}'")

    def set(self, name, value):
        env = self
        while env is not None:
            if name in env.vars:
                if name in env.consts:
                    raise TempestRuntimeError(f"cannot reassign const '{name}'")
                env.vars[name] = value
                return
            env = env.parent
        self.vars[name] = value

    def declare(self, name, value, const=False):
        self.vars[name] = value
        if const:
            self.consts.add(name)