from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):
    id: int
    filename: str
    file_type: str
    file_size: int
    status: DocumentStatus
    text_ready: bool = False
    error_message: str | None
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )