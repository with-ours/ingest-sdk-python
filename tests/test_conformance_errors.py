# File generated from our OpenAPI spec by Stainless. See CONTRIBUTING.md for details.

from __future__ import annotations

import threading
from typing import Any, Dict, List, Type, Generator
from contextlib import contextmanager
from http.server import HTTPServer, BaseHTTPRequestHandler

import pytest

from ours_privacy import OursPrivacy, APIStatusError
from ours_privacy._models import FinalRequestOptions
from ours_privacy._exceptions import BadRequestError, AuthenticationError, InternalServerError
from ours_privacy._base_client import httpx


@contextmanager
def serve(respond: Dict[str, Any]) -> Generator[str, None, None]:
    """Answers every request with `respond` from a free loopback port."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = str(respond["body"]).encode("utf-8")
            self.send_response(int(respond["status"]))
            for name, value in dict(respond["headers"]).items():
                self.send_header(str(name), str(value))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def assert_status_error(
    *,
    respond: Dict[str, Any],
    method: str,
    error: Type[APIStatusError],
    status: int,
    body: object,
    raw_body: str,
    message_excludes: List[str],
) -> None:
    with serve(respond) as base_url, httpx.Client(trust_env=False) as http_client:
        client = OursPrivacy(
            base_url=base_url,
            http_client=http_client,
            max_retries=0,
        )
        with pytest.raises(APIStatusError) as caught:
            client.request(httpx.Response, FinalRequestOptions.construct(method=method.lower(), url="/conformance"))

    assert isinstance(caught.value, error)
    assert caught.value.status_code == status
    assert caught.value.response.text == raw_body
    # The parsed JSON body. When the body isn't JSON, `body` holds its text.
    assert caught.value.body == (raw_body.strip() if body is None else body)
    for text in message_excludes:
        assert text not in str(caught.value)
        assert text not in repr(caught.value)


def test_gce05_an_html_502_raises_the_server_error_and_keeps_its_body() -> None:
    "GC-E5 an HTML 502 raises the server error and keeps its body"
    assert_status_error(
        respond={
            "status": 502,
            "headers": {"Content-Type": "text/html"},
            "body": "<html>\r\n<head><title>502 Bad Gateway</title></head>\r\n<body><h1>502 Bad Gateway</h1></body>\r\n</html>\r\n",
        },
        method="GET",
        error=InternalServerError,
        status=502,
        body=None,
        raw_body="<html>\r\n<head><title>502 Bad Gateway</title></head>\r\n<body><h1>502 Bad Gateway</h1></body>\r\n</html>\r\n",
        message_excludes=[],
    )


def test_gce05_an_empty_500_raises_the_server_error() -> None:
    "GC-E5 an empty 500 raises the server error"
    assert_status_error(
        respond={"status": 500, "headers": {}, "body": ""},
        method="GET",
        error=InternalServerError,
        status=500,
        body=None,
        raw_body="",
        message_excludes=[],
    )


def test_gce05_a_plain_text_401_raises_the_authentication_error_without_printing_its_body() -> None:
    "GC-E5 a plain-text 401 raises the authentication error without printing its body"
    assert_status_error(
        respond={
            "status": 401,
            "headers": {"Content-Type": "text/plain"},
            "body": "Unauthorized: token=SENTINEL_SECRET_DO_NOT_LOG",
        },
        method="GET",
        error=AuthenticationError,
        status=401,
        body=None,
        raw_body="Unauthorized: token=SENTINEL_SECRET_DO_NOT_LOG",
        message_excludes=["SENTINEL_SECRET_DO_NOT_LOG"],
    )


def test_gce07_a_json_400_raises_the_bad_request_error_with_its_parsed_and_raw_body() -> None:
    "GC-E7 a JSON 400 raises the bad request error with its parsed and raw body"
    assert_status_error(
        respond={
            "status": 400,
            "headers": {"Content-Type": "application/json"},
            "body": '{"error":"Invalid event","details":"name is required"}',
        },
        method="GET",
        error=BadRequestError,
        status=400,
        body={"error": "Invalid event", "details": "name is required"},
        raw_body='{"error":"Invalid event","details":"name is required"}',
        message_excludes=[],
    )
