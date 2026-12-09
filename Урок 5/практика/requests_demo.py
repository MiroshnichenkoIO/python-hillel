"""Модуль requests: то же самое, что socket, но человеческим языком.

Сервер поднимаем свой, чтобы пример работал без интернета.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

HOST = "127.0.0.1"
PORT = 50081
BASE_URL = f"http://{HOST}:{PORT}"


class Handler(BaseHTTPRequestHandler):
    """Мини-сервер: отдаёт пользователей и принимает новых."""

    protocol_version = "HTTP/1.1"
    users = {1: "Ihor", 2: "Olena"}

    def do_GET(self) -> None:
        """Ответить на GET."""
        if self.path.startswith("/users"):
            self.reply(200, {"users": self.users})
        else:
            self.reply(404, {"error": f"нет такого пути: {self.path}"})

    def do_POST(self) -> None:
        """Создать пользователя из тела запроса."""
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        name = payload.get("name")
        if not name:
            self.reply(400, {"error": "нужно поле 'name'"})
            return
        user_id = max(self.users) + 1
        self.users[user_id] = name
        self.reply(201, {"id": user_id, "name": name})

    def reply(self, status: int, payload: dict) -> None:
        """Отправить JSON-ответ с нужным кодом."""
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Не засорять вывод служебными строками."""


def show(response: requests.Response) -> None:
    """Показать главное из ответа."""
    print(f"{response.request.method:<5} {response.url}")
    print(f"  статус: {response.status_code} {response.reason}, ok={response.ok}")
    print(f"  тип: {response.headers['Content-Type']}")
    print(f"  тело: {response.json()}")


def main() -> None:
    """Сходить на свой сервер разными методами."""
    server = HTTPServer((HOST, PORT), Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    show(requests.get(f"{BASE_URL}/users", params={"age": 18}, timeout=5))
    show(requests.post(f"{BASE_URL}/users", json={"name": "Taras"}, timeout=5))
    show(requests.post(f"{BASE_URL}/users", json={}, timeout=5))
    show(requests.get(f"{BASE_URL}/orders", timeout=5))

    with requests.Session() as session:
        session.headers.update({"User-Agent": "urok5-client/1.0"})
        show(session.get(f"{BASE_URL}/users", timeout=5))

    try:
        requests.get("http://127.0.0.1:1/users", timeout=2).raise_for_status()
    except requests.RequestException as error:
        print("Ошибка сети:", type(error).__name__)

    server.shutdown()
    thread.join()


if __name__ == "__main__":
    main()
