"""API v1 router — aggregates all endpoint modules."""

from fastapi import APIRouter
from app.api.v1.endpoints.auth import router as auth_router, user_router
from app.api.v1.endpoints.vehicles import router as vehicle_router
from app.api.v1.endpoints.drivers import router as driver_router
from app.api.v1.endpoints.tracking import router as tracking_router
from app.api.v1.endpoints.assignments import router as assignment_router
from app.api.v1.endpoints.trips import router as trip_router
from app.api.v1.endpoints.bank_institutions import router as bank_institutions_router
from app.api.v1.endpoints.bank_users import router as bank_users_router
from app.api.v1.endpoints.bank_customers import router as bank_customers_router
from app.api.v1.endpoints.banks import router as banks_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(user_router)
api_router.include_router(vehicle_router)
api_router.include_router(driver_router)
api_router.include_router(tracking_router)
api_router.include_router(assignment_router)
api_router.include_router(trip_router)
api_router.include_router(bank_institutions_router)
api_router.include_router(bank_users_router)
api_router.include_router(bank_customers_router)
api_router.include_router(banks_router)