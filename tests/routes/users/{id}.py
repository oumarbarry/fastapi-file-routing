async def get(id: int):
    return {"user": id}


def delete(id: int):
    return {"deleted": id}
