# Lab 3 — PostgreSQL, ORM, Migrations & User Accounts API

RESTful API для системи обліку витрат із персистентним зберіганням сутностей (`User`, `Category`, `Account`, `Record`) у реляційній базі даних **PostgreSQL 16+**, ORM (**SQLAlchemy**), міграціями (**Alembic / Flask-Migrate**), схемною валідацією (**Marshmallow** + DTO) та колекцією запитів у форматі Bruno OpenCollection.

## Індивідуальне завдання (Варіант №3)

Розрахунок номеру варіанта за номером залікової книжки $N = 4214$:

$$V = (4214 \bmod 3) + 1 = 2 + 1 = 3$$

**Варіант №3 — Рахунки користувача (`Account`):**
- кожному користувачу відповідає рахунок (`id`, `user_id`, `balance`) зі стартовим балансом `0.0`;
- поповнення балансу виконується через `POST /account/deposit` (або `POST /user/<int:user_id>/deposit`), перегляд рахунку — через `GET /account/<int:user_id>`;
- під час створення витрати (`POST /record`) сума автоматично списується з балансу рахунку в межах транзакції; за нестачі коштів повертається `400 Bad Request` (`insufficient_funds`).

## Змінні середовища

| Змінна | Призначення | Значення за замовчуванням |
| :--- | :--- | :--- |
| `POSTGRES_DB` | Назва бази даних PostgreSQL | `lab3_db` |
| `POSTGRES_USER` | Користувач бази даних | `lab3_user` |
| `POSTGRES_PASSWORD` | Пароль користувача бази даних | `lab3_pass` |
| `POSTGRES_HOST` | Хост PostgreSQL | `localhost` / `postgres` |
| `POSTGRES_PORT` | Порт PostgreSQL | `5432` |
| `DATABASE_URL` | Рядок підключення SQLAlchemy | `postgresql+psycopg://lab3_user:lab3_pass@localhost:5432/lab3_db` |

## Запуск сервісу

### Через Docker / Docker Compose

1. Підніміть контейнери застосунку та PostgreSQL 16+:

```bash
docker compose up -d --build
```

2. Застосуйте міграції бази даних:

```bash
docker compose exec app flask db upgrade
```

### Локально (Python)

1. Активуйте віртуальне середовище та встановіть залежності:

```bash
pip install -r requirements.txt
```

2. Застосуйте міграції та запустіть застосунок на порту `8080`:

```bash
$env:FLASK_APP = "main:app"
flask db upgrade
python main.py
```

## Тестування в Bruno

Колекція запитів розташована в директорії `bruno_collection/`.

1. Відкрийте колекцію `bruno_collection` у клієнті **Bruno**.
2. У правому верхньому куті оберіть середовище **Local** (змінна `baseUrl` має значення `http://localhost:8080`).
3. Запустіть запити для перевірки основного та бізнес-функціоналу:
  - створення, отримання та видалення користувачів (`/user`, `/users`);
  - поповнення та перегляд рахунку користувача (`/account/deposit`, `/account/<user_id>`);
  - створення, отримання та видалення категорій (`/category`);
  - створення витрат зі списанням з балансу, фільтрація та видалення записів (`/record`);
  - перевірка валідації (`400 Bad Request` при невалідних даних, нестачі коштів `insufficient_funds` або відсутності query-параметрів у `GET /record`) та обробки помилок (`404 Not Found` для неіснуючих ID).

*ІО-42 Татарчук Володимир*