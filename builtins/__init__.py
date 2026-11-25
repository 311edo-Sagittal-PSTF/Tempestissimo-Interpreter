from . import mathlib, stringlib, oslib, timelib, randomlib, iolib, jsonlib

BUILTIN_MODULES = {
    'math':   mathlib.build,
    'string': stringlib.build,
    'os':     oslib.build,
    'time':   timelib.build,
    'random': randomlib.build,
    'io':     iolib.build,
    'json':   jsonlib.build,
}