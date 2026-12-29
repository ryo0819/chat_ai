from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional

class MessageBase(BaseModel):
    role: str
    content: str

class MessageCreate(BaseModel):
    # role はサーバー側で "user" に固定するので、送られてきても使わない
    role: Optional[str] = None
    content: str = Field(min_length=1)

class Message(MessageBase):
    id: int
    session_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class SessionBase(BaseModel):
    title: str

class SessionCreate(BaseModel):
    title: Optional[str] = None

class Session(SessionBase):
    id: int
    created_at: datetime
    messages: List[Message] = []

    class Config:
        from_attributes = True

class SessionList(BaseModel):
    id: int
    title: str
    created_at: datetime

    class Config:
        from_attributes = True
