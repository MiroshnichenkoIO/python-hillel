"""Depends: спільні шматки логіки, які фреймворк підставляє сам.

Запуск:
    uvicorn app_depends:app --reload

Спробувати:
    /public
    /private                      -> 401
    /private з заголовком x-token: secret-123
"""

from typing import Annotated, Any, Iterator

from fastapi import Depends, FastAPI, Header, HTTPException, status

app = FastAPI(title="Залежності")


class FakeSession:
    """Удаваний зв'язок із базою: показує життєвий цикл ресурсу."""

    def __init__(self) -> None:
        self.rows = [{"id": 1, "title": "Кобзар"}, {"id": 2, "title": "Місто"}]
        self.closed = False

    def all_books(self) -> list[dict[str, Any]]:
        """Повертає всі рядки."""
        return self.rows

    def close(self) -> None:
        """Звільняє ресурс."""
        self.closed = True


def get_session() -> Iterator[FakeSession]:
    """Залежність із прибиранням: усе після yield виконається після відповіді."""
    session = FakeSession()
    try:
        yield session
    finally:
        session.close()


class Pagination:
    """Залежність-клас: параметри пагінації в одному місці."""

    def __init__(self, limit: int = 10, offset: int = 0) -> None:
        self.limit = min(limit, 50)
        self.offset = max(offset, 0)


def require_token(x_token: Annotated[str | None, Header()] = None) -> str:
    """Проста «авторизація»: перевіряє заголовок або зупиняє запит."""
    if x_token != "secret-123":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Потрібен заголовок x-token",
        )
    return x_token


SessionDep = Annotated[FakeSession, Depends(get_session)]
PageDep = Annotated[Pagination, Depends()]
TokenDep = Annotated[str, Depends(require_token)]


@app.get("/public")
def public(session: SessionDep, page: PageDep) -> dict[str, Any]:
    """Сесію та пагінацію FastAPI створює й підставляє сам."""
    rows = session.all_books()[page.offset : page.offset + page.limit]
    return {"items": rows, "limit": page.limit, "offset": page.offset}


@app.get("/private")
def private(token: TokenDep, session: SessionDep) -> dict[str, Any]:
    """Без правильного заголовка тіло функції навіть не почнеться."""
    return {"items": session.all_books(), "token": token}


@app.get("/admin", dependencies=[Depends(require_token)])
def admin() -> dict[str, str]:
    """Залежність потрібна лише заради перевірки — результат не використовуємо."""
    return {"status": "ok"}
