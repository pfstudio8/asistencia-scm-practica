"""Lógica de negocio del Vertical Slice de Autenticación Multiusuario."""

from fastapi import HTTPException, status

from backend.features.auth import repository
from backend.features.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    UpdateUserRequest,
    UserProfile,
    UserSummaryItem,
)
from backend.shared.database import hash_password, verify_password
from backend.shared.security import (
    create_session_token,
    revoke_all_user_sessions,
    revoke_session_token,
)


def registrar_usuario(payload: RegisterRequest) -> AuthResponse:
    """Registra un usuario nuevo y abre su primera sesión multiusuario."""
    if repository.username_exists(payload.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El usuario '{payload.username}' ya se encuentra registrado."
            ),
        )

    if repository.email_exists(payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El correo '{payload.email}' ya está asociado a otra cuenta."
            ),
        )

    pwd_hash = hash_password(payload.password)
    created = repository.insert_user(
        username=payload.username,
        nombre_completo=payload.nombre_completo,
        email=payload.email,
        rol=payload.rol,
        password_hash=pwd_hash,
    )
    token = create_session_token(created["id"])
    return AuthResponse(
        mensaje="Cuenta creada exitosamente.",
        usuario=UserProfile(**created),
        access_token=token,
    )


def iniciar_sesion(payload: LoginRequest) -> AuthResponse:
    """Autentica credenciales y emite un token de sesión independiente."""
    user = repository.find_user_by_username_or_email(payload.username)
    if not user or not verify_password(
        payload.password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Credenciales inválidas. Verificá tu usuario y contraseña."
            ),
        )

    if not user.get("activo", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "La cuenta se encuentra deshabilitada. "
                "Contactá a un Administrador."
            ),
        )

    user_public = {k: v for k, v in user.items() if k != "password_hash"}
    token = create_session_token(user_public["id"])
    return AuthResponse(
        mensaje="Sesión iniciada correctamente.",
        usuario=UserProfile(**user_public),
        access_token=token,
    )


def cerrar_sesion(token: str) -> LogoutResponse:
    """Revoca el token de sesión del usuario autenticado."""
    revoke_session_token(token)
    return LogoutResponse(mensaje="Sesión cerrada correctamente.")


def obtener_perfil_actual(current_user: dict) -> UserProfile:
    """Devuelve el perfil público del usuario autenticado."""
    return UserProfile(
        id=current_user["id"],
        username=current_user["username"],
        nombre_completo=current_user["nombre_completo"],
        email=current_user["email"],
        rol=current_user["rol"],
        activo=bool(current_user.get("activo", True)),
        creado_en=current_user["creado_en"],
    )


def listar_usuarios() -> list[UserSummaryItem]:
    """Lista todas las cuentas registradas con sus sesiones activas."""
    return [UserSummaryItem(**item) for item in repository.list_all_users()]


def actualizar_usuario(
    user_id: int,
    payload: UpdateUserRequest,
    actor: dict,
) -> UserProfile:
    """Modifica rol o estado activo de una cuenta con validación de reglas."""
    if payload.activo is False and actor["id"] == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No podés desactivar tu propia cuenta en sesión activa.",
        )

    updated = repository.update_user_role_or_status(
        user_id=user_id,
        rol=payload.rol,
        activo=payload.activo,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el usuario con ID {user_id}.",
        )

    if payload.activo is False:
        revoke_all_user_sessions(user_id)

    return UserProfile(**updated)
