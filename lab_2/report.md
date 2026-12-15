# Лабораторна робота № 2 · Автопарк підприємства

**Тема:** Об’єктно-реляційне відображення, індексація та тригери PostgreSQL.

**Виконав:** Степаненко Роман, КВ-41. **Варіант 19:** B-tree та BRIN; `BEFORE INSERT OR DELETE`.

**Репозиторій:** [Mefta006/bazy_danyh_rgr — lab_2](https://github.com/Mefta006/bazy_danyh_rgr/tree/main/lab_2).

## Мета та вихідні дані

Мета — реалізувати альтернативний шар доступу до PostgreSQL на SQLAlchemy ORM, порівняти плани запитів із двома типами індексів і розробити тригер із перевіркою обох подій. Використано PostgreSQL 18.7, Python 3.13.18, SQLAlchemy 2.0.59 і Psycopg 3.3.6. Експерименти виконано в `fleet_lab2`, копії робочої бази РГР.

## 1. Об’єктно-реляційне відображення

| Таблиця ЛР № 1 | Клас | Ключі та зв’язки |
| --- | --- | --- |
| `departments` | `Department` | PK `department_id`; 1:N з автомобілями |
| `drivers` | `Driver` | PK `driver_id`; 1:N з допусками |
| `vehicles` | `Vehicle` | PK `vehicle_id`; FK підрозділу, 1:N з допусками |
| `driver_vehicle_assignments` | `Assignment` | Складений PK з двох FK, N:M між водіями й авто через асоціативний клас |

`Assignment` є окремим ORM-класом, бо зв’язок має власний атрибут `assigned_on`. `Mapped[date]` відображає дати, `SmallInteger` — рік, `Identity(always=True)` — генеровані ID. `relationship(back_populates=...)` задає навігацію в Python. `passive_deletes="all"` залишає перевірку видалення на боці PostgreSQL за чинними FK `NO ACTION`.

```python
class Assignment(Base):
    __tablename__ = "driver_vehicle_assignments"
    __table_args__ = {"schema": "public"}
    driver_id: Mapped[int] = mapped_column(
        ForeignKey("public.drivers.driver_id"), primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("public.vehicles.vehicle_id"), primary_key=True)
    assigned_on: Mapped[date]
    driver: Mapped[Driver] = relationship(back_populates="assignments")
    vehicle: Mapped[Vehicle] = relationship(back_populates="assignments")
```

<!-- page -->

## 1.1. Контракт Model і результати перевірки

`list_rows(table, page)` повертає список кортежів і ознаку наступної сторінки; `add`, `update` і `delete` повертають змінений рядок у списку або порожній список, якщо ключа немає. `search(number, params)` повертає список рядків та час у мс, `generate(count)` — кількості вставлених рядків та час. Запускається той самий `FleetController` з РГР і те саме консольне представлення.

```python
statement = (
    select(Vehicle.registration_number, Vehicle.model,
           Vehicle.production_year, Department.name)
    .join(Vehicle.department)
    .where(Vehicle.model.like(pattern),
           Vehicle.production_year.between(start_year, end_year))
    .order_by(Vehicle.production_year.desc(), Vehicle.vehicle_id)
)
rows = [tuple(row) for row in session.execute(statement.limit(PAGE_SIZE))]
```

`Session.add()` створює об’єкт, `Session.get(..., with_for_update=True)` завантажує його для змін, `Session.delete()` позначає на вилучення. `flush()` отримує ID після INSERT. На успіху відбувається `commit()`, а виняток драйвера спричиняє `rollback()` і перетворюється на `DatabaseError`. Генерацію 100 000 рядків забезпечує незмінений SQL РГР через `exec_driver_sql`.

| Перевірка на тих самих даних | Результат |
| --- | --- |
| Перші сторінки чотирьох таблиць | Повний збіг рядків та ознак пагінації з SQL-версією |
| `Ford%`, 2020–2026 | Той самий список із 25 авто |
| Допуски 01–10.09.2026 | Той самий список із 25 допусків |
| Місто `%`, логічний параметр `True` / `False` | Ті самі 6 / 1 підрозділ |
| Додавання та редагування всіх таблиць | SQL-перевірка підтвердила місто Львів, нове ПІБ, рік 2025 і дату 01.03.2025 |
| Помилки й видалення | FK заборонив видалити підрозділ з авто; повторний ключ допуску відхилено; далі всі контрольні рядки видалено |

Після помилки FK отримано «Видалення заборонено: на запис посилаються інші таблиці.». Вивід перевірки: [`orm.txt`](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/orm.txt).

<!-- page -->

## 2. Індекси та методика вимірювань

У `vehicles` було 100 004 авто: 4 початкові, 100 000 з пакета РГР. Роки 2005–2026 присвоєно псевдовипадково; порядковий суфікс номера `RGR-UUID-N` у цьому пакеті зростав разом із `vehicle_id` (кореляція 1,0). B-tree індексує рік і порядок ID. BRIN індексує числовий суфікс тестових номерів по групах із 16 сторінок. Звичайні номери не відповідають шаблону, тому вираз для них повертає `NULL`.

```sql
CREATE INDEX lab2_vehicle_year_btree ON public.vehicles
    USING btree (production_year DESC, vehicle_id);
CREATE INDEX lab2_vehicle_batch_position_brin ON public.vehicles
    USING brin (
        (substring(registration_number
                   FROM '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer)
    ) WITH (pages_per_range = 16);
```

`ANALYZE` оновив статистику після завантаження та після побудови індексів. `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` виконано на незмінних даних, з тими самими умовами, одним прогрівом і п’ятьма вимірюваннями для кожного стану. Порівнювали медіану `Execution Time` PostgreSQL, а не час друку або клієнтського з’єднання. У наведених планах `shared read = 0`; `hit` — звернення до кешованих блоків, не унікальні сторінки й не число читань із диска.

| Запит | План до → після (основні вузли) | Медіана до → після, мс | Shared hit до → після |
| --- | --- | ---: | ---: |
| Q1 | Seq Scan + top-N Sort → Index Scan (B-tree) | 26,078 → 0,068 | 1256 → 5 |
| Q2 | Seq Scan → Bitmap Index/Heap Scan (B-tree) | 26,990 → 8,189 | 1257 → 1240 |
| Q3 | Parallel Seq Scan → Bitmap Index/Heap Scan (BRIN) | 4764,966 → 132,115 | 1293 → 18 |
| Q4 | Parallel Seq Scan → Bitmap Index/Heap Scan (BRIN) | 4740,778 → 591,508 | 1294 → 66 |
| Q5 | Seq Scan → Seq Scan | 110,576 → 109,910 | 1256 → 1256 |

Повні [плани до та після](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/index_plans.json) і [всі часи та приклади рядків](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/index_summary.json) збережено в репозиторії.

<!-- page -->

## 2.1. Запити Q1–Q2: B-tree

**Q1.** Перші 10 найновіших автомобілів у діапазоні 2024–2026. Приклад першого рядка: ID 28, `RGR-3cdbd63d-ecb0-4264-858c-abfac4388fb9-24`, 2026 рік.

```sql
SELECT vehicle_id, registration_number, production_year
FROM public.vehicles
WHERE production_year BETWEEN 2024 AND 2026
ORDER BY production_year DESC, vehicle_id
LIMIT 10;
```

До індексації сервер відфільтрував 13 505 рядків і відсортував верхні 10 (`top-N heapsort`). Після індексації `Index Scan` читає ключі у потрібному порядку й припиняє вибірку після десяти рядків, тому `Sort` не потрібен.

**Q2.** Кількість автомобілів 2025 року за містом підрозділу. Результат: Одеса — 1147, Київ — 1113, Львів — 1113, Бровари — 1097.

```sql
SELECT d.location, count(*) AS vehicles
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE v.production_year = 2025
GROUP BY d.location
ORDER BY vehicles DESC, d.location;
```

`Bitmap Index Scan` знаходить 4470 ID рядків за роком. `Bitmap Heap Scan` читає сторінки в їхньому фізичному порядку, потім відбуваються `Hash Join`, агрегування й сортування. Рік розподілений майже по всій таблиці, тому навіть із B-tree прочитано 1225 точних heap-блоків: виграш зумовлений зокрема тим, що не потрібно перевіряти рік кожного рядка, а не істотним скороченням числа сторінок.

<!-- page -->

## 2.2. Запити Q3–Q5: BRIN і випадок без виграшу

**Q3.** Перевірка 20 номерів у діапазоні 50 000–50 019. Перший результат: 50004, Volkswagen Caddy, 2026.

```sql
SELECT vehicle_id, model, production_year
FROM public.vehicles
WHERE substring(registration_number FROM
    '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer BETWEEN 50000 AND 50019
ORDER BY vehicle_id;
```

**Q4.** Склад частини пакета: 4000 автомобілів, чотири моделі. Найбільша група — Volkswagen Caddy: 1025 автомобілів, середній рік 2015,54.

```sql
SELECT model, count(*) AS vehicles, round(avg(production_year), 2) AS mean_year
FROM public.vehicles
WHERE substring(registration_number FROM
    '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer BETWEEN 50000 AND 53999
GROUP BY model
ORDER BY vehicles DESC, model;
```

BRIN відсікає ділянки таблиці за мінімумом і максимумом суфікса. Q3 перевірив 16 наближених (`lossy`) heap-сторінок і відкинув 1254 рядки після повторної перевірки. Q4 перевірив 64 такі сторінки й відкинув 1101 рядок. Регулярний вираз дорогий при повному скануванні, тому навіть вибір невеликої кількості сторінок суттєво допоміг. За іншого фізичного порядку або кількох пакетів результат може відрізнятися.

**Q5.** Розподіл усіх років за моделями. Ford Transit — 25 084 авто, найстаріший рік 2005.

```sql
SELECT model, count(*) AS vehicles, min(production_year) AS oldest_year
FROM public.vehicles
WHERE production_year BETWEEN 2005 AND 2026
GROUP BY model
ORDER BY vehicles DESC, model;
```

Усі 100 004 рядки задовольняють умову. Для групування потрібна модель, якої немає у B-tree. `Seq Scan` доцільніший за обхід індексу і звернення до всіх рядків; різниця медіан менша за розкид окремих запусків.

<!-- page -->

## 3. Тригер `BEFORE INSERT OR DELETE`

Під час надання допуску тригер звіряє його дату з датою найму. Надання й відкликання журналюються двома записами: для водія і відповідального підрозділу. Курсор вибирає цих адресатів за фактичними зв’язками; записи аудиту є частиною тієї самої транзакції.

```sql
CREATE OR REPLACE FUNCTION public.lab2_audit_assignment()
RETURNS trigger LANGUAGE plpgsql AS $function$
DECLARE
    assignment public.driver_vehicle_assignments%ROWTYPE;
    hired date;
    recipients CURSOR (driver_key integer, vehicle_key integer) FOR
        SELECT destination.kind, destination.id
        FROM public.drivers AS d
        CROSS JOIN public.vehicles AS v
        CROSS JOIN LATERAL (
            VALUES ('driver', d.driver_id), ('department', v.department_id)
        ) AS destination(kind, id)
        WHERE d.driver_id = driver_key AND v.vehicle_id = vehicle_key;
    recipient record;
BEGIN
    IF TG_OP = 'INSERT' THEN
        assignment := NEW;
        SELECT hired_on INTO hired
        FROM public.drivers WHERE driver_id = assignment.driver_id;
        IF FOUND AND assignment.assigned_on < hired THEN
            RAISE SQLSTATE 'P2001' USING MESSAGE = 'Дата допуску передує даті найму.';
        END IF;
    ELSE
        assignment := OLD;
    END IF;
    FOR recipient IN recipients(assignment.driver_id, assignment.vehicle_id) LOOP
        INSERT INTO public.lab2_assignment_audit
            (operation, driver_id, vehicle_id, assigned_on, recipient_kind, recipient_id)
        VALUES (TG_OP, assignment.driver_id, assignment.vehicle_id, assignment.assigned_on,
                recipient.kind, recipient.id);
    END LOOP;
    RETURN assignment;
EXCEPTION
    WHEN SQLSTATE 'P2001' THEN
        RAISE check_violation USING
            CONSTRAINT = 'assignment_not_before_hire',
            MESSAGE = 'Дата допуску не може передувати даті найму водія.',
            DETAIL = format('Водій %s: найм %s, допуск %s.',
                            assignment.driver_id, hired, assignment.assigned_on);
END;
$function$;

CREATE OR REPLACE TRIGGER lab2_assignment_before_change
BEFORE INSERT OR DELETE ON public.driver_vehicle_assignments
FOR EACH ROW EXECUTE FUNCTION public.lab2_audit_assignment();
```

<!-- page -->

## 3.1. Перевірка тригера та висновок

Початково `DEMO-03` — водій ID 3, найнятий 10.09.2024; авто `AI 4104 KM` — ID 3, підрозділ ID 2. Допуск для цієї пари був відсутній. Наведені команди еквівалентні тим, які перевірний скрипт формує за номерами посвідчення та авто.

```sql
-- 1. Допуск на межі дозволеного діапазону.
INSERT INTO public.driver_vehicle_assignments
VALUES (3, 3, DATE '2024-09-10');
-- 2. Відкликання допуску.
DELETE FROM public.driver_vehicle_assignments
WHERE driver_id = 3 AND vehicle_id = 3;
-- 3. Спроба оформлення до найму.
INSERT INTO public.driver_vehicle_assignments
VALUES (3, 3, DATE '2024-09-09');
```

| Сценарій | Спостереження та пояснення |
| --- | --- |
| `INSERT` у день найму | Рядок додано. `NEW` містить допустиму дату; дві ітерації курсора додали записи `INSERT` для водія 3 та підрозділу 2. |
| `DELETE` | Рядок видалено. Взято `OLD`, тому обидва записи `DELETE` містять дату вилученого допуску 10.09.2024. |
| `INSERT` за день до найму | Умовний перехід викликав `P2001`; `EXCEPTION` перетворив його на `23514` з іменем `assignment_not_before_hire`. Нового допуску й записів аудиту для невдалої операції немає. |

Підсумок перевірки: 4 записи аудиту (2 `INSERT`, 2 `DELETE`), 0 допусків для контрольної пари. Скрипт завершився `ROLLBACK`; докази збережено у [`trigger.txt`](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/trigger.txt). `UPDATE` не входить до подій цього варіанта.

**Висновок.** SQLAlchemy ORM відтворила інтерфейс Model і результати початкового застосунку РГР. B-tree допоміг впорядкованому пошуку та вибірковій рівності, BRIN — діапазонам фізично впорядкованих тестових номерів. Загальний звіт по всій таблиці не прискорився. Тригер перевіряє правило для `INSERT`, журналює обидві події та коректно обробляє граничний і помилковий ввід.
