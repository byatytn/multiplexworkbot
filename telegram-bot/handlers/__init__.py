from .start import router as start_router
from .application import router as application_router
from .admin import router as admin_router

__all__ = ["start_router", "application_router", "admin_router"]
