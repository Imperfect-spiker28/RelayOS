import importlib


def test_init_has_version() -> None:
    if 'relayos':
        mod = importlib.import_module('relayos')
        assert hasattr(mod, '__version__')
