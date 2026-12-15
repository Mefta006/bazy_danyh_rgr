from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Identity, SmallInteger, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("btrim(name) <> ''"),
        CheckConstraint("btrim(location) <> ''"),
        {"schema": "public"},
    )

    department_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    location: Mapped[str] = mapped_column(Text)
    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="department", passive_deletes="all")


class Driver(Base):
    __tablename__ = "drivers"
    __table_args__ = (
        CheckConstraint("btrim(license_number) <> ''"),
        CheckConstraint("btrim(full_name) <> ''"),
        {"schema": "public"},
    )

    driver_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    license_number: Mapped[str] = mapped_column(Text, unique=True)
    full_name: Mapped[str] = mapped_column(Text)
    hired_on: Mapped[date]
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="driver", passive_deletes="all")


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("btrim(registration_number) <> ''"),
        CheckConstraint("btrim(model) <> ''"),
        CheckConstraint("production_year >= 1886"),
        {"schema": "public"},
    )

    vehicle_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    registration_number: Mapped[str] = mapped_column(Text, unique=True)
    model: Mapped[str] = mapped_column(Text)
    production_year: Mapped[int] = mapped_column(SmallInteger)
    department_id: Mapped[int] = mapped_column(ForeignKey("public.departments.department_id"))
    department: Mapped[Department] = relationship(back_populates="vehicles")
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="vehicle", passive_deletes="all")


class Assignment(Base):
    __tablename__ = "driver_vehicle_assignments"
    __table_args__ = {"schema": "public"}

    driver_id: Mapped[int] = mapped_column(ForeignKey("public.drivers.driver_id"), primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("public.vehicles.vehicle_id"), primary_key=True)
    assigned_on: Mapped[date]
    driver: Mapped[Driver] = relationship(back_populates="assignments")
    vehicle: Mapped[Vehicle] = relationship(back_populates="assignments")
