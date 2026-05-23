from firebase import save_application


async def submit_application(
    full_name: str,
    age: int,
    phone: str,
    comment: str,
    telegram_user_id: int,
) -> str:
    """
    Persist a new job application to Firestore.
    Returns the generated application_id.
    """
    data = {
        "full_name": full_name,
        "age": age,
        "phone": phone,
        "comment": comment,
        "telegram_user_id": telegram_user_id,
    }
    application_id = await save_application(data)
    return application_id
