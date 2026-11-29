import json
import re
from contextlib import closing, contextmanager, suppress
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from itertools import count
from urllib.parse import urlsplit

from django.conf import settings

from .models import Submission

LANGUAGES = ("python", "cpp", "javascript")
MAX_CASES = 100
MAX_RESPONSE_BYTES = 24 * 1024 * 1024
next_origin = count()
Status = Submission.Status
EXECUTION_STATUSES = {
    Status.COMPLETED, Status.COMPILATION_ERROR, Status.RUNTIME_ERROR,
    Status.TIME_LIMIT, Status.OUTPUT_LIMIT, Status.JUDGE_ERROR,
}


@dataclass
class Result:
    status: str
    stdout: str = ""
    stderr: str = ""


class JudgeUnavailable(Exception):
    pass


def connection(timeout, origin):
    url = urlsplit(origin)
    if url.scheme not in ("http", "https") or not url.hostname:
        raise ValueError("JUDGE_URL must be an HTTP or HTTPS origin.")
    transport = HTTPSConnection if url.scheme == "https" else HTTPConnection
    return transport(url.hostname, url.port, timeout=timeout)


def initial_request(path, payload):
    origins = settings.JUDGE_URLS or (settings.JUDGE_URL,)
    start = next(next_origin) % len(origins)
    for origin in origins[start:] + origins[:start]:
        try:
            return origin, request_json("POST", path, payload, origin=origin)
        except (JudgeUnavailable, ConnectionRefusedError):
            continue
    raise JudgeUnavailable("No judge accepted this job.")


def execute(language, source, inputs):
    _, data = initial_request("/v1/execute", {"language": language, "source": source, "inputs": inputs})
    results = [parse_result(result) for result in data["results"]]
    if not 0 < len(results) <= len(inputs):
        raise ValueError("Invalid results from judge.")
    return results


def request_json(method, path, payload=None, *, timeout=70, origin=None):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.JUDGE_TOKEN}",
    }
    with closing(connection(timeout, origin or settings.JUDGE_URL)) as client:
        client.request(method, path, body, headers)
        response = client.getresponse()
        if response.status == 503:
            raise JudgeUnavailable("Judge is busy.")
        if response.status == 404 and path.startswith("/v1/batches/"):
            raise JudgeUnavailable("Judge lost the batch.")
        if response.status not in (200, 201):
            raise ValueError(f"Judge returned HTTP {response.status}.")
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("Judge response exceeded its size limit.")
    return json.loads(body)


def parse_result(data):
    result = Result(**data)
    if (
        result.status not in EXECUTION_STATUSES
        or not isinstance(result.stdout, str) or not isinstance(result.stderr, str)
    ):
        raise ValueError("Invalid result from judge.")
    return result


@contextmanager
def execute_cases(language, source, inputs):
    """Request each next case only after the caller consumes the previous result."""
    origin, data = initial_request("/v1/batches", {"language": language, "source": source, "inputs": inputs})
    if "result" in data:
        yield iter([parse_result(data["result"])])
        return
    batch_id = data["id"]
    if not isinstance(batch_id, str) or not re.fullmatch(r"[0-9a-f]{32}", batch_id):
        raise ValueError("Invalid batch ID from judge.")
    path = f"/v1/batches/{batch_id}"

    def results():
        for _ in inputs:
            data = request_json("POST", f"{path}/next", timeout=12, origin=origin)
            result = parse_result(data["result"])
            yield result
            if result.status != Status.COMPLETED:
                break

    try:
        yield results()
    finally:
        with suppress(OSError, HTTPException, ValueError, JudgeUnavailable):
            request_json("DELETE", path, timeout=2, origin=origin)
