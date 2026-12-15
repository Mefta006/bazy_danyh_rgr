SELECT dp.name, dp.location, count(v.vehicle_id) AS vehicle_count,
       count(v.vehicle_id) > 0 AS has_vehicles
FROM public.departments AS dp
LEFT JOIN public.vehicles AS v ON v.department_id = dp.department_id
WHERE dp.location LIKE %s
GROUP BY dp.department_id, dp.name, dp.location
HAVING (count(v.vehicle_id) > 0) = %s
ORDER BY vehicle_count DESC, dp.department_id
LIMIT 25;
