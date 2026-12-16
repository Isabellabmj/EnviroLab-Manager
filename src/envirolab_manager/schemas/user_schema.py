from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    # Tillader konvertering fra vores User-objekt
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str
    active: bool
    created_at: datetime
