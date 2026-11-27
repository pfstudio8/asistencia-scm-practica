/**
 * Gestión de Autenticación Multiusuario (Login, Register, Logout, Token Bearer),
 * persistencia en localStorage ('username', 'sica_user_profile', 'sica_auth_token')
 * y animaciones de loaders (~0.7s).
 */

import { api, getStoredToken } from "./api.js";
import { notify, runSessionLoader } from "./motion-engine.js";

const USERNAME_STORAGE_KEY = "username";
const PROFILE_STORAGE_KEY = "sica_user_profile";
const TOKEN_STORAGE_KEY = "sica_auth_token";

export function getStoredUsername() {
  return localStorage.getItem(USERNAME_STORAGE_KEY);
}

export function getStoredProfile() {
  try {
    const raw = localStorage.getItem(PROFILE_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_e) {
    return null;
  }
}

function saveSession(usuario, accessToken) {
  localStorage.setItem(USERNAME_STORAGE_KEY, usuario.username);
  localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(usuario));
  if (accessToken) {
    localStorage.setItem(TOKEN_STORAGE_KEY, accessToken);
  }
}

function clearSession() {
  localStorage.removeItem(USERNAME_STORAGE_KEY);
  localStorage.removeItem(PROFILE_STORAGE_KEY);
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function renderWelcomeAndSessionUI() {
  const username = getStoredUsername() || "docente";
  const profile = getStoredProfile();
  const rol = profile?.rol || "Docente Institucional";
  const nombreCompleto = profile?.nombre_completo || username;

  const welcomeUsernameEl = document.getElementById("welcome-username");
  const welcomeSubtextEl = document.getElementById("welcome-subtext");
  const sidebarUsernameEl = document.getElementById("sidebar-username");
  const sidebarRoleEl = document.getElementById("sidebar-role");
  const sidebarAvatarEl = document.getElementById("sidebar-avatar");

  if (welcomeUsernameEl) welcomeUsernameEl.textContent = username;
  if (welcomeSubtextEl) {
    welcomeSubtextEl.textContent =
      `${nombreCompleto} (${rol}) · Sesión multiusuario activa autenticada con token Bearer.`;
  }
  if (sidebarUsernameEl) sidebarUsernameEl.textContent = username;
  if (sidebarRoleEl) sidebarRoleEl.textContent = rol;
  if (sidebarAvatarEl) {
    sidebarAvatarEl.textContent = username.slice(0, 2).toUpperCase();
  }
}

export function initAuthFlow({ onAuthenticated, onLoggedOut }) {
  const authScreen = document.getElementById("auth-screen");
  const appShell = document.getElementById("app-shell");
  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const btnLogout = document.getElementById("btn-logout");

  const switchAuthTab = (mode) => {
    const isLogin = mode === "login";
    tabLogin.classList.toggle("active", isLogin);
    tabLogin.setAttribute("aria-selected", String(isLogin));
    tabRegister.classList.toggle("active", !isLogin);
    tabRegister.setAttribute("aria-selected", String(!isLogin));
    loginForm.classList.toggle("hidden", !isLogin);
    registerForm.classList.toggle("hidden", isLogin);
  };

  tabLogin?.addEventListener("click", () => switchAuthTab("login"));
  tabRegister?.addEventListener("click", () => switchAuthTab("register"));

  // Botones rápidos de cuentas demo multiusuario
  document.querySelectorAll("[data-demo-user]").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchAuthTab("login");
      const user = btn.dataset.demoUser;
      const pass = btn.dataset.demoPass;
      document.getElementById("login-username").value = user;
      document.getElementById("login-password").value = pass;
      notify({
        type: "info",
        title: "Cuenta Demo Seleccionada",
        message: `Presioná 'Ingresar al Sistema' para entrar como ${user}.`,
        duration: 2600,
      });
    });
  });

  // LOGIN SUBMIT -> Token Bearer -> Loader ~0.7s -> Dashboard
  loginForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const usernameInput = document.getElementById("login-username").value.trim();
    const passwordInput = document.getElementById("login-password").value;

    try {
      const res = await api.login({
        username: usernameInput,
        password: passwordInput,
      });

      saveSession(res.usuario, res.access_token);

      await runSessionLoader({
        title: `¡Hola, ${res.usuario.username}! Iniciando sesión...`,
        subtitle: `Perfil ${res.usuario.rol} · Sincronizando panel multiusuario`,
        barColor: "#10B981",
        durationMs: 700,
      });

      authScreen.classList.add("hidden");
      appShell.classList.remove("hidden");
      renderWelcomeAndSessionUI();
      loginForm.reset();

      notify({
        type: "success",
        title: `¡Bienvenido/a, ${res.usuario.username}!`,
        message: `Sesión iniciada como ${res.usuario.rol}.`,
      });

      await onAuthenticated();
    } catch (error) {
      notify({
        type: "error",
        title: "Error de Autenticación",
        message: error.message,
      });
    }
  });

  // REGISTER SUBMIT -> Crea usuario + token -> Loader ~0.7s -> Dashboard
  registerForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
      username: document.getElementById("reg-username").value.trim(),
      rol: document.getElementById("reg-rol").value,
      nombre_completo: document.getElementById("reg-fullname").value.trim(),
      email: document.getElementById("reg-email").value.trim(),
      password: document.getElementById("reg-password").value,
    };

    try {
      const res = await api.register(payload);
      saveSession(res.usuario, res.access_token);

      await runSessionLoader({
        title: `Configurando cuenta de ${res.usuario.username}...`,
        subtitle: "Registrando perfil multiusuario e iniciando sesión",
        barColor: "#0284C7",
        durationMs: 700,
      });

      authScreen.classList.add("hidden");
      appShell.classList.remove("hidden");
      renderWelcomeAndSessionUI();
      registerForm.reset();
      switchAuthTab("login");

      notify({
        type: "success",
        title: `¡Cuenta creada! Bienvenido/a, ${res.usuario.username}`,
        message: "Tu usuario y sesión Bearer quedaron activos en la base institucional.",
      });

      await onAuthenticated();
    } catch (error) {
      notify({
        type: "error",
        title: "No se pudo crear la cuenta",
        message: error.message,
      });
    }
  });

  // LOGOUT -> Revoca token en backend -> Loader ~0.7s -> Limpia localStorage
  btnLogout?.addEventListener("click", async () => {
    const previousUser = getStoredUsername() || "usuario";
    if (getStoredToken()) {
      try {
        await api.logout();
      } catch (_err) {
        // Si el token ya expiró, continuamos cerrando localmente
      }
    }

    await runSessionLoader({
      title: "Cerrando sesión institucional...",
      subtitle: `Revocando token activo de ${previousUser}`,
      barColor: "#F59E0B",
      durationMs: 700,
    });

    clearSession();
    appShell.classList.add("hidden");
    authScreen.classList.remove("hidden");

    notify({
      type: "info",
      title: "Sesión Finalizada",
      message: `Hasta pronto, ${previousUser}. Se revocó tu sesión de forma segura.`,
    });

    if (onLoggedOut) onLoggedOut();
  });

  // Restauración automática validando el token multiusuario si existe
  const existingToken = getStoredToken();
  const existingUsername = getStoredUsername();
  if (existingToken) {
    api
      .me()
      .then((usuario) => {
        saveSession(usuario, existingToken);
        authScreen.classList.add("hidden");
        appShell.classList.remove("hidden");
        renderWelcomeAndSessionUI();
        onAuthenticated();
      })
      .catch(() => {
        clearSession();
      });
  } else if (existingUsername) {
    clearSession();
  }
}
