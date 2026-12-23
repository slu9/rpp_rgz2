from app import models  # noqa: F401
from app.db import Base, engine


def main():
    # импорт models регистрирует таблицы, create_all создаёт их в бд
    Base.metadata.create_all(engine)
    print("Схема БД создана")


if __name__ == "__main__":
    main()
