-- Лабораторна робота № 1. Автопарк підприємства.
-- Виконати один раз у порожній базі fleet_lab1.
BEGIN;

CREATE TABLE public.departments (
    department_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE CHECK (btrim(name) <> ''),
    location text NOT NULL CHECK (btrim(location) <> '')
);

CREATE TABLE public.drivers (
    driver_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    license_number text NOT NULL UNIQUE CHECK (btrim(license_number) <> ''),
    full_name text NOT NULL CHECK (btrim(full_name) <> ''),
    hired_on date NOT NULL
);

CREATE TABLE public.vehicles (
    vehicle_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    registration_number text NOT NULL UNIQUE CHECK (btrim(registration_number) <> ''),
    model text NOT NULL CHECK (btrim(model) <> ''),
    production_year smallint NOT NULL CHECK (production_year >= 1886),
    department_id integer NOT NULL REFERENCES public.departments (department_id)
);

CREATE TABLE public.driver_vehicle_assignments (
    driver_id integer NOT NULL REFERENCES public.drivers (driver_id),
    vehicle_id integer NOT NULL REFERENCES public.vehicles (vehicle_id),
    assigned_on date NOT NULL,
    PRIMARY KEY (driver_id, vehicle_id)
);

COMMIT;
