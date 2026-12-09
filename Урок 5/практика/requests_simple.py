"""Короткий пример requests: запрос к настоящему API в интернете."""

import requests

API = "https://jsonplaceholder.typicode.com"


def get_user(user_id: int) -> dict:
    """Забрать пользователя по номеру."""
    response = requests.get(f"{API}/users/{user_id}", timeout=10)
    response.raise_for_status()
    return response.json()


def create_post(user_id: int, title: str, body: str) -> dict:
    """Создать запись и вернуть ответ сервера."""
    payload = {"userId": user_id, "title": title, "body": body}
    response = requests.post(f"{API}/posts", json=payload, timeout=10)
    response.raise_for_status()
    return response.json()


def main() -> None:
    """Прочитать пользователя, создать запись, споткнуться о 404."""
    user = get_user(1)
    print("Имя:", user["name"])
    print("Город:", user["address"]["city"])
    print("Сайт:", user["website"])

    post = create_post(1, "Урок 5", "Клиент-серверная модель")
    print("Создано:", post)

    try:
        get_user(999)
    except requests.HTTPError as error:
        print("Ошибка:", error.response.status_code, error.response.reason)


if __name__ == "__main__":
    main()
