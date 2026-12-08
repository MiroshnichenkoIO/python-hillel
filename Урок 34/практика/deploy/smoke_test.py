"""Перевірка після деплою: SPA, статика, API, JWT. Секрети з .env не друкує."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://localhost:8034"
HERE = Path(__file__).parent


def read_env():
    """Значення з .env."""
    env = {}
    for line in (HERE / ".env").read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and not name.startswith("#"):
            env[name] = value
    return env


def request(path, data=None, token=None):
    """Статус, заголовки, тіло."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read()


def check(name, ok, detail=""):
    """Рядок звіту."""
    print(f"{'OK ' if ok else 'ERR'} {name} {detail}")
    return ok


def main():
    env = read_env()
    results = []

    status, headers, body = request("/")
    results.append(check("/ -> index.html", status == 200 and b'id="root"' in body,
                         headers.get("Cache-Control", "")))

    status, _, body = request("/books/1")
    results.append(check("/books/1 (маршрут SPA)", status == 200 and b'id="root"' in body))

    asset = body.split(b'src="')[1].split(b'"')[0].decode()
    status, headers, _ = request(asset)
    results.append(check(f"{asset}", status == 200, headers.get("Cache-Control", "")))

    status, _, _ = request("/static/admin/css/base.css")
    results.append(check("/static/ (collectstatic)", status == 200))

    status, _, body = request("/api/books/")
    results.append(check("GET /api/books/", status == 200, body[:80].decode()))

    credentials = {
        "username": env["DJANGO_SUPERUSER_USERNAME"],
        "password": env["DJANGO_SUPERUSER_PASSWORD"],
    }
    status, _, body = request("/api/token/", credentials)
    ok = check("POST /api/token/", status == 200)
    results.append(ok)
    if not ok:
        return 1
    access = json.loads(body)["access"]

    book = {
        "title": "Деплой без болю",
        "author": "Smoke Test",
        "price": "100.00",
        "published_date": "2026-12-08T00:00:00Z",
    }
    status, _, body = request("/api/books/", book, token=access)
    results.append(check("POST /api/books/ з JWT", status == 201, body[:80].decode()))

    status, _, body = request("/api/books/", book)
    results.append(check("POST без токена -> 401", status == 401))

    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
