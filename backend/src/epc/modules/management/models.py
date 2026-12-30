import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, Field


class StateIn(BaseModel):
    state: Literal["active", "waiting_client", "closed"]
    sent_on: Optional[dt.date] = None                      # issued for tender: when it was sent (required) and what
    revision: str = Field(default="", max_length=20)
    note: str = Field(default="", max_length=500)
