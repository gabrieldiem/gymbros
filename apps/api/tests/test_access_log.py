"""The access log keeps the request but not a secret in its query string."""

import logging

import pytest

from access_log import HideSecretQueries


def logged(path: str) -> str:
    """The line uvicorn writes for a GET of path, after the filter."""
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("10.0.0.1:5000", "GET", path, "1.1", 302),
        None,
    )
    assert HideSecretQueries().filter(record)
    return record.getMessage()


@pytest.mark.parametrize(
    "path",
    [
        "/api/auth/google/callback?code=4/0Ab-secret&state=s3cr3t",
        "/api/auth/google/callback/?code=4/0Ab-secret&state=s3cr3t",
        "/api/unsubscribe?u=0f0e&t=s3cr3t",
    ],
)
def test_it_hides_the_query_of_a_request_that_carries_a_secret(path):
    line = logged(path)

    assert "s3cr3t" not in line and "4/0Ab-secret" not in line
    assert f'"GET {path.partition("?")[0]}?[hidden] HTTP/1.1" 302' in line


@pytest.mark.parametrize("path", ["/api/climb?mode=week", "/api/auth/google/callback"])
def test_it_keeps_every_other_request_as_it_was(path):
    assert f'"GET {path} HTTP/1.1" 302' in logged(path)


def test_the_app_installs_it_on_uvicorns_access_logger():
    import main  # installs it on import

    assert main.app
    filters = logging.getLogger("uvicorn.access").filters
    assert sum(isinstance(f, HideSecretQueries) for f in filters) == 1
