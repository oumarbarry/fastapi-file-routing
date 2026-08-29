from typing import Annotated

from db import USERS
from fastapi import Depends, HTTPException


async def require_existing(id: int) -> int:
    if id not in USERS:
        raise HTTPException(404, "user not found")
    return id


async def get(id: Annotated[int, Depends(require_existing)]):
    return {"id": id, "name": USERS[id]}


async def delete(id: Annotated[int, Depends(require_existing)]):
    return {"deleted": USERS.pop(id)}
