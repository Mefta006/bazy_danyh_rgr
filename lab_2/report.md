# Лабораторна робота № 2 · Автопарк підприємства

**Тема:** Об’єктно-реляційне відображення, індексація та тригери PostgreSQL.

**Виконав:** Степаненко Роман, КВ-41. **Варіант 16:** GIN та Hash; `AFTER DELETE OR INSERT`.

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

У `vehicles` було 100 004 авто: 4 початкові й 100 000 з пакета РГР. Псевдовипадковий генератор використав чотири моделі та роки 2005–2026. Hash на `lower(registration_number)` підтримує точну рівність номера незалежно від регістру; початковий унікальний індекс на самому номері не покриває цей вираз. GIN на `to_tsvector('simple', model)` індексує лексеми назви моделі; запити використовують той самий вираз і оператор `@@`.

```sql
CREATE INDEX lab2_vehicle_registration_hash ON public.vehicles
    USING hash (lower(registration_number));
CREATE INDEX lab2_vehicle_model_gin ON public.vehicles
    USING gin (to_tsvector('simple', model));
```

`ANALYZE` оновив статистику після завантаження та після побудови індексів. `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` виконано на незмінних даних, з тими самими умовами, одним прогрівом і п’ятьма вимірюваннями для кожного стану. Порівнювали медіану `Execution Time` PostgreSQL, а не час друку або клієнтського з’єднання. У наведених планах `shared read = 0`; `hit` — звернення до кешованих блоків, не унікальні сторінки й не число читань із диска.

| Запит | План до → після (основні вузли) | Медіана до → після, мс | Shared hit до → після |
| --- | --- | ---: | ---: |
| Q1 | Seq Scan → Index Scan (Hash) | 174,980 → 0,042 | 1258 → 2 |
| Q2 | Parallel Seq Scan → BitmapOr (Hash) | 314,869 → 0,160 | 1267 → 5 |
| Q3 | Parallel Seq Scan → Bitmap Index/Heap Scan (GIN) | 333,487 → 41,253 | 1353 → 1272 |
| Q4 | Parallel Seq Scan → Bitmap Index/Heap Scan (GIN) | 111,379 → 19,320 | 1258 → 1270 |
| Q5 | Seq Scan → Seq Scan | 102,408 → 109,412 | 1258 → 1258 |

Повні [плани до та після](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/index_plans.json) і [всі часи та приклади рядків](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/index_summary.json) збережено в репозиторії.

<!-- page -->

## 2.1. Запити Q1–Q2: Hash

**Q1.** Пошук авто за номером, введеним малими літерами. Результат: ID 2, `AA 4101 KT`, Ford Transit, 2020 рік.

```sql
SELECT vehicle_id, registration_number, model, production_year
FROM public.vehicles
WHERE lower(registration_number) = 'aa 4101 kt'
ORDER BY vehicle_id;
```

Без індексу `Seq Scan` перевірив усі 100 004 рядки й відкинув 100 003. Після індексації `Index Scan` отримав один рядок за рівністю `lower(registration_number)`. Hash не задає порядок сортування: вузол `Sort` залишився, хоча сортується лише один рядок.

**Q2.** Кількість автомобілів зі списку перевірки та найновіший рік у кожному підрозділі. Результат: Логістика — 2 авто, 2022; Технічне обслуговування — 1 авто, 2019.

```sql
SELECT d.name, count(*) AS vehicles, max(v.production_year) AS newest_year
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE lower(v.registration_number) = 'aa 4101 kt'
   OR lower(v.registration_number) = 'aa 4102 kt'
   OR lower(v.registration_number) = 'ai 4103 km'
GROUP BY d.name
ORDER BY vehicles DESC, d.name;
```

Планувальник об’єднав три `Bitmap Index Scan` через `BitmapOr`. `Bitmap Heap Scan` отримав три авто з однієї сторінки таблиці, після чого сервер приєднав підрозділи, згрупував і відсортував результат. Hash тут обслуговує три умови рівності; агрегацію та сортування виконують інші вузли.

<!-- page -->

## 2.2. Запити Q3–Q5: GIN і випадок без виграшу

**Q3.** Розподіл моделей Volkswagen Caddy за містом: Бровари — 6327, Одеса — 6262, Київ — 6243, Львів — 6221.

```sql
SELECT d.location, count(*) AS vehicles
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE to_tsvector('simple', v.model) @@ plainto_tsquery('simple', 'Volkswagen Caddy')
GROUP BY d.location
ORDER BY vehicles DESC, d.location;
```

**Q4.** Десять найновіших Ford Transit у межах 2024–2026. Перший рядок — авто ID 44, Ford Transit, 2026.

```sql
SELECT vehicle_id, registration_number, model, production_year
FROM public.vehicles
WHERE to_tsvector('simple', model) @@ plainto_tsquery('simple', 'Ford Transit')
  AND production_year BETWEEN 2024 AND 2026
ORDER BY production_year DESC, vehicle_id
LIMIT 10;
```

GIN знайшов 25 053 кандидати для Q3 та 25 084 для Q4. В обох запитах `Bitmap Heap Scan` звернувся до 1255 точних сторінок, бо автомобілі цих моделей розподілені по всій таблиці. Економія часу пояснюється використанням вже індексованих лексем замість побудови `tsvector` для кожного рядка. Q4 далі відфільтрував 21 648 авто за роком і залишив окреме `top-N` сортування.

**Q5.** Розподіл усіх років за моделями. Ford Transit — 25 084 авто, найстаріший рік 2005.

```sql
SELECT model, count(*) AS vehicles, min(production_year) AS oldest_year
FROM public.vehicles
WHERE production_year BETWEEN 2005 AND 2026
GROUP BY model
ORDER BY vehicles DESC, model;
```

Усі 100 004 рядки задовольняють умову за роком, яку не покриває жоден із цих двох індексів. `Seq Scan` і число звернень до блоків однакові. Незначна різниця медіан не свідчить про ефект індексації: інтервали окремих вимірювань перекриваються.

<!-- page -->

## 3. Тригер AFTER DELETE OR INSERT

Після вставлення допуску тригер звіряє дату з датою найму. Помилка з `AFTER INSERT` скасовує вже виконане вставлення. Після вставлення або видалення курсор вибирає водія та відповідальний підрозділ і додає по одному запису аудиту для кожного. Журнал і зміна допуску належать до тієї самої транзакції.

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
    RETURN NULL; -- Повернене значення рядкового AFTER-тригера ігнорується.
EXCEPTION
    WHEN SQLSTATE 'P2001' THEN
        RAISE check_violation USING
            CONSTRAINT = 'assignment_not_before_hire',
            MESSAGE = 'Дата допуску не може передувати даті найму водія.',
            DETAIL = format('Водій %s: найм %s, допуск %s.',
                            assignment.driver_id, hired, assignment.assigned_on);
END;
$function$;

CREATE OR REPLACE TRIGGER lab2_assignment_after_change
AFTER DELETE OR INSERT ON public.driver_vehicle_assignments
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
| `INSERT` за день до найму | Умовний перехід викликав `P2001`; `EXCEPTION` перетворив його на `23514` з іменем `assignment_not_before_hire`. Помилка в `AFTER INSERT` відкочує вставлений рядок; записів аудиту невдалої операції немає. |

Підсумок перевірки: 4 записи аудиту (2 `INSERT`, 2 `DELETE`), 0 допусків для контрольної пари. Скрипт завершився `ROLLBACK`; докази збережено у [`trigger.txt`](https://github.com/Mefta006/bazy_danyh_rgr/blob/main/lab_2/evidence/trigger.txt). `UPDATE` не входить до подій цього варіанта.

**Висновок.** SQLAlchemy ORM відтворила інтерфейс Model і результати початкового застосунку РГР. Hash прискорив пошук за точним номером, GIN — повнотекстовий пошук за моделлю. Для звіту по всій таблиці індекси не задіяно. Тригер `AFTER DELETE OR INSERT` журналює обидві події та скасовує вставлення в разі порушення правила.
