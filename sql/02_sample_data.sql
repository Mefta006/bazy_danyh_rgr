-- Демонстраційні дані. Виконати один раз після 01_schema.sql.
BEGIN;

INSERT INTO public.departments (name, location) VALUES
    ('Логістика', 'Київ'),
    ('Технічне обслуговування', 'Бровари'),
    ('Адміністрація', 'Київ');

INSERT INTO public.drivers (license_number, full_name, hired_on) VALUES
    ('DEMO-01', 'Олена Коваль', DATE '2023-03-15'),
    ('DEMO-02', 'Андрій Бондар', DATE '2024-07-01'),
    ('DEMO-03', 'Ірина Мельник', DATE '2024-09-10');

INSERT INTO public.vehicles (registration_number, model, production_year, department_id)
SELECT sample.registration_number, sample.model, sample.production_year, d.department_id
FROM (VALUES
    ('AA 4101 KT', 'Ford Transit', 2020, 'Логістика'),
    ('AA 4102 KT', 'Renault Master', 2022, 'Логістика'),
    ('AI 4103 KM', 'Volkswagen Caddy', 2019, 'Технічне обслуговування'),
    ('AI 4104 KM', 'Toyota Proace', 2023, 'Технічне обслуговування')
) AS sample(registration_number, model, production_year, department_name)
JOIN public.departments AS d ON d.name = sample.department_name;

INSERT INTO public.driver_vehicle_assignments (driver_id, vehicle_id, assigned_on)
SELECT d.driver_id, v.vehicle_id, sample.assigned_on
FROM (VALUES
    ('DEMO-01', 'AA 4101 KT', DATE '2026-09-01'),
    ('DEMO-01', 'AA 4102 KT', DATE '2026-09-04'),
    ('DEMO-02', 'AA 4101 KT', DATE '2026-09-08'),
    ('DEMO-02', 'AI 4103 KM', DATE '2026-09-11')
) AS sample(license_number, registration_number, assigned_on)
JOIN public.drivers AS d USING (license_number)
JOIN public.vehicles AS v USING (registration_number);

COMMIT;
