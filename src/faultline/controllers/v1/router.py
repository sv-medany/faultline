from fastapi import APIRouter, Depends
from fastapi.security import HTTPBearer

from faultline.controllers.v1 import document_controller, organization_controller

# HTTPBearer only adds the "Authorize" button to /docs. AuthMiddleware does the checking.
# A breaking change gets a v2 folder beside this one, and v1 keeps working.
router = APIRouter(prefix="/api/v1", dependencies=[Depends(HTTPBearer(auto_error=False))])
router.include_router(organization_controller.router)
router.include_router(document_controller.router)
