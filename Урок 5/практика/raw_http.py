"""Сырой HTTP: как запрос и ответ выглядят в виде текста.

Поднимаем настоящий HTTP-сервер и отправляем ему запрос руками через socket.
"""

import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 50080
ENCODING = "utf-8"

REQUEST = (
    "GET /users?age=18 HTTP/1.1\r\n"
    f"Host: {HOST}:{PORT}\r\n"
    "User-Agent: urok5-client/1.0\r\n"
    "Accept: application/json\r\n"
    "Connection: close\r\n"
    "\r\n"
)


class Handler(BaseHTTPRequestHandler):
    """Обработчик, который отвечает JSON-строкой."""

    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        """Ответить на GET."""
        body = b'{"users": ["Ihor", "Olena"]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Не засорять вывод служебными строками сервера."""


def show(title: str, text: str) -> None:
    """Напечатать блок с видимыми границами строк."""
    print(f"--- {title} ---")
    head, _, body = text.partition("\r\n\r\n")
    for line in head.split("\r\n"):
        print(line)
    print("(пустая строка — конец заголовков)")
    if body:
        print(body)


def main() -> None:
    """Отправить сырой HTTP-запрос и показать сырой ответ."""
    server = HTTPServer((HOST, PORT), Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.connect((HOST, PORT))
        client.sendall(REQUEST.encode(ENCODING))
        raw = b""
        while chunk := client.recv(1024):
            raw += chunk

    show("ЗАПРОС", REQUEST)
    show("ОТВЕТ", raw.decode(ENCODING))

    server.shutdown()
    thread.join()


if __name__ == "__main__":
    main()
