SELECT v.registration_number, v.model, v.production_year, dp.name
FROM public.vehicles AS v
JOIN public.departments AS dp ON dp.department_id = v.department_id
WHERE v.model LIKE %s AND v.production_year BETWEEN %s AND %s
ORDER BY v.production_year DESC, v.vehicle_id
LIMIT 25;
