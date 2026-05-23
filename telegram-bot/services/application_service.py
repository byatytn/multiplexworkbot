from firebase import save_worker


async def submit_application(
    full_name: str,
    age: int,
    phone: str,
    comment: str,
    telegram_user_id: int,
) -> int:
    """
    Persist a new job application to the Workers Firestore collection.
    Returns the auto-incremented numeric worker ID.
    """
    data = {
        "fullName": full_name,
        "age": age,
        "phone": phone,
        "comment": comment,
        "telegramUserId": telegram_user_id,
    }
    worker_id = await save_worker(data)
    return worker_id
