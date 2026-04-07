"""Seed script — populates the database with sample data for development."""

import asyncio
import random
from datetime import date, datetime, timedelta, timezone
from app.core.database import async_session, engine, Base
from app.core.security import hash_password
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.driver import Driver
from app.models.tracking import GPSTracking, Geofence
from app.models.vehicle_assignment import VehicleAssignment
from app.models.trip import FareConfig, Trip 

async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        # --- Users ---
        users = [
            User(
                email="admin@evfleet.ng",
                full_name="System Administrator",
                phone="+2348000000001",
                hashed_password=hash_password("admin123"),
                role="admin",
            ),
            User(
                email="fleet@evfleet.ng",
                full_name="Fleet Manager",
                phone="+2348000000002",
                hashed_password=hash_password("fleet123"),
                role="fleet_manager",
            ),
            User(
                email="supervisor@evfleet.ng",
                full_name="Operations Supervisor",
                phone="+2348000000003",
                hashed_password=hash_password("super123"),
                role="supervisor",
            ),
        ]
        for u in users:
            db.add(u)
        await db.flush()
        print(f"Created {len(users)} users")

        # --- Drivers ---
        drivers = []
        for i in range(25):
            d = Driver(
                first_name=random.choice(NIGERIAN_FIRST_NAMES),
                last_name=random.choice(NIGERIAN_LAST_NAMES),
                phone=f"+23480{random.randint(10000000, 99999999)}",
                email=f"driver{i+1}@email.com",
                date_of_birth=date(
                    random.randint(1980, 2000),
                    random.randint(1, 12),
                    random.randint(1, 28),
                ),
                nin=f"{random.randint(10000000000, 99999999999)}",
                drivers_license_number=f"DL-{random.randint(100000, 999999)}",
                drivers_license_expiry=date.today() + timedelta(days=random.randint(90, 730)),
                contract_type=random.choice(["full_time", "part_time", "lease"]),
                monthly_rental_amount=random.choice([150000, 180000, 200000, 250000]),
                status=random.choice(["active", "active", "active", "pending", "suspended"]),
                credit_score=random.randint(60, 180),
                total_trips=random.randint(0, 2000),
                total_distance_km=round(random.uniform(0, 50000), 1),
                average_rating=round(random.uniform(3.5, 5.0), 1),
                emergency_contact_name=f"{random.choice(NIGERIAN_FIRST_NAMES)} {random.choice(NIGERIAN_LAST_NAMES)}",
                emergency_contact_phone=f"+23480{random.randint(10000000, 99999999)}",
            )
            db.add(d)
            drivers.append(d)
        await db.flush()
        print(f"Created {len(drivers)} drivers")

        # --- Vehicles ---
        vehicles = []
        for i in range(50):
            make, model, battery, range_km = random.choice(EV_MAKES)
            prefix = random.choice(ABUJA_PLATES_PREFIX)
            soc = round(random.uniform(10, 100), 1)
            # Vehicles start as available, assigned, charging, or maintenance
            status_choices = ["available", "available", "assigned", "assigned", "assigned", "charging", "maintenance"]
            v_status = random.choice(status_choices)

            v = Vehicle(
                plate_number=f"{prefix}-{random.randint(100, 999)}{random.choice('ABCDEFGH')}{random.choice('JKLMNP')}",
                vin=f"VIN{random.randint(100000000, 999999999)}NG{i:03d}",
                make=make,
                model=model,
                year=random.choice([2023, 2024, 2025]),
                color=random.choice(["White", "Black", "Silver", "Blue", "Green"]),
                seating_capacity=4,
                battery_capacity_kwh=battery,
                range_km=range_km,
                charger_type=random.choice(["CCS", "Type 2", "CHAdeMO"]),
                status=v_status,
                current_soc=soc,
                current_mileage_km=round(random.uniform(0, 30000), 1),
                assigned_driver_id=None,  # Will be set via assignments
                registration_date=date(2024, random.randint(1, 12), random.randint(1, 28)),
                insurance_expiry=date.today() + timedelta(days=random.randint(30, 365)),
            )
            db.add(v)
            vehicles.append(v)
        await db.flush()
        print(f"Created {len(vehicles)} vehicles")

        # --- Assignments (proper vehicle-driver binding) ---
        # from backend.app.models.vehicle_assignments import VehicleAssignment

        active_drivers = [d for d in drivers if d.status == "active"]
        assigned_vehicles = [v for v in vehicles if v.status == "assigned"]
        assignment_count = 0

        # Assign drivers to 'assigned' vehicles
        random.shuffle(active_drivers)
        for i, v in enumerate(assigned_vehicles):
            if i < len(active_drivers):
                driver = active_drivers[i]
                v.assigned_driver_id = driver.id

                assignment = VehicleAssignment(
                    vehicle_id=v.id,
                    driver_id=driver.id,
                    start_date=date.today() - timedelta(days=random.randint(7, 90)),
                    expected_end_date=date.today() + timedelta(days=random.randint(60, 365)),
                    assignment_notes="Initial fleet assignment",
                    assigned_by_user_id=users[1].id,  # Fleet manager
                    is_active=True,
                )
                db.add(assignment)
                assignment_count += 1
            else:
                # Not enough drivers, set vehicle back to available
                v.status = "available"

        # Create some historical (ended) assignments
        remaining_drivers = active_drivers[len(assigned_vehicles):]
        available_vehicles = [v for v in vehicles if v.status == "available"]
        for i in range(min(5, len(remaining_drivers), len(available_vehicles))):
            end_reasons = ["contract_ended", "driver_requested", "admin_reassignment"]
            assignment = VehicleAssignment(
                vehicle_id=available_vehicles[i].id,
                driver_id=remaining_drivers[i].id,
                start_date=date.today() - timedelta(days=random.randint(90, 180)),
                expected_end_date=date.today() - timedelta(days=random.randint(1, 30)),
                actual_end_date=date.today() - timedelta(days=random.randint(1, 30)),
                assignment_notes="Previous assignment",
                end_reason=random.choice(end_reasons),
                end_notes="Assignment completed normally",
                assigned_by_user_id=users[1].id,
                ended_by_user_id=users[0].id,
                is_active=False,
            )
            db.add(assignment)
            assignment_count += 1

        await db.flush()
        print(f"Created {assignment_count} assignments ({sum(1 for v in vehicles if v.status == 'assigned')} active)")

        # --- GPS Data (simulate last 24 hours) ---
        gps_count = 0
        for v in vehicles:
            base_lat, base_lng = random_abuja_coord()
            for minutes_ago in range(0, 1440, 30):  # Every 30 min for 24 hours
                lat = base_lat + random.uniform(-0.02, 0.02)
                lng = base_lng + random.uniform(-0.02, 0.02)
                gps = GPSTracking(
                    vehicle_id=v.id,
                    latitude=round(lat, 6),
                    longitude=round(lng, 6),
                    speed_kmh=round(random.uniform(0, 80), 1) if v.status == "in_service" else 0,
                    heading=round(random.uniform(0, 360), 1),
                    soc_percent=v.current_soc,
                    ignition_on=v.status in ("in_service", "available"),
                    is_charging=v.status == "charging",
                    source="simulated",
                )
                db.add(gps)
                gps_count += 1
        await db.flush()
        print(f"Created {gps_count} GPS records")

        # --- Geofences ---
        geofences = [
            Geofence(
                name="Abuja Central Operations Zone",
                description="Primary operating area covering Abuja city center",
                fence_type="circle",
                center_lat=9.0579,
                center_lng=7.4951,
                radius_km=10.0,
                alert_on_exit=True,
            ),
            Geofence(
                name="Wuse Charging Hub",
                description="Main charging station at Wuse",
                fence_type="circle",
                center_lat=9.0700,
                center_lng=7.4800,
                radius_km=1.0,
                alert_on_entry=True,
                alert_on_exit=True,
            ),
            Geofence(
                name="Gwarinpa Service Area",
                description="Gwarinpa residential zone",
                fence_type="circle",
                center_lat=9.1100,
                center_lng=7.4100,
                radius_km=5.0,
                alert_on_exit=True,
            ),
        ]
        for g in geofences:
            db.add(g)
        await db.flush()
        print(f"Created {len(geofences)} geofences")

        # --- Fare Config ---
        from app.models.trip import FareConfig, Trip

        fare_config = FareConfig(
            name="Standard Abuja Rate",
            base_fare=500.0,
            per_km_rate=150.0,
            cancellation_fee=300.0,
            min_fare=700.0,
            road_factor=1.3,
            is_active=True,
        )
        db.add(fare_config)
        await db.flush()
        print("Created fare configuration")

        # --- Sample Trips ---
        ABUJA_LANDMARKS = [
            ("Wuse 2", 9.0700, 7.4800),
            ("Maitama", 9.0828, 7.4947),
            ("Garki", 9.0400, 7.4900),
            ("Asokoro", 9.0400, 7.5200),
            ("Gwarinpa", 9.1100, 7.4100),
            ("Jabi", 9.0700, 7.4300),
            ("Utako", 9.0800, 7.4500),
            ("Central Business District", 9.0580, 7.4950),
            ("Lugbe", 8.9800, 7.4700),
            ("Kubwa", 9.1500, 7.3300),
        ]
        RIDER_NAMES = [
            "Chioma Okwu", "Babatunde Ajayi", "Ngozi Ibe", "Femi Adeyemo",
            "Aisha Bello", "Tochukwu Nweze", "Khadija Usman", "Segun Ojo",
            "Ifeoma Chukwu", "Musa Danjuma",
        ]
        PAYMENT_METHODS = ["cash", "transfer", "pos"]

        assigned_pairs = []
        for v in vehicles:
            if v.status == "assigned" and v.assigned_driver_id:
                assigned_pairs.append((v.id, v.assigned_driver_id))

        trip_count = 0
        # Completed trips (past)
        for i in range(20):
            pickup = random.choice(ABUJA_LANDMARKS)
            dest = random.choice([l for l in ABUJA_LANDMARKS if l != pickup])
            pair = random.choice(assigned_pairs) if assigned_pairs else None

            import math
            dlat = math.radians(dest[1] - pickup[1])
            dlng = math.radians(dest[2] - pickup[2])
            a = math.sin(dlat/2)**2 + math.cos(math.radians(pickup[1]))*math.cos(math.radians(dest[1]))*math.sin(dlng/2)**2
            dist = 6371 * 2 * math.asin(math.sqrt(a)) * 1.3
            est_fare = max(500 + dist * 150, 700)

            hours_ago = random.randint(1, 72)
            req_time = datetime.now(timezone.utc) - timedelta(hours=hours_ago)

            trip = Trip(
                status="completed",
                rider_name=random.choice(RIDER_NAMES),
                rider_phone=f"+23480{random.randint(10000000, 99999999)}",
                pickup_lat=pickup[1], pickup_lng=pickup[2], pickup_address=pickup[0],
                destination_lat=dest[1], destination_lng=dest[2], destination_address=dest[0],
                driver_id=pair[1] if pair else None,
                vehicle_id=pair[0] if pair else None,
                fare_config_id=fare_config.id,
                estimated_distance_km=round(dist, 2),
                estimated_fare=round(est_fare, 2),
                actual_distance_km=round(dist * random.uniform(0.9, 1.15), 2),
                actual_fare=round(est_fare * random.uniform(0.95, 1.1), 2),
                payment_method=random.choice(PAYMENT_METHODS),
                payment_status="paid",
                created_by=random.choice(["operator", "rider"]),
                requested_at=req_time,
                dispatched_at=req_time + timedelta(minutes=random.randint(1, 5)),
                driver_en_route_at=req_time + timedelta(minutes=random.randint(5, 10)),
                started_at=req_time + timedelta(minutes=random.randint(10, 20)),
                completed_at=req_time + timedelta(minutes=random.randint(30, 60)),
            )
            db.add(trip)
            trip_count += 1

        # Active trips (in progress / dispatched)
        for i in range(3):
            pickup = random.choice(ABUJA_LANDMARKS)
            dest = random.choice([l for l in ABUJA_LANDMARKS if l != pickup])
            status = random.choice(["dispatched", "in_progress", "driver_en_route"])

            trip = Trip(
                status=status,
                rider_name=random.choice(RIDER_NAMES),
                rider_phone=f"+23480{random.randint(10000000, 99999999)}",
                pickup_lat=pickup[1], pickup_lng=pickup[2], pickup_address=pickup[0],
                destination_lat=dest[1], destination_lng=dest[2], destination_address=dest[0],
                fare_config_id=fare_config.id,
                estimated_distance_km=round(random.uniform(3, 15), 2),
                estimated_fare=round(random.uniform(1200, 3500), 2),
                payment_method=random.choice(PAYMENT_METHODS),
                created_by="rider",
                requested_at=datetime.now(timezone.utc) - timedelta(minutes=random.randint(5, 30)),
            )
            db.add(trip)
            trip_count += 1

        # Requested (waiting for dispatch)
        for i in range(2):
            pickup = random.choice(ABUJA_LANDMARKS)
            dest = random.choice([l for l in ABUJA_LANDMARKS if l != pickup])
            trip = Trip(
                status="requested",
                rider_name=random.choice(RIDER_NAMES),
                rider_phone=f"+23480{random.randint(10000000, 99999999)}",
                pickup_lat=pickup[1], pickup_lng=pickup[2], pickup_address=pickup[0],
                destination_lat=dest[1], destination_lng=dest[2], destination_address=dest[0],
                fare_config_id=fare_config.id,
                estimated_distance_km=round(random.uniform(3, 15), 2),
                estimated_fare=round(random.uniform(1200, 3500), 2),
                payment_method=random.choice(PAYMENT_METHODS),
                created_by="rider",
                requested_at=datetime.now(timezone.utc) - timedelta(minutes=random.randint(1, 10)),
            )
            db.add(trip)
            trip_count += 1

        await db.flush()
        print(f"Created {trip_count} trips (20 completed, 3 active, 2 requested)")

        await db.commit()
        print("\nSeed complete!")
        print("Login credentials:")
        print("  Admin:      admin@evfleet.ng / admin123")
        print("  Fleet Mgr:  fleet@evfleet.ng / fleet123")
        print("  Supervisor: supervisor@evfleet.ng / super123")

# Abuja area coordinates
ABUJA_CENTER = (9.0579, 7.4951)
ABUJA_BOUNDS = {
    "lat_min": 8.90, "lat_max": 9.20,
    "lng_min": 7.35, "lng_max": 7.65,
}

EV_MAKES = [
    ("BYD", "e6", 82.0, 400),
    ("BYD", "Atto 3", 60.5, 345),
    ("BYD", "Dolphin", 44.9, 310),
    ("BYD", "Seal", 82.5, 500),
    ("JAC", "iEV7S", 66.0, 300),
    ("Hyundai", "Kona Electric", 64.0, 305),
    ("Nissan", "Leaf", 40.0, 270),
]

NIGERIAN_FIRST_NAMES = [
    "Chukwuemeka", "Adebayo", "Oluwaseun", "Ibrahim", "Nnamdi",
    "Funke", "Blessing", "Emeka", "Yusuf", "Aisha",
    "Tunde", "Ngozi", "Obi", "Fatima", "Chidi",
    "Ade", "Kemi", "Uche", "Musa", "Amina",
]

NIGERIAN_LAST_NAMES = [
    "Okonkwo", "Adeyemi", "Okafor", "Mohammed", "Eze",
    "Abubakar", "Ogundimu", "Nwosu", "Bello", "Onwueme",
    "Adeniyi", "Chukwu", "Lawal", "Nwachukwu", "Olayinka",
]

ABUJA_PLATES_PREFIX = ["ABJ", "FCT", "GWA", "KUJ", "NAS", "KWL"]


def random_abuja_coord():
    lat = random.uniform(ABUJA_BOUNDS["lat_min"], ABUJA_BOUNDS["lat_max"])
    lng = random.uniform(ABUJA_BOUNDS["lng_min"], ABUJA_BOUNDS["lng_max"])
    return round(lat, 6), round(lng, 6)



if __name__ == "__main__":
    asyncio.run(seed())
