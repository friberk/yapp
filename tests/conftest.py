# conftest.py
import pytest

def pytest_addoption(parser):
    group = parser.getgroup("pcre-compat")
    group.addoption(
        "--run-pcre-compat",
        action="store_true",
        default=False,
        help="Run PCRE compatibility tests (opt-in).",
    )
    group.addoption(
        "--pcre-compat-limit",
        action="store",
        type=int,
        default=None,
        help="Max number of regex patterns to process.",
    )
    group.addoption(
        "--pcre-compat-output-dir",
        action="store",
        default="tests/artifacts/pcre-compat",
        help="Directory for JSONL outputs.",
    )
    group.addoption(
        "--pcre-compat-progress-every",
        action="store",
        type=int,
        default=250,
        help="Print progress every N patterns (0 to disable).",
    )
    group.addoption(
        "--pcre-compat-live",
        action="store_true",
        default=False,
        help="Print each disagreement immediately (requires -s).",
    )
    group.addoption(
        "--pcre-compat-fsync-every",
        action="store",
        type=int,
        default=1,
        help="Call os.fsync() after every N lines written (0=disable).",
    )

def pytest_configure(config):
    # Register the marker so -q/--strict-markers won't complain
    config.addinivalue_line(
        "markers",
        "pcre_compat: PCRE<->YAPP compatibility tests (use --run-pcre-compat to run).",
    )

def pytest_collection_modifyitems(config, items):
    """Skip pcre_compat tests unless --run-pcre-compat is provided."""
    if config.getoption("--run-pcre-compat"):
        return
    skip_marker = pytest.mark.skip(reason="Skipped by default. Use --run-pcre-compat to run.")
    for item in items:
        if any(mark.name == "pcre_compat" for mark in item.iter_markers()):
            item.add_marker(skip_marker)
