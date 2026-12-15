-- У pgAdmin 4 виконайте у базі fleet_rgr після генерації.
-- Підрахунок змінюється, якщо генерувати кілька пакетів або видаляти записи.
SELECT 'departments' AS table_name, count(*) AS generated_rows
FROM public.departments WHERE name LIKE 'RGR-%'
UNION ALL
SELECT 'drivers', count(*) FROM public.drivers WHERE license_number LIKE 'RGR-%'
UNION ALL
SELECT 'vehicles', count(*) FROM public.vehicles WHERE registration_number LIKE 'RGR-%'
UNION ALL
SELECT 'driver_vehicle_assignments', count(*)
FROM public.driver_vehicle_assignments AS a
JOIN public.vehicles AS v USING (vehicle_id)
WHERE v.registration_number LIKE 'RGR-%';

SELECT dp.department_id, dp.location, v.vehicle_id, v.registration_number,
       v.model, v.production_year, d.driver_id, d.full_name, d.hired_on, a.assigned_on
FROM public.driver_vehicle_assignments AS a
JOIN public.drivers AS d USING (driver_id)
JOIN public.vehicles AS v USING (vehicle_id)
JOIN public.departments AS dp USING (department_id)
WHERE v.registration_number LIKE 'RGR-%'
ORDER BY v.vehicle_id
LIMIT 5;
