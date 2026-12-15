SELECT a.assigned_on, d.full_name, v.registration_number, dp.name
FROM public.driver_vehicle_assignments AS a
JOIN public.drivers AS d ON d.driver_id = a.driver_id
JOIN public.vehicles AS v ON v.vehicle_id = a.vehicle_id
JOIN public.departments AS dp ON dp.department_id = v.department_id
WHERE a.assigned_on BETWEEN %s AND %s
ORDER BY a.assigned_on, a.driver_id, a.vehicle_id
LIMIT 25;
