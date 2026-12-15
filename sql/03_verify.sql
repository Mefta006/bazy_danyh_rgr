-- Скільки рядків є у кожній таблиці (після 02_sample_data.sql: 3, 3, 4, 4).
SELECT 'departments' AS table_name, count(*) AS row_count FROM public.departments
UNION ALL
SELECT 'drivers', count(*) FROM public.drivers
UNION ALL
SELECT 'vehicles', count(*) FROM public.vehicles
UNION ALL
SELECT 'driver_vehicle_assignments', count(*) FROM public.driver_vehicle_assignments;

-- Хто допущений до якого автомобіля, якому підрозділу він належить і з якої дати.
SELECT d.full_name, v.registration_number, v.model, p.name AS department,
       a.assigned_on
FROM public.driver_vehicle_assignments AS a
JOIN public.drivers AS d USING (driver_id)
JOIN public.vehicles AS v USING (vehicle_id)
JOIN public.departments AS p ON p.department_id = v.department_id
ORDER BY a.assigned_on, d.full_name, v.registration_number;
