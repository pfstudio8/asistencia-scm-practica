"""Endpoints HTTP del Vertical Slice de Autenticación Multiusuario."""

from fastapi import APIRouter, Depends, status

from backend.features.auth import service
from backend.features.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    UpdateUserRequest,
    UserProfile,
    UserSummaryItem,
)
from backend.shared.security import (
    ROLES_ADMINISTRACION,
    get_current_user,
    require_roles,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación y Multiusuario"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_endpoint(payload: RegisterRequest) -> AuthResponse:
    """Registra un nuevo usuario institucional y devuelve su token."""
    return service.registrar_usuario(payload)


@router.post("/login", response_model=AuthResponse)
def login_endpoint(payload: LoginRequest) -> AuthResponse:
    """Autentica las credenciales del usuario y genera una sesión activa."""
    return service.iniciar_sesion(payload)


@router.post("/logout", response_model=LogoutResponse)
def logout_endpoint(
    current_user: dict = Depends(get_current_user),
) -> LogoutResponse:
    """Cierra la sesión actual revocando su token Bearer."""
    return service.cerrar_sesion(current_user["token"])


@router.get("/me", response_model=UserProfile)
def me_endpoint(
    current_user: dict = Depends(get_current_user),
) -> UserProfile:
    """Devuelve el perfil del usuario autenticado mediante token Bearer."""
    return service.obtener_perfil_actual(current_user)


@router.get("/usuarios", response_model=list[UserSummaryItem])
def listar_usuarios_endpoint(
    _current_user: dict = Depends(get_current_user),
) -> list[UserSummaryItem]:
    """Lista las cuentas registradas en el sistema multiusuario."""
    return service.listar_usuarios()


@router.patch("/usuarios/{user_id}", response_model=UserProfile)
def actualizar_usuario_endpoint(
    user_id: int,
    payload: UpdateUserRequest,
    actor: dict = Depends(require_roles(*ROLES_ADMINISTRACION)),
) -> UserProfile:
    """Actualiza rol o estado de un usuario (requiere rol administrativo)."""
    return service.actualizar_usuario(
        user_id=user_id,
        payload=payload,
        actor=actor,
    )
