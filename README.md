# Грузоперевозки: заказы на перевозку

![pipeline](https://github.com/slu9/rpp_rgz2/actions/workflows/pipeline.yml/badge.svg)

РГЗ по дисциплине «Разработка программных приложений», вариант 19.
Приложение FastAPI ведёт заказ на перевозку по модели состояний из docs/transitions.xlsx.

## Запуск

```bash
export POSTGRES_PASSWORD=<пароль>
docker compose up -d --build
curl http://localhost:8000/health
```

Документация API: http://localhost:8000/docs

Остановка с удалением данных:

```bash
docker compose down -v
```

## Пример

```bash
curl -X POST http://localhost:8000/api/v1/transport-orders \
  -H "Content-Type: application/json" -H "X-Role: customer" -H "X-Actor: ivanov" \
  -d '{"customer_name":"ООО Сибирские окна","cargo_description":"Оконные блоки",
       "weight_kg":"3500","max_price":"60000","pickup_address":"Новосибирск",
       "delivery_address":"Томск","pickup_date":"2026-12-25"}'

curl -X POST http://localhost:8000/api/v1/transport-orders/<id>/actions/accept \
  -H "Content-Type: application/json" -H "X-Role: dispatcher" -H "X-Actor: petrova" -d '{}'
```

Роли в заголовке `X-Role`: customer, dispatcher, carrier, warehouse, system.

## Тесты локально

```bash
pip install -r requirements.txt
export POSTGRES_PASSWORD=<пароль> DB_HOST=localhost
python -m scripts.create_schema
ruff check .
python -m pytest
```

