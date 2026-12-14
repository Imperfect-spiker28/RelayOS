import importlib


def test_package_importable() -> None:
    mod = importlib.import_module('relayos')
    assert mod is not None
