-- Виконати після 03_trigger.sql на копії бази з демонстраційними даними ЛР1.
BEGIN;

SELECT pg_get_triggerdef(oid) AS trigger_definition
FROM pg_trigger
WHERE tgrelid = 'public.driver_vehicle_assignments'::regclass
  AND tgname = 'lab2_assignment_after_change';

CREATE TEMP TABLE lab2_case ON COMMIT DROP AS
SELECT d.driver_id, d.hired_on, v.vehicle_id, v.department_id
FROM public.drivers AS d CROSS JOIN public.vehicles AS v
WHERE d.license_number = 'DEMO-03' AND v.registration_number = 'AI 4104 KM';

SELECT driver_id, hired_on, vehicle_id, department_id FROM lab2_case;

-- 1. Гранично допустимий INSERT: допуск у день найму.
INSERT INTO public.driver_vehicle_assignments (driver_id, vehicle_id, assigned_on)
SELECT driver_id, vehicle_id, hired_on FROM lab2_case
RETURNING driver_id, vehicle_id, assigned_on;

-- 2. DELETE: записи аудиту зберігають дату вилученого допуску.
DELETE FROM public.driver_vehicle_assignments AS a USING lab2_case AS c
WHERE a.driver_id = c.driver_id AND a.vehicle_id = c.vehicle_id
RETURNING a.driver_id, a.vehicle_id, a.assigned_on;

-- 3. Помилковий INSERT: перевірити точний SQLSTATE/назву обмеження та продовжити.
DO $check$
DECLARE
    constraint_id text;
BEGIN
    BEGIN
        INSERT INTO public.driver_vehicle_assignments (driver_id, vehicle_id, assigned_on)
        SELECT driver_id, vehicle_id, hired_on - 1 FROM lab2_case;
        RAISE EXCEPTION 'Перевірка провалилася: допуск було прийнято.';
    EXCEPTION WHEN check_violation THEN
        GET STACKED DIAGNOSTICS constraint_id = CONSTRAINT_NAME;
        IF constraint_id IS DISTINCT FROM 'assignment_not_before_hire' THEN
            RAISE;
        END IF;
        RAISE NOTICE 'Очікувана відмова, SQLSTATE %, обмеження %: %',
                     SQLSTATE, constraint_id, SQLERRM;
    END;
END;
$check$;

SELECT a.operation, a.assigned_on, a.recipient_kind, a.recipient_id
FROM public.lab2_assignment_audit AS a
JOIN lab2_case AS c USING (driver_id, vehicle_id)
WHERE a.created_at >= transaction_timestamp()
ORDER BY a.audit_id;

SELECT count(*) AS remaining_assignments
FROM public.driver_vehicle_assignments JOIN lab2_case USING (driver_id, vehicle_id);

ROLLBACK;
