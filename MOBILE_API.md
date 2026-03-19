# Mobile API Reference — EV Platform

This document describes the mobile API layer added to `lasman007/ev-platform` so the React Native ride-sharing app (`ssahmadtijani/EV-ASSETS`) can use a real backend instead of mocks.

---

## Base URL

```
https://<your-backend-host>/api/v1
```

All mobile endpoints are namespaced under `/api/v1/mobile/...`.

---

## Authentication

The mobile API uses **JWT Bearer tokens** — the same JWT system as the existing admin/operations portal.

### Token types

| Type | Lifetime | Purpose |
|------|----------|---------|
| `access_token` | 60 minutes | Included in `Authorization: Bearer <token>` headers |
| `refresh_token` | 7 days | Exchange for a new access token via `POST /mobile/auth/refresh` |

### Roles for mobile users

| Role | Access |
|------|--------|
| `rider` | Can request rides, view and cancel their own rides |
| `driver` | Can view available rides, accept/decline, progress ride status, update location |

> ⚠️ **Note:** The existing portal roles (`admin`, `fleet_manager`, `supervisor`, `viewer`) are blocked from the mobile login endpoint. They must use `POST /auth/login` instead.

---

## Mobile Auth Endpoints

### Register

```
POST /api/v1/mobile/auth/register
```

Create a new mobile account (rider or driver).

**Request body:**
```json
{
  "email": "rider@example.com",
  "password": "securepassword",
  "full_name": "Jane Rider",
  "phone": "+2348012345678",
  "role": "rider"
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `email` | string | ✅ | Must be unique |
| `password` | string | ✅ | |
| `full_name` | string | ✅ | |
| `phone` | string | ❌ | |
| `role` | `"rider"` \| `"driver"` | ✅ | |

When `role=driver`, a pending `Driver` profile is automatically created and linked to the user. The driver must complete onboarding (document upload, vehicle assignment) via the operations portal before they can accept rides.

**Response `201`:**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "user": {
    "id": 42,
    "email": "rider@example.com",
    "full_name": "Jane Rider",
    "phone": "+2348012345678",
    "role": "rider",
    "is_active": true,
    "created_at": "2026-03-19T10:00:00Z",
    "driver_id": null
  }
}
```

> For `role=driver`, `driver_id` will be a non-null integer pointing to the auto-created Driver record.

---

### Login

```
POST /api/v1/mobile/auth/login
```

**Request body:**
```json
{
  "email": "rider@example.com",
  "password": "securepassword"
}
```

**Response `200`:** Same shape as register response.

---

### Refresh token

```
POST /api/v1/mobile/auth/refresh
```

**Request body:**
```json
{ "refresh_token": "eyJ..." }
```

**Response `200`:** Same shape as register response.

---

### Get current user profile

```
GET /api/v1/mobile/auth/me
Authorization: Bearer <access_token>
```

**Response `200`:**
```json
{
  "id": 42,
  "email": "rider@example.com",
  "full_name": "Jane Rider",
  "phone": "+2348012345678",
  "role": "rider",
  "is_active": true,
  "created_at": "2026-03-19T10:00:00Z",
  "driver_id": null
}
```

---

## Rider Endpoints

All rider endpoints require `Authorization: Bearer <access_token>` with `role=rider`.

---

### Estimate fare

```
POST /api/v1/mobile/rider/rides/estimate
```

No authentication required.

**Request body:**
```json
{
  "pickup_lat": 6.4550,
  "pickup_lng": 3.3841,
  "destination_lat": 6.5244,
  "destination_lng": 3.3792
}
```

**Response `200`:**
```json
{
  "estimated_distance_km": 10.2,
  "estimated_fare": 2030.0,
  "base_fare": 500.0,
  "per_km_rate": 150.0,
  "min_fare": 700.0,
  "fare_config_name": "Standard Lagos Rate"
}
```

---

### Request a ride

```
POST /api/v1/mobile/rider/rides
Authorization: Bearer <access_token>
```

**Request body:**
```json
{
  "pickup_lat": 6.4550,
  "pickup_lng": 3.3841,
  "pickup_address": "Victoria Island, Lagos",
  "destination_lat": 6.5244,
  "destination_lng": 3.3792,
  "destination_address": "Ikeja, Lagos",
  "payment_method": "cash",
  "notes": "Please call on arrival"
}
```

**Response `201`:** A [Ride object](#ride-object).

A `new_ride_request` event is also pushed over WebSocket to all connected drivers.

---

### Get current active ride

```
GET /api/v1/mobile/rider/rides/current
Authorization: Bearer <access_token>
```

Returns the rider's current in-progress ride, or `null` if none.

---

### Get ride by ID

```
GET /api/v1/mobile/rider/rides/{ride_id}
Authorization: Bearer <access_token>
```

Returns `404` if the ride belongs to a different rider.

---

### Cancel a ride

```
POST /api/v1/mobile/rider/rides/{ride_id}/cancel
Authorization: Bearer <access_token>
```

**Request body:**
```json
{ "cancellation_reason": "Changed my plans" }
```

A `cancellation_fee` may be applied if the driver was already dispatched.

**Response `200`:** Updated [Ride object](#ride-object).

---

### Ride history

```
GET /api/v1/mobile/rider/rides?status=completed&page=1&limit=20
Authorization: Bearer <access_token>
```

| Query param | Type | Default | Notes |
|-------------|------|---------|-------|
| `status` | string | all | Filter by ride status |
| `page` | int | 1 | 1-based page number |
| `limit` | int | 20 | Max 100 |

**Response `200`:**
```json
{
  "rides": [ ... ],
  "total": 47
}
```

---

### Get assigned driver details

```
GET /api/v1/mobile/rider/rides/{ride_id}/driver
Authorization: Bearer <access_token>
```

Returns `null` if no driver has been assigned yet.

**Response `200`:**
```json
{
  "driver_id": 7,
  "full_name": "Emeka Okafor",
  "phone": "+2348099999999",
  "vehicle_plate": "LG-456-ABC",
  "vehicle_make_model": "Tesla Model 3",
  "average_rating": 4.8,
  "total_trips": 320,
  "current_lat": 6.4512,
  "current_lng": 3.3795
}
```

---

## Driver Endpoints

All driver endpoints require `Authorization: Bearer <access_token>` with `role=driver`.

> **Pre-condition:** Before a driver can accept rides, their Driver profile must have `status=active` and they must have an active vehicle assignment. This is managed by operations staff via the admin portal.

---

### Get available ride requests

```
GET /api/v1/mobile/driver/rides/available
Authorization: Bearer <access_token>
```

Returns all rides in `requested` status that any driver can accept.

Returns `403` if the driver's status is not `active`.

---

### Get current active trip

```
GET /api/v1/mobile/driver/rides/current
Authorization: Bearer <access_token>
```

Returns the driver's current in-progress trip, or `null` if none.

---

### Driver trip history

```
GET /api/v1/mobile/driver/rides?status=completed&page=1&limit=20
Authorization: Bearer <access_token>
```

Same query parameters as rider history.

---

### Accept a ride

```
POST /api/v1/mobile/driver/rides/{ride_id}/accept
Authorization: Bearer <access_token>
```

Assigns this driver and their active vehicle to the trip. Transitions status: `requested → dispatched`.

Returns `409` if another driver already accepted the ride.
Returns `400` if no active vehicle assignment exists.

---

### Decline a ride

```
POST /api/v1/mobile/driver/rides/{ride_id}/decline
Authorization: Bearer <access_token>
```

The ride remains `requested` for another driver to accept.

**Response `200`:**
```json
{ "message": "Ride declined", "ride_id": 12 }
```

---

### Update ride status

```
POST /api/v1/mobile/driver/rides/{ride_id}/status
Authorization: Bearer <access_token>
```

**Request body:**
```json
{
  "status": "driver_en_route",
  "actual_distance_km": null
}
```

| Transition | When to use |
|-----------|-------------|
| `dispatched → driver_en_route` | Driver has started heading to pickup |
| `driver_en_route → in_progress` | Rider has been picked up |
| `in_progress → completed` | Ride has finished |

`actual_distance_km` is optional for `completed` — if omitted, the estimated distance is used.

---

### Update driver location

```
POST /api/v1/mobile/driver/location
Authorization: Bearer <access_token>
```

**Request body:**
```json
{
  "latitude": 6.4550,
  "longitude": 3.3841,
  "heading": 270.0,
  "speed_kmh": 45.0,
  "accuracy_meters": 5.0
}
```

- Stores a GPS tracking entry against the driver's active vehicle (enables existing fleet dashboard tracking).
- Broadcasts a `driver_location` event over the rider's ride WebSocket if a ride is in progress.

---

## WebSocket Endpoints

### Ride tracking (rider and driver)

```
WS /api/v1/mobile/ws/ride/{ride_id}?token=<access_token>
```

Subscribe to real-time updates for a specific ride. Both the rider who requested the ride and the assigned driver can connect.

**On connect**, the server immediately sends the current ride state:
```json
{
  "event": "ride_state",
  "ride": { ... }
}
```

**Subsequent events pushed by the server:**

| Event | Payload | Trigger |
|-------|---------|---------|
| `driver_accepted` | `{ride_id, driver_id, driver_name, vehicle_plate}` | Driver accepts the ride |
| `status_changed` | `{ride_id, status}` | Driver updates ride status |
| `driver_location` | `{ride_id, latitude, longitude, heading, speed_kmh, timestamp}` | Driver calls `POST /driver/location` |
| `ride_cancelled` | `{ride_id, reason}` | Rider cancels the ride |

**Sending from client:** The client can send any text as a keep-alive ping; the server discards it.

---

### Driver requests feed

```
WS /api/v1/mobile/ws/driver/requests?token=<access_token>
```

Subscribe to new ride requests. Only accessible to `role=driver` users.

**Events pushed by the server:**

| Event | Payload | Trigger |
|-------|---------|---------|
| `new_ride_request` | `{ride_id, pickup_address, pickup_lat, pickup_lng, destination_address, estimated_fare, estimated_distance_km, requested_at}` | A rider requests a new ride |

---

## Ride Object

All ride endpoints return a ride object in this shape:

```json
{
  "id": 12,
  "status": "in_progress",
  "rider_name": "Jane Rider",
  "rider_phone": "+2348012345678",
  "pickup_address": "Victoria Island, Lagos",
  "pickup_lat": 6.4550,
  "pickup_lng": 3.3841,
  "destination_address": "Ikeja, Lagos",
  "destination_lat": 6.5244,
  "destination_lng": 3.3792,
  "driver_id": 7,
  "vehicle_id": 3,
  "estimated_distance_km": 10.2,
  "estimated_fare": 2030.0,
  "actual_distance_km": null,
  "actual_fare": null,
  "payment_method": "cash",
  "payment_status": "pending",
  "notes": null,
  "cancellation_reason": null,
  "cancellation_fee": null,
  "driver_name": "Emeka Okafor",
  "vehicle_plate": "LG-456-ABC",
  "requested_at": "2026-03-19T10:05:00Z",
  "dispatched_at": "2026-03-19T10:07:00Z",
  "driver_en_route_at": "2026-03-19T10:09:00Z",
  "started_at": "2026-03-19T10:15:00Z",
  "completed_at": null,
  "cancelled_at": null,
  "created_at": "2026-03-19T10:05:00Z"
}
```

### Ride status lifecycle

```
requested → dispatched → driver_en_route → in_progress → completed
                    ↘           ↘               ↘
                    cancelled   cancelled       cancelled
```

| Status | Meaning |
|--------|---------|
| `requested` | Rider has requested — waiting for a driver |
| `dispatched` | Driver accepted — heading to rider soon |
| `driver_en_route` | Driver is actively en route to pickup |
| `in_progress` | Rider picked up — trip underway |
| `completed` | Trip finished successfully |
| `cancelled` | Cancelled by rider or driver at any stage |

---

## Seed / Test Data

### Creating a fare configuration

Before any ride requests can be accepted, an active fare configuration must exist.  
This is created via the **operations portal** API (requires `fleet_manager` role):

```http
POST /api/v1/trips/fare-config
Authorization: Bearer <fleet_manager_token>

{
  "name": "Standard Lagos Rate",
  "base_fare": 500.0,
  "per_km_rate": 150.0,
  "cancellation_fee": 300.0,
  "min_fare": 700.0,
  "road_factor": 1.3
}
```

The `backend/seed.py` script (if available) may already create this.

### Driver onboarding flow

1. Driver registers on the mobile app → `POST /mobile/auth/register` with `role=driver`
2. A pending Driver record is auto-created  
3. Operations staff review the driver via the admin portal:
   - Upload and verify NIN, BVN, licence
   - Set `status=active`
   - Assign a vehicle via `POST /api/v1/assignments`
4. Driver can now accept rides

### Quick test flow

```
1. Register rider:   POST /mobile/auth/register  (role=rider)
2. Register driver:  POST /mobile/auth/register  (role=driver)
   — operations staff must activate driver and assign vehicle —
3. Rider estimates:  POST /mobile/rider/rides/estimate
4. Rider requests:   POST /mobile/rider/rides
5. Driver lists:     GET  /mobile/driver/rides/available
6. Driver accepts:   POST /mobile/driver/rides/{id}/accept
7. Driver en route:  POST /mobile/driver/rides/{id}/status  {"status":"driver_en_route"}
8. Driver started:   POST /mobile/driver/rides/{id}/status  {"status":"in_progress"}
9. Driver updates loc: POST /mobile/driver/location
10. Driver completes: POST /mobile/driver/rides/{id}/status  {"status":"completed"}
```

---

## Updating the mobile app's base URL

In `ssahmadtijani/EV-ASSETS`, update `src/utils/constants.ts`:

```typescript
export const BASE_URL = 'https://<your-ev-platform-host>/api/v1';
```

The auth service calls should map as follows:

| Mobile app call | Backend endpoint |
|----------------|-----------------|
| `login(email, password)` | `POST /mobile/auth/login` |
| `register(...)` | `POST /mobile/auth/register` |
| `getProfile()` | `GET /mobile/auth/me` |
| `refreshToken(token)` | `POST /mobile/auth/refresh` |
| `requestRide(...)` | `POST /mobile/rider/rides` |
| `estimateFare(...)` | `POST /mobile/rider/rides/estimate` |
| `getRideStatus(id)` | `GET /mobile/rider/rides/{id}` |
| `cancelRide(id, reason)` | `POST /mobile/rider/rides/{id}/cancel` |
| `getRideHistory()` | `GET /mobile/rider/rides` |
| `getAssignedDriver(rideId)` | `GET /mobile/rider/rides/{id}/driver` |
| `getNearbyRequests()` | `GET /mobile/driver/rides/available` |
| `acceptRide(id)` | `POST /mobile/driver/rides/{id}/accept` |
| `declineRide(id)` | `POST /mobile/driver/rides/{id}/decline` |
| `updateRideStatus(id, status)` | `POST /mobile/driver/rides/{id}/status` |
| `updateLocation(lat, lng)` | `POST /mobile/driver/location` |
| `getDriverHistory()` | `GET /mobile/driver/rides` |
| `getCurrentTrip()` | `GET /mobile/driver/rides/current` |
| Track ride (WS) | `WS /mobile/ws/ride/{id}?token=...` |
| Driver requests (WS) | `WS /mobile/ws/driver/requests?token=...` |

---

## Known Limitations & Future Work

1. **Driver vehicle requirement**: Drivers must have a vehicle assigned by an operator before they can accept rides. A future enhancement could allow self-service vehicle selection or a marketplace-style flow.

2. **Push notifications**: The WebSocket approach requires the app to be open. Add APNs/FCM push notifications for ride requests when the driver app is backgrounded.

3. **Real-time location accuracy**: Driver location is stored in GPS tracking and broadcast over WebSocket. Consider adding a dedicated in-memory location store (Redis) for sub-second latency.

4. **Payment processing**: `payment_status` and `payment_method` fields are present but no payment gateway is integrated. Add Paystack/Flutterwave for card and bank transfer payments.

5. **Driver rating system**: `average_rating` exists on the Driver model but there is no endpoint for riders to submit ratings after a trip.

6. **Alembic migrations**: The new `user_id` column on the `drivers` table and any future schema changes need Alembic migration files for production deployments.  
   Run: `alembic revision --autogenerate -m "add driver user_id"` then `alembic upgrade head`.
