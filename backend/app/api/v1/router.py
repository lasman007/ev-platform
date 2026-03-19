"""API v1 router — aggregates all endpoint modules."""

from fastapi import APIRouter
from app.api.v1.endpoints.auth import router as auth_router, user_router
from app.api.v1.endpoints.vehicles import router as vehicle_router
from app.api.v1.endpoints.drivers import router as driver_router
from app.api.v1.endpoints.tracking import router as tracking_router
from app.api.v1.endpoints.assignments import router as assignment_router
from app.api.v1.endpoints.trips import router as trip_router
from app.api.v1.endpoints.mobile import (
    auth_router as mobile_auth_router,
    rider_router as mobile_rider_router,
    driver_router as mobile_driver_router,
    ws_router as mobile_ws_router,
)

api_router = APIRouter()

# Fleet / admin portal routes
api_router.include_router(auth_router)
api_router.include_router(user_router)
api_router.include_router(vehicle_router)
api_router.include_router(driver_router)
api_router.include_router(tracking_router)
api_router.include_router(assignment_router)
api_router.include_router(trip_router)

# Mobile app routes
api_router.include_router(mobile_auth_router)
api_router.include_router(mobile_rider_router)
api_router.include_router(mobile_driver_router)
api_router.include_router(mobile_ws_router)
