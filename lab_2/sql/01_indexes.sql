CREATE INDEX lab2_vehicle_year_btree ON public.vehicles
    USING btree (production_year DESC, vehicle_id);

CREATE INDEX lab2_vehicle_batch_position_brin ON public.vehicles
    USING brin (
        (substring(registration_number FROM '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer)
    ) WITH (pages_per_range = 16);
