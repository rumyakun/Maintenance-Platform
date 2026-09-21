from importlib.metadata import version


def test_pinned_runtime_dependencies_are_available() -> None:
    assert version("fastapi") == "0.141.1"
    assert version("pydantic") == "2.13.5"
    assert version("uvicorn") == "0.53.0"
    assert version("httpx") == "0.28.1"
    assert version("pytest") == "9.1.1"
