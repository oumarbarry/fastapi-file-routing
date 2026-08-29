from db import USERS


async def get():
    return USERS


async def post(name: str):
    user_id = max(USERS) + 1
    USERS[user_id] = name
    return {"id": user_id, "name": name}
