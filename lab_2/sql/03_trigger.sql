BEGIN;

CREATE TABLE IF NOT EXISTS public.lab2_assignment_audit (
    audit_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation text NOT NULL CHECK (operation IN ('INSERT', 'DELETE')),
    driver_id integer NOT NULL,
    vehicle_id integer NOT NULL,
    assigned_on date NOT NULL,
    recipient_kind text NOT NULL CHECK (recipient_kind IN ('driver', 'department')),
    recipient_id integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE OR REPLACE FUNCTION public.lab2_audit_assignment()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    assignment public.driver_vehicle_assignments%ROWTYPE;
    hired date;
    recipients CURSOR (driver_key integer, vehicle_key integer) FOR
        SELECT destination.kind, destination.id
        FROM public.drivers AS d
        CROSS JOIN public.vehicles AS v
        CROSS JOIN LATERAL (
            VALUES ('driver', d.driver_id), ('department', v.department_id)
        ) AS destination(kind, id)
        WHERE d.driver_id = driver_key AND v.vehicle_id = vehicle_key;
    recipient record;
BEGIN
    IF TG_OP = 'INSERT' THEN
        assignment := NEW;
        SELECT hired_on INTO hired
        FROM public.drivers WHERE driver_id = assignment.driver_id;
        IF FOUND AND assignment.assigned_on < hired THEN
            RAISE SQLSTATE 'P2001' USING MESSAGE = 'Дата допуску передує даті найму.';
        END IF;
    ELSE
        assignment := OLD;
    END IF;

    -- По одному запису журналу на водія та відповідальний за авто підрозділ.
    FOR recipient IN recipients(assignment.driver_id, assignment.vehicle_id) LOOP
        INSERT INTO public.lab2_assignment_audit
            (operation, driver_id, vehicle_id, assigned_on, recipient_kind, recipient_id)
        VALUES (TG_OP, assignment.driver_id, assignment.vehicle_id, assignment.assigned_on,
                recipient.kind, recipient.id);
    END LOOP;

    RETURN NULL; -- Повернене значення рядкового AFTER-тригера ігнорується.
EXCEPTION
    WHEN SQLSTATE 'P2001' THEN
        -- Клієнт отримує код порушення обмеження; контекст доступний у PostgreSQL.
        RAISE check_violation USING
            CONSTRAINT = 'assignment_not_before_hire',
            MESSAGE = 'Дата допуску не може передувати даті найму водія.',
            DETAIL = format('Водій %s: найм %s, допуск %s.',
                            assignment.driver_id, hired, assignment.assigned_on);
END;
$function$;

DROP TRIGGER IF EXISTS lab2_assignment_before_change ON public.driver_vehicle_assignments;

CREATE OR REPLACE TRIGGER lab2_assignment_after_change
AFTER DELETE OR INSERT ON public.driver_vehicle_assignments
FOR EACH ROW EXECUTE FUNCTION public.lab2_audit_assignment();

COMMIT;
