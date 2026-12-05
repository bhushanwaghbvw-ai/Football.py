import requests
from django.conf import settings


def api_url(path: str) -> str:
    return f"{settings.API_BASE_URL}{path}"


def api_headers(request) -> dict[str, str]:
    token = request.session.get("access_token")
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def api_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return f"The API returned HTTP {response.status_code}."
    detail = payload.get("detail")
    if isinstance(detail, str):
        return detail
    return f"The API returned HTTP {response.status_code}."
