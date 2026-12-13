"""FastAPI router exports for Aanchal Backend."""

from app.routers.ai import router as ai_router
from app.routers.auth import router as auth_router
from app.routers.beds import router as beds_router
from app.routers.bookings import router as bookings_router
from app.routers.checkups import router as checkups_router
from app.routers.facilities import router as facilities_router
from app.routers.mothers import router as mothers_router
from app.routers.newborns import router as newborns_router
from app.routers.notifications import router as notifications_router
from app.routers.referrals import care_router
from app.routers.referrals import router as referrals_router
from app.routers.sos import router as sos_router
from app.routers.sync import router as sync_router
from app.routers.vaccinations import router as vaccinations_router

__all__ = [
    "ai_router",
    "auth_router",
    "beds_router",
    "bookings_router",
    "care_router",
    "checkups_router",
    "facilities_router",
    "mothers_router",
    "newborns_router",
    "notifications_router",
    "referrals_router",
    "sos_router",
    "sync_router",
    "vaccinations_router",
]
