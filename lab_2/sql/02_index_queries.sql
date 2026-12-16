-- Q1: знайти автомобіль за номером, введеним у нижньому регістрі.
SELECT vehicle_id, registration_number, model, production_year
FROM public.vehicles
WHERE lower(registration_number) = 'aa 4101 kt'
ORDER BY vehicle_id;

-- Q2: підрахувати авто зі списку перевірки за підрозділами.
SELECT d.name, count(*) AS vehicles, max(v.production_year) AS newest_year
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE lower(v.registration_number) = 'aa 4101 kt'
   OR lower(v.registration_number) = 'aa 4102 kt'
   OR lower(v.registration_number) = 'ai 4103 km'
GROUP BY d.name
ORDER BY vehicles DESC, d.name;

-- Q3: кількість автомобілів Volkswagen Caddy за містом.
SELECT d.location, count(*) AS vehicles
FROM public.vehicles AS v
JOIN public.departments AS d USING (department_id)
WHERE to_tsvector('simple', v.model) @@ plainto_tsquery('simple', 'Volkswagen Caddy')
GROUP BY d.location
ORDER BY vehicles DESC, d.location;

-- Q4: десять найновіших Ford Transit 2024–2026 років.
SELECT vehicle_id, registration_number, model, production_year
FROM public.vehicles
WHERE to_tsvector('simple', model) @@ plainto_tsquery('simple', 'Ford Transit')
  AND production_year BETWEEN 2024 AND 2026
ORDER BY production_year DESC, vehicle_id
LIMIT 10;

-- Q5: майже весь автопарк; потрібні рядки таблиці для групування за моделлю.
SELECT model, count(*) AS vehicles, min(production_year) AS oldest_year
FROM public.vehicles
WHERE production_year BETWEEN 2005 AND 2026
GROUP BY model
ORDER BY vehicles DESC, model;
