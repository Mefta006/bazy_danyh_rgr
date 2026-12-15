WITH
batch AS MATERIALIZED (
    SELECT 'RGR-' || gen_random_uuid()::text AS prefix
),
added_departments AS (
    INSERT INTO public.departments (name, location)
    SELECT prefix || ' Підрозділ ' || n,
           (ARRAY['Київ', 'Бровари', 'Львів', 'Одеса'])[n]
    FROM batch CROSS JOIN generate_series(1, 4) AS n
    RETURNING department_id
),
department_ids AS (
    SELECT array_agg(department_id ORDER BY department_id) AS ids
    FROM added_departments
),
sample AS MATERIALIZED (
    SELECT n, prefix || '-' || n AS code
    FROM batch CROSS JOIN generate_series(1, %s::integer) AS n
),
added_drivers AS (
    INSERT INTO public.drivers (license_number, full_name, hired_on)
    SELECT code,
           (ARRAY['Олена', 'Андрій', 'Ірина', 'Максим'])[floor(random() * 4)::integer + 1]
           || ' ' ||
           (ARRAY['Коваль', 'Бондар', 'Мельник', 'Ткаченко'])[floor(random() * 4)::integer + 1],
           DATE '2015-01-01' + floor(random() * 3653)::integer
    FROM sample
    RETURNING driver_id, license_number
),
added_vehicles AS (
    INSERT INTO public.vehicles (registration_number, model, production_year, department_id)
    SELECT code,
           (ARRAY['Ford Transit', 'Renault Master', 'Volkswagen Caddy', 'Toyota Proace'])
               [floor(random() * 4)::integer + 1],
           2005 + floor(random() * 22)::integer,
           ids[floor(random() * cardinality(ids))::integer + 1]
    FROM sample CROSS JOIN department_ids
    RETURNING vehicle_id, registration_number
),
added_assignments AS (
    INSERT INTO public.driver_vehicle_assignments (driver_id, vehicle_id, assigned_on)
    SELECT d.driver_id, v.vehicle_id, DATE '2025-01-01' + floor(random() * 730)::integer
    FROM sample AS s
    JOIN added_drivers AS d ON d.license_number = s.code
    JOIN added_vehicles AS v ON v.registration_number = s.code
    WHERE mod(s.n, 4) <> 0
    RETURNING driver_id
)
SELECT (SELECT count(*) FROM added_departments),
       (SELECT count(*) FROM added_drivers),
       (SELECT count(*) FROM added_vehicles),
       (SELECT count(*) FROM added_assignments);
