CREATE INDEX lab2_vehicle_registration_hash ON public.vehicles
    USING hash (lower(registration_number));

CREATE INDEX lab2_vehicle_model_gin ON public.vehicles
    USING gin (to_tsvector('simple', model));
