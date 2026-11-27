/**
 * Cliente HTTP para comunicarse con los Vertical Slices del Backend FastAPI.
 * Incluye soporte multiusuario con token Bearer en Authorization.
 */

const TOKEN_STORAGE_KEY = "sica_auth_token";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const response = await fetch(path, {
    ...options,
    headers,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch (_err) {
    payload = null;
  }

  if (!response.ok) {
    let errorMessage = "Ocurrió un error al procesar la solicitud.";
    if (payload) {
      if (typeof payload.detail === "string") {
        errorMessage = payload.detail;
      } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        const first = payload.detail[0];
        errorMessage = first.msg
          ? first.msg.replace(/^Value error,\s*/i, "")
          : JSON.stringify(first);
      }
    }
    throw new Error(errorMessage);
  }

  return payload;
}

function buildQuery(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, val]) => {
    if (val !== undefined && val !== null && String(val).trim() !== "") {
      params.set(key, String(val).trim());
    }
  });
  return params.toString() ? `?${params.toString()}` : "";
}

export const api = {
  // Slice 1: Autenticación y Multiusuario
  login: (credentials) =>
    request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials),
    }),

  register: (data) =>
    request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  logout: () =>
    request("/api/auth/logout", {
      method: "POST",
    }),

  me: () => request("/api/auth/me"),

  listarUsuarios: () => request("/api/auth/usuarios"),

  actualizarUsuario: (userId, payload) =>
    request(`/api/auth/usuarios/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Slice 2: Padrón de Alumnos
  listarAlumnos: (q = "") => request(`/api/alumnos${buildQuery({ q })}`),

  obtenerAlumno: (dni) => request(`/api/alumnos/${encodeURIComponent(dni)}`),

  guardarAlumno: (alumno) =>
    request("/api/alumnos", {
      method: "POST",
      body: JSON.stringify(alumno),
    }),

  // Slice 3: Padrón de Docentes
  listarDocentes: (q = "") => request(`/api/docentes${buildQuery({ q })}`),

  guardarDocente: (docente) =>
    request("/api/docentes", {
      method: "POST",
      body: JSON.stringify(docente),
    }),

  eliminarDocente: (docenteId) =>
    request(`/api/docentes/${docenteId}`, {
      method: "DELETE",
    }),

  // Slice 4: Cursos y Límite de Faltas por Curso
  listarCursos: (q = "") => request(`/api/cursos${buildQuery({ q })}`),

  crearCurso: (curso) =>
    request("/api/cursos", {
      method: "POST",
      body: JSON.stringify(curso),
    }),

  actualizarLimiteFaltasCurso: (cursoId, limiteFaltas) =>
    request(`/api/cursos/${cursoId}/limite-faltas`, {
      method: "PATCH",
      body: JSON.stringify({ limite_faltas: limiteFaltas }),
    }),

  eliminarCurso: (cursoId) =>
    request(`/api/cursos/${cursoId}`, {
      method: "DELETE",
    }),

  // Slice 5: Horarios de Cursada
  listarHorarios: (filters = {}) =>
    request(`/api/horarios${buildQuery(filters)}`),

  crearHorario: (horario) =>
    request("/api/horarios", {
      method: "POST",
      body: JSON.stringify(horario),
    }),

  eliminarHorario: (horarioId) =>
    request(`/api/horarios/${horarioId}`, {
      method: "DELETE",
    }),

  // Slice 6: Configuración de Límite de Faltas Global
  obtenerConfigFaltas: () => request("/api/configuracion/limite-faltas"),

  actualizarConfigFaltas: (payload) =>
    request("/api/configuracion/limite-faltas", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Slice 7: Registro de Asistencia por DNI
  registrarPresente: (payload) =>
    request("/api/asistencias/presente", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  marcarSalida: (payload) =>
    request("/api/asistencias/salida", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listarAsistencias: (filters = {}) =>
    request(`/api/asistencias${buildQuery(filters)}`),

  // Slice 8: Tardanzas, Ausencias y Justificaciones
  registrarTardanza: (payload) =>
    request("/api/asistencias/tardanza", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  registrarAusente: (payload) =>
    request("/api/asistencias/ausente", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  revisarJustificacion: (id, payload) =>
    request(`/api/asistencias/${id}/justificacion`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Slice 9: Informes por Alumno, Total Institucional y Dashboard
  obtenerDashboard: () => request("/api/informes/dashboard"),

  obtenerInformeAlumno: (dni) =>
    request(`/api/informes/alumno/${encodeURIComponent(dni)}`),

  obtenerInformeTotal: (filters = {}) =>
    request(`/api/informes/total${buildQuery(filters)}`),
};
