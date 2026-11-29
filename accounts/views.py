import json

from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST


def credentials(request):
    if request.content_type != "application/json":
        return None
    try:
        data = json.loads(request.body)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    fields = ("username", "password", "password_confirmation")
    if any(not isinstance(data.get(field, ""), str) for field in fields):
        return None
    return data


def session_response(request, status=200):
    user = {"username": request.user.get_username()} if request.user.is_authenticated else None
    return JsonResponse({"user": user, "csrf_token": get_token(request)}, status=status)


@never_cache
@require_GET
def session(request):
    return session_response(request)


@never_cache
@require_POST
def register(request):
    data = credentials(request)
    if data is None:
        return JsonResponse({"error": "Expected JSON credentials."}, status=400)

    form = UserCreationForm({
        "username": data.get("username", ""),
        "password1": data.get("password", ""),
        "password2": data.get("password_confirmation", ""),
    })
    if not form.is_valid():
        return JsonResponse({"errors": form.errors}, status=400)

    login(request, form.save())
    return session_response(request, status=201)


@never_cache
@require_POST
def sign_in(request):
    data = credentials(request)
    if data is None:
        return JsonResponse({"error": "Expected JSON credentials."}, status=400)

    form = AuthenticationForm(request, data=data)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors}, status=400)

    login(request, form.get_user())
    return session_response(request)


@never_cache
@require_POST
def sign_out(request):
    logout(request)
    return session_response(request)
