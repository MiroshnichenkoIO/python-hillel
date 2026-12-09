"""Настоящий клиент-сервер на модуле socket.

Тот же интерфейс, что в client_server.py, только запрос идёт не вызовом
метода, а по сети через TCP.
"""

import socket
import threading

HOST = "127.0.0.1"
PORT = 50007
ENCODING = "utf-8"


class SocketServer:
    """Сервер: слушает порт и отвечает на запросы вида 'МЕТОД путь'."""

    def __init__(self, host: str = HOST, port: int = PORT) -> None:
        self.host = host
        self.port = port
        self._users: dict[int, str] = {1: "Ihor", 2: "Olena"}
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.ready = threading.Event()

    def serve(self, clients: int) -> None:
        """Принять заданное число подключений и закрыться."""
        self._socket.bind((self.host, self.port))
        self._socket.listen()
        print(f"Сервер слушает {self.host}:{self.port}")
        self.ready.set()

        for _ in range(clients):
            connection, address = self._socket.accept()
            with connection:
                request = connection.recv(1024).decode(ENCODING)
                print(f"Сервер получил от {address[1]}: {request!r}")
                connection.sendall(self.handle(request).encode(ENCODING))

        self._socket.close()
        print("Сервер закрыт")

    def handle(self, request: str) -> str:
        """Разобрать строку запроса и вернуть строку ответа."""
        method, _, path = request.partition(" ")
        if method != "GET":
            return "405 метод не поддерживается"
        if path == "/users":
            return f"200 {self._users}"
        return f"404 не найдено: {path}"


class SocketClient:
    """Клиент: открывает соединение, шлёт строку, читает ответ."""

    def __init__(self, host: str = HOST, port: int = PORT) -> None:
        self.host = host
        self.port = port

    def request(self, text: str) -> str:
        """Отправить запрос на сервер и вернуть ответ."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
            client.connect((self.host, self.port))
            client.sendall(text.encode(ENCODING))
            return client.recv(1024).decode(ENCODING)


def main() -> None:
    """Поднять сервер в отдельном потоке и сходить к нему клиентом."""
    server = SocketServer()
    thread = threading.Thread(target=server.serve, args=(3,))
    thread.start()
    server.ready.wait()

    client = SocketClient()
    for text in ("GET /users", "GET /orders", "POST /users"):
        print(f"Клиент -> {text!r}")
        print(f"Клиент <- {client.request(text)!r}")

    thread.join()


if __name__ == "__main__":
    main()
