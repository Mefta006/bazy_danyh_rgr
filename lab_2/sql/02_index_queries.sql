-- Q1: найновіші авто заданого діапазону років, перші 10 за впорядкуванням.
SELECT vehicle_id, registration_number, production_year
FROM public.vehicles
WHERE production_year BETWEEN 2024 AND 2026
ORDER BY production_year DESC, vehicle_id
LIMIT 10;

-- Q2: чисельність авто 2025 року за підрозділами.
SELECT d.location, count(*) AS vehicles
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE v.production_year = 2025
GROUP BY d.location
ORDER BY vehicles DESC, d.location;

-- Q3: перевірка авто з невеликого діапазону номерів у тестових пакетах.
SELECT vehicle_id, model, production_year
FROM public.vehicles
WHERE substring(registration_number FROM '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer
      BETWEEN 50000 AND 50019
ORDER BY vehicle_id;

-- Q4: склад партії за моделями у ширшому діапазоні номерів.
SELECT model, count(*) AS vehicles, round(avg(production_year), 2) AS mean_year
FROM public.vehicles
WHERE substring(registration_number FROM '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer
      BETWEEN 50000 AND 53999
GROUP BY model
ORDER BY vehicles DESC, model;

-- Q5: майже весь автопарк; потрібні рядки таблиці для групування за моделлю.
SELECT model, count(*) AS vehicles, min(production_year) AS oldest_year
FROM public.vehicles
WHERE production_year BETWEEN 2005 AND 2026
GROUP BY model
ORDER BY vehicles DESC, model;
