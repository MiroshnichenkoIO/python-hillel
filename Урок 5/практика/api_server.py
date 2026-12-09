"""Учебный API-сервер, чтобы стучаться в него из Postman.

Запуск: python api_server.py
Остановка: Ctrl+C
Адрес: http://127.0.0.1:8000/users
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 8000


class Handler(BaseHTTPRequestHandler):
    """Отдаёт и принимает пользователей в формате JSON."""

    protocol_version = "HTTP/1.1"
    users: dict[int, str] = {1: "Ihor", 2: "Olena"}

    def do_GET(self) -> None:
        """Отдать список пользователей."""
        if self.path.startswith("/users"):
            self.reply(200, {"users": self.users})
        else:
            self.reply(404, {"error": f"нет такого пути: {self.path}"})

    def do_POST(self) -> None:
        """Создать пользователя из тела запроса."""
        payload = self.read_json()
        name = payload.get("name")
        if not name:
            self.reply(400, {"error": "нужно поле 'name'"})
            return
        user_id = max(self.users, default=0) + 1
        self.users[user_id] = name
        self.reply(201, {"id": user_id, "name": name})

    def do_DELETE(self) -> None:
        """Удалить пользователя по id из тела запроса."""
        user_id = self.read_json().get("id")
        if user_id not in self.users:
            self.reply(404, {"error": f"пользователя {user_id} нет"})
            return
        del self.users[user_id]
        self.reply(200, {"deleted": user_id})

    def read_json(self) -> dict:
        """Прочитать тело запроса как JSON."""
        length = int(self.headers.get("Content-Length", 0))
        if not length:
            return {}
        return json.loads(self.rfile.read(length))

    def reply(self, status: int, payload: dict) -> None:
        """Отправить JSON-ответ с нужным кодом."""
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    """Поднять сервер и держать его до Ctrl+C."""
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Сервер работает: http://{HOST}:{PORT}/users")
    print("Остановить: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлен")
        server.server_close()


if __name__ == "__main__":
    main()
