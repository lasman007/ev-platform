"""Tests for the mobile API layer (/api/v1/mobile/...).

These tests use pytest + httpx AsyncClient against an in-memory SQLite database
so they run without a real PostgreSQL instance.

Run with:
    cd backend
    pytest tests/test_mobile_api.py -v
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.core.database import Base, get_db
from main import app

# ─── In-memory test database ───

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession):
    """HTTP client wired to the test database."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# ─── Helpers ───

async def _seed_fare_config(client: AsyncClient, token: str) -> dict:
    """Create a fare config via the ops endpoint."""
    resp = await client.post(
        "/api/v1/trips/fare-config",
        json={
            "name": "Test Rate",
            "base_fare": 500.0,
            "per_km_rate": 150.0,
            "cancellation_fee": 300.0,
            "min_fare": 700.0,
            "road_factor": 1.3,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _create_admin(client: AsyncClient) -> tuple[str, dict]:
    """Seed an admin user and return (token, user_data)."""
    from app.core.security import hash_password
    from app.models.user import User
    from sqlalchemy import select

    # We need to insert directly since /users/ requires admin token (chicken-and-egg)
    # Work around by using the DB fixture through a custom endpoint override.
    # Instead, register via the public register endpoint and patch the role.
    resp = await client.post(
        "/api/v1/mobile/auth/register",
        json={
            "email": "admin@test.com",
            "password": "admin123",
            "full_name": "Admin User",
            "role": "rider",
        },
    )
    assert resp.status_code == 201, resp.text
    # The admin role must be assigned directly (no public endpoint for that)
    # For tests, we patch via the DB session
    return resp.json()["access_token"], resp.json()["user"]


# ═══════════════════════════════════════════════════════════════════
#  AUTH TESTS
# ═══════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_register_rider(client: AsyncClient):
    resp = await client.post(
        "/api/v1/mobile/auth/register",
        json={
            "email": "rider@test.com",
            "password": "pass123",
            "full_name": "Test Rider",
            "phone": "+2348000000001",
            "role": "rider",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["role"] == "rider"
    assert data["user"]["email"] == "rider@test.com"
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["driver_id"] is None


@pytest.mark.asyncio
async def test_register_driver_creates_driver_profile(client: AsyncClient):
    resp = await client.post(
        "/api/v1/mobile/auth/register",
        json={
            "email": "driver@test.com",
            "password": "pass123",
            "full_name": "Test Driver",
            "phone": "+2348000000002",
            "role": "driver",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["role"] == "driver"
    assert data["user"]["driver_id"] is not None, "driver_id should be set for driver accounts"


@pytest.mark.asyncio
async def test_register_invalid_role(client: AsyncClient):
    resp = await client.post(
        "/api/v1/mobile/auth/register",
        json={
            "email": "bad@test.com",
            "password": "pass123",
            "full_name": "Bad Role",
            "role": "admin",
        },
    )
    assert resp.status_code == 422  # pydantic validation error


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    payload = {
        "email": "dup@test.com",
        "password": "pass123",
        "full_name": "Dup User",
        "role": "rider",
    }
    await client.post("/api/v1/mobile/auth/register", json=payload)
    resp = await client.post("/api/v1/mobile/auth/register", json=payload)
    assert resp.status_code == 400
    assert "already registered" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_login_rider(client: AsyncClient):
    await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "lr@test.com", "password": "pass123", "full_name": "LR", "role": "rider"},
    )
    resp = await client.post(
        "/api/v1/mobile/auth/login",
        json={"email": "lr@test.com", "password": "pass123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == "rider"
    assert "access_token" in data


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "wp@test.com", "password": "correct", "full_name": "WP", "role": "rider"},
    )
    resp = await client.post(
        "/api/v1/mobile/auth/login",
        json={"email": "wp@test.com", "password": "wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient):
    reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "me@test.com", "password": "pass123", "full_name": "Me", "role": "rider"},
    )
    token = reg.json()["access_token"]
    resp = await client.get(
        "/api/v1/mobile/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@test.com"


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient):
    reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rt@test.com", "password": "pass123", "full_name": "RT", "role": "rider"},
    )
    refresh_token = reg.json()["refresh_token"]
    resp = await client.post(
        "/api/v1/mobile/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


# ═══════════════════════════════════════════════════════════════════
#  FARE ESTIMATE
# ═══════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_fare_estimate_no_config(client: AsyncClient):
    """Returns 500 when no fare config is seeded."""
    resp = await client.post(
        "/api/v1/mobile/rider/rides/estimate",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
    )
    assert resp.status_code == 500


@pytest.mark.asyncio
async def test_fare_estimate_with_config(client: AsyncClient, db_session: AsyncSession):
    """Fare estimate returns a valid estimate when config is present."""
    # Seed fare config directly via SQLAlchemy (no admin token needed in this approach)
    from app.models.trip import FareConfig

    config = FareConfig(
        name="Test Rate",
        base_fare=500.0,
        per_km_rate=150.0,
        cancellation_fee=300.0,
        min_fare=700.0,
        road_factor=1.3,
        is_active=True,
    )
    db_session.add(config)
    await db_session.flush()

    resp = await client.post(
        "/api/v1/mobile/rider/rides/estimate",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["estimated_fare"] >= 700.0  # at least min_fare
    assert data["estimated_distance_km"] > 0


# ═══════════════════════════════════════════════════════════════════
#  RIDER RIDE FLOW
# ═══════════════════════════════════════════════════════════════════


@pytest_asyncio.fixture
async def rider_token(client: AsyncClient) -> str:
    reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rider2@test.com", "password": "pass123", "full_name": "Rider Two", "role": "rider"},
    )
    return reg.json()["access_token"]


@pytest_asyncio.fixture
async def seeded_fare_config(db_session: AsyncSession):
    from app.models.trip import FareConfig

    config = FareConfig(
        name="Test Rate",
        base_fare=500.0,
        per_km_rate=150.0,
        cancellation_fee=300.0,
        min_fare=700.0,
        road_factor=1.3,
        is_active=True,
    )
    db_session.add(config)
    await db_session.flush()
    return config


@pytest.mark.asyncio
async def test_rider_request_ride(
    client: AsyncClient, rider_token: str, seeded_fare_config
):
    resp = await client.post(
        "/api/v1/mobile/rider/rides",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "pickup_address": "Victoria Island, Lagos",
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
            "destination_address": "Ikeja, Lagos",
            "payment_method": "cash",
        },
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "requested"
    assert data["rider_name"] == "Rider Two"
    assert data["estimated_fare"] >= 700.0


@pytest.mark.asyncio
async def test_rider_list_rides(
    client: AsyncClient, rider_token: str, seeded_fare_config
):
    # Create two rides
    ride_payload = {
        "pickup_lat": 6.4550,
        "pickup_lng": 3.3841,
        "destination_lat": 6.5244,
        "destination_lng": 3.3792,
    }
    await client.post(
        "/api/v1/mobile/rider/rides",
        json=ride_payload,
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    await client.post(
        "/api/v1/mobile/rider/rides",
        json=ride_payload,
        headers={"Authorization": f"Bearer {rider_token}"},
    )

    resp = await client.get(
        "/api/v1/mobile/rider/rides",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["rides"]) == 2


@pytest.mark.asyncio
async def test_rider_cancel_ride(
    client: AsyncClient, rider_token: str, seeded_fare_config
):
    create_resp = await client.post(
        "/api/v1/mobile/rider/rides",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    ride_id = create_resp.json()["id"]

    cancel_resp = await client.post(
        f"/api/v1/mobile/rider/rides/{ride_id}/cancel",
        json={"cancellation_reason": "Changed my mind"},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"
    assert cancel_resp.json()["cancellation_reason"] == "Changed my mind"


@pytest.mark.asyncio
async def test_rider_cannot_see_others_rides(
    client: AsyncClient, rider_token: str, seeded_fare_config
):
    # Register a second rider
    reg2 = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rider3@test.com", "password": "pass123", "full_name": "Rider Three", "role": "rider"},
    )
    token2 = reg2.json()["access_token"]

    # Rider 2 creates a ride
    create_resp = await client.post(
        "/api/v1/mobile/rider/rides",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
        headers={"Authorization": f"Bearer {token2}"},
    )
    ride_id = create_resp.json()["id"]

    # Rider 1 tries to get rider 2's ride — should 404
    resp = await client.get(
        f"/api/v1/mobile/rider/rides/{ride_id}",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert resp.status_code == 404


# ═══════════════════════════════════════════════════════════════════
#  DRIVER TESTS
# ═══════════════════════════════════════════════════════════════════


@pytest_asyncio.fixture
async def driver_token_and_id(client: AsyncClient) -> tuple[str, int]:
    reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={
            "email": "driver2@test.com",
            "password": "pass123",
            "full_name": "Driver Two",
            "phone": "+2348111111111",
            "role": "driver",
        },
    )
    data = reg.json()
    return data["access_token"], data["user"]["driver_id"]


@pytest.mark.asyncio
async def test_driver_available_rides_requires_active_status(
    client: AsyncClient, driver_token_and_id: tuple
):
    """A pending driver (default status) cannot see available rides."""
    token, _ = driver_token_and_id
    resp = await client.get(
        "/api/v1/mobile/driver/rides/available",
        headers={"Authorization": f"Bearer {token}"},
    )
    # pending driver → 403
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_driver_available_rides_active(
    client: AsyncClient,
    driver_token_and_id: tuple,
    seeded_fare_config,
    db_session: AsyncSession,
):
    """An active driver sees ride requests."""
    token, driver_id = driver_token_and_id

    # Activate the driver
    from app.models.driver import Driver
    from sqlalchemy import select

    result = await db_session.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one()
    driver.status = "active"
    await db_session.flush()

    # Seed a ride request via a rider
    rider_reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rider_x@test.com", "password": "pass123", "full_name": "Rider X", "role": "rider"},
    )
    rider_token = rider_reg.json()["access_token"]
    await client.post(
        "/api/v1/mobile/rider/rides",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
        headers={"Authorization": f"Bearer {rider_token}"},
    )

    resp = await client.get(
        "/api/v1/mobile/driver/rides/available",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_driver_accept_ride(
    client: AsyncClient,
    driver_token_and_id: tuple,
    seeded_fare_config,
    db_session: AsyncSession,
):
    """Driver can accept a ride when they have an active vehicle assignment."""
    token, driver_id = driver_token_and_id

    from app.models.driver import Driver
    from app.models.vehicle import Vehicle
    from app.models.assignment import VehicleAssignment
    from sqlalchemy import select

    # Activate the driver
    result = await db_session.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one()
    driver.status = "active"
    await db_session.flush()

    # Create and assign a vehicle
    vehicle = Vehicle(
        plate_number="LG-001-TEST",
        vin="TESTVIN001",
        chassis_number="CHASSIS001",
        make="Tesla",
        model="Model 3",
        year=2023,
        color="White",
        seating_capacity=4,
        status="assigned",
        current_soc=80.0,
    )
    db_session.add(vehicle)
    await db_session.flush()

    from datetime import date as _date
    assignment = VehicleAssignment(
        vehicle_id=vehicle.id,
        driver_id=driver_id,
        start_date=_date(2024, 1, 1),
        is_active=True,
    )
    db_session.add(assignment)
    await db_session.flush()

    # Rider creates a ride
    rider_reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rider_y@test.com", "password": "pass123", "full_name": "Rider Y", "role": "rider"},
    )
    rider_token = rider_reg.json()["access_token"]
    ride_resp = await client.post(
        "/api/v1/mobile/rider/rides",
        json={
            "pickup_lat": 6.4550,
            "pickup_lng": 3.3841,
            "destination_lat": 6.5244,
            "destination_lng": 3.3792,
        },
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    ride_id = ride_resp.json()["id"]

    # Driver accepts the ride
    accept_resp = await client.post(
        f"/api/v1/mobile/driver/rides/{ride_id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert accept_resp.status_code == 200
    data = accept_resp.json()
    assert data["status"] == "dispatched"
    assert data["driver_id"] == driver_id
    assert data["vehicle_id"] == vehicle.id


@pytest.mark.asyncio
async def test_driver_status_lifecycle(
    client: AsyncClient,
    driver_token_and_id: tuple,
    seeded_fare_config,
    db_session: AsyncSession,
):
    """Driver can progress a ride through the full lifecycle."""
    token, driver_id = driver_token_and_id

    from app.models.driver import Driver
    from app.models.vehicle import Vehicle
    from app.models.assignment import VehicleAssignment
    from sqlalchemy import select

    result = await db_session.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one()
    driver.status = "active"
    await db_session.flush()

    vehicle = Vehicle(
        plate_number="LG-002-TEST",
        vin="TESTVIN002",
        chassis_number="CHASSIS002",
        make="BYD",
        model="Atto 3",
        year=2023,
        color="Blue",
        seating_capacity=5,
        status="assigned",
        current_soc=90.0,
    )
    db_session.add(vehicle)
    await db_session.flush()

    from datetime import date as _date
    assignment = VehicleAssignment(
        vehicle_id=vehicle.id,
        driver_id=driver_id,
        start_date=_date(2024, 1, 1),
        is_active=True,
    )
    db_session.add(assignment)
    await db_session.flush()

    rider_reg = await client.post(
        "/api/v1/mobile/auth/register",
        json={"email": "rider_z@test.com", "password": "pass123", "full_name": "Rider Z", "role": "rider"},
    )
    rider_token = rider_reg.json()["access_token"]
    ride_resp = await client.post(
        "/api/v1/mobile/rider/rides",
        json={"pickup_lat": 6.45, "pickup_lng": 3.38, "destination_lat": 6.52, "destination_lng": 3.38},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    ride_id = ride_resp.json()["id"]

    await client.post(
        f"/api/v1/mobile/driver/rides/{ride_id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    # en_route
    r1 = await client.post(
        f"/api/v1/mobile/driver/rides/{ride_id}/status",
        json={"status": "driver_en_route"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.json()["status"] == "driver_en_route"

    # in_progress
    r2 = await client.post(
        f"/api/v1/mobile/driver/rides/{ride_id}/status",
        json={"status": "in_progress"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.json()["status"] == "in_progress"

    # completed
    r3 = await client.post(
        f"/api/v1/mobile/driver/rides/{ride_id}/status",
        json={"status": "completed", "actual_distance_km": 8.5},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r3.json()["status"] == "completed"
    assert r3.json()["actual_fare"] is not None


@pytest.mark.asyncio
async def test_driver_update_location(
    client: AsyncClient,
    driver_token_and_id: tuple,
    db_session: AsyncSession,
):
    token, driver_id = driver_token_and_id

    resp = await client.post(
        "/api/v1/mobile/driver/location",
        json={"latitude": 6.4550, "longitude": 3.3841, "heading": 90.0, "speed_kmh": 40.0},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data


@pytest.mark.asyncio
async def test_ops_login_blocked_from_mobile(client: AsyncClient, db_session: AsyncSession):
    """Fleet operators (non-rider/driver roles) cannot use the mobile login endpoint."""
    from app.models.user import User
    from app.core.security import hash_password

    user = User(
        email="ops@test.com",
        full_name="Ops User",
        hashed_password=hash_password("pass123"),
        role="supervisor",
    )
    db_session.add(user)
    await db_session.flush()

    resp = await client.post(
        "/api/v1/mobile/auth/login",
        json={"email": "ops@test.com", "password": "pass123"},
    )
    assert resp.status_code == 403
