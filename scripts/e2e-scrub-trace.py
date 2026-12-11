"""Retain action history and DOM screenshots, never raw HTTP credentials or bodies."""

import json
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

SENSITIVE = re.compile(
    r"authorization|cookie|csrf|nonce|password|secret|token|api.?key|signature",
    re.IGNORECASE,
)


def clean(value: object, key: str = "") -> object:
    if SENSITIVE.search(key) or key in {"postData", "body", "text", "_sha1"}:
        return "[redacted]"
    if isinstance(value, dict):
        if "name" in value and "value" in value:
            return {"name": value["name"], "value": "[redacted]"}
        return {k: clean(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(item, key) for item in value]
    if isinstance(value, str):
        if key in {"url", "documentURL", "href"} and value.startswith(
            ("http:", "https:")
        ):
            url = urlsplit(value)
            return urlunsplit((url.scheme, url.netloc.split("@")[-1], url.path, "", ""))
        value = re.sub(
            r"https?://[^\s<>\"')]+",
            lambda m: urlunsplit(
                (
                    urlsplit(m[0]).scheme,
                    urlsplit(m[0]).netloc.split("@")[-1],
                    urlsplit(m[0]).path,
                    "",
                    "",
                )
            ),
            value,
        )
        value = re.sub(
            r"(?i)(authorization|cookie|csrf|nonce|password|secret|token|api.?key|signature)[\"']?\s*[:=]\s*[^\s,;]+",
            r"\1=[redacted]",
            value,
        )
        value = re.sub(r"(?i)\b(Bearer|Basic)\s+[^\s,;]+", "[redacted]", value)
        value = re.sub(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+", "[redacted JWT]", value)
        return value
    return value


def scrub(source: Path, destination: Path) -> None:
    with (
        zipfile.ZipFile(source) as original,
        zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for name in original.namelist():
            data = original.read(name)
            if name.endswith((".trace", ".network")):
                lines = [
                    json.dumps(clean(json.loads(line)), separators=(",", ":"))
                    for line in data.decode().splitlines()
                    if line
                ]
                target.writestr(name, "\n".join(lines))
            elif name.endswith(".stacks"):
                target.writestr(name, json.dumps(clean(json.loads(data))))
            elif name.startswith("resources/") and data.startswith(
                (b"\x89PNG", b"\xff\xd8\xff")
            ):
                # Only screenshot pixels survive. HTTP response blobs never do.
                target.writestr(name, data)


if __name__ == "__main__":
    scrub(Path(sys.argv[1]), Path(sys.argv[2]))
