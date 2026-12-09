"""Модель «клиент — сервер» на классах.

Клиент = заказчик, сервер = кухня, HTTP = официант.
Настоящей сети здесь нет: запрос уходит на сервер обычным вызовом метода.
"""


class Request:
    """Конверт запроса: что делаем, над чем и с какими данными."""

    def __init__(self, method: str, path: str, body: dict | None = None) -> None:
        self.method = method.upper()
        self.path = path
        self.body = body or {}

    def __repr__(self) -> str:
        return f"Request({self.method} {self.path})"


class Response:
    """Конверт ответа: код статуса и тело."""

    def __init__(self, status: int, body: object = None) -> None:
        self.status = status
        self.body = body

    def is_ok(self) -> bool:
        """Проверить, что запрос обработан успешно."""
        return 200 <= self.status < 300

    def __repr__(self) -> str:
        return f"Response({self.status}, {self.body!r})"


class Server:
    """Кухня: хранит данные и умеет обрабатывать запросы."""

    def __init__(self) -> None:
        self._users: dict[int, str] = {1: "Ihor", 2: "Olena"}
        self._next_id: int = 3
        self._routes = {
            ("GET", "/users"): self._list_users,
            ("POST", "/users"): self._create_user,
            ("PUT", "/users"): self._replace_user,
            ("DELETE", "/users"): self._delete_user,
        }

    def handle(self, request: Request) -> Response:
        """Найти обработчик маршрута и вернуть его ответ."""
        handler = self._routes.get((request.method, request.path))
        if handler is None:
            return Response(404, f"Не найдено: {request.path}")
        return handler(request)

    def _list_users(self, request: Request) -> Response:
        """Отдать всех пользователей."""
        return Response(200, dict(self._users))

    def _create_user(self, request: Request) -> Response:
        """Создать пользователя из тела запроса."""
        name = request.body.get("name")
        if not name:
            return Response(400, "В теле запроса нет поля 'name'")
        user_id = self._next_id
        self._users[user_id] = name
        self._next_id += 1
        return Response(201, {"id": user_id, "name": name})

    def _replace_user(self, request: Request) -> Response:
        """Заменить имя пользователя с указанным id."""
        user_id = request.body.get("id")
        name = request.body.get("name")
        if not isinstance(user_id, int) or not name:
            return Response(400, "Нужны поля 'id' и 'name'")
        if user_id not in self._users:
            return Response(404, f"Пользователя {user_id} нет")
        self._users[user_id] = name
        return Response(200, {"id": user_id, "name": name})

    def _delete_user(self, request: Request) -> Response:
        """Удалить пользователя с указанным id."""
        user_id = request.body.get("id")
        if user_id not in self._users:
            return Response(404, f"Пользователя {user_id} нет")
        del self._users[user_id]
        return Response(200, f"Пользователь {user_id} удалён")


class Client:
    """Заказчик: ничего не хранит, умеет только просить."""

    def __init__(self, server: Server) -> None:
        self._server = server

    def get(self, path: str) -> Response:
        """Попросить данные по пути."""
        return self._server.handle(Request("GET", path))

    def post(self, path: str, body: dict) -> Response:
        """Отправить данные на сервер."""
        return self._server.handle(Request("POST", path, body))

    def put(self, path: str, body: dict) -> Response:
        """Заменить объект целиком."""
        return self._server.handle(Request("PUT", path, body))

    def delete(self, path: str, body: dict) -> Response:
        """Удалить объект."""
        return self._server.handle(Request("DELETE", path, body))


def main() -> None:
    """Показать несколько обменов между клиентом и сервером."""
    client = Client(Server())

    print(client.get("/users"))
    print(client.post("/users", {"name": "Taras"}))
    print(client.post("/users", {}))
    print(client.put("/users", {"id": 1, "name": "Ihor M."}))
    print(client.put("/users", {"id": 1, "name": "Ihor M."}))
    print(client.delete("/users", {"id": 2}))
    print(client.delete("/users", {"id": 2}))
    print(client.get("/orders"))
    print(client.get("/users"))


if __name__ == "__main__":
    main()
