# Project Management Microservices

Стартовый каркас микросервисной системы управления проектами и задачами.

## Первый реализованный сервис

`user-service` — регистрация, авторизация, получение профиля текущего пользователя.

Стек: FastAPI, PostgreSQL, SQLAlchemy 2 async, asyncpg, JWT, Argon2, Docker Compose, uv.

## Запуск

1. Установите Docker и Docker Compose.
2. Скопируйте `.env.example` в `.env`.
3. Задайте собственный `JWT_SECRET_KEY` (например, `openssl rand -hex 32`).
4. Запустите:

```bash
docker compose up --build
```

Документация API: http://localhost:8000/docs  
Проверка состояния: http://localhost:8000/health

