/**
 * Controlador Principal del Frontend SICA v4 (Multiusuario):
 * Dashboard, Registro por DNI, Gestión Académica (Alumnos, Docentes, Cursos,
 * Horarios, Límite de Faltas), Panel de Informes (Total y por Alumno) y Usuarios.
 */

import { api } from "./api.js";
import { getStoredProfile, getStoredUsername, initAuthFlow } from "./auth.js";
import { notify } from "./motion-engine.js";

const ROLES_ADMIN = ["Administrador", "Coordinador de Cátedra"];
const ROLES_CATALOGO = [
  "Administrador",
  "Coordinador de Cátedra",
  "Docente Titular",
  "Preceptor/a",
  "Auxiliar Docente",
  "Docente",
];

let cachedAlumnos = [];
let cachedDocentes = [];
let cachedCursos = [];
let cachedHorarios = [];
let cachedConfigFaltas = null;
let currentStudentReport = null;
let currentTotalReport = null;

/* ==========================================================================
   RELOJ INSTITUCIONAL EN TIEMPO REAL Y FECHA
   ========================================================================== */
function startInstitutionalClock() {
  const clockEl = document.getElementById("live-clock");
  const dateEl = document.getElementById("current-date-label");

  const update = () => {
    const now = new Date();
    if (clockEl) {
      clockEl.textContent = now.toLocaleTimeString("es-AR", { hour12: false });
    }
    if (dateEl) {
      const formattedDate = now.toLocaleDateString("es-AR", {
        weekday: "long",
        day: "2-digit",
        month: "long",
        year: "numeric",
      });
      dateEl.textContent = formattedDate.toUpperCase();
    }
  };
  update();
  setInterval(update, 1000);
}

/* ==========================================================================
   NAVEGACIÓN ENTRE VISTAS Y SUB-TABS
   ========================================================================== */
function switchView(viewName) {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("hidden", sec.id !== `view-${viewName}`);
  });
}

function switchReportSubtab(tabName) {
  document.querySelectorAll("[data-report-tab]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.reportTab === tabName);
  });
  document
    .getElementById("subview-report-total")
    ?.classList.toggle("hidden", tabName !== "total");
  document
    .getElementById("subview-report-alumno")
    ?.classList.toggle("hidden", tabName !== "alumno");
}

function switchAcadSubtab(tabName) {
  document.querySelectorAll("[data-acad-tab]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.acadTab === tabName);
  });
  ["alumnos", "docentes", "cursos", "horarios"].forEach((key) => {
    document
      .getElementById(`subview-acad-${key}`)
      ?.classList.toggle("hidden", key !== tabName);
  });
}

function initNavigation() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = btn.dataset.view;
      switchView(target);
      if (target === "dashboard") await refreshDashboard();
      if (target === "registro") await refreshFullAttendanceLog();
      if (target === "informe") {
        await Promise.all([refreshTotalReport(), refreshAlumnosDirectory()]);
      }
      if (target === "alumnos") await refreshAcademicCatalogs();
      if (target === "usuarios") await refreshUsuariosTable();
    });
  });

  document.querySelectorAll("[data-report-tab]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      switchReportSubtab(btn.dataset.reportTab);
      if (btn.dataset.reportTab === "total") await refreshTotalReport();
    });
  });

  document.querySelectorAll("[data-acad-tab]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      switchAcadSubtab(btn.dataset.acadTab);
      await refreshAcademicCatalogs();
    });
  });

  document.getElementById("btn-goto-registro")?.addEventListener("click", async () => {
    switchView("registro");
    await refreshFullAttendanceLog();
  });

  document.getElementById("btn-refresh-all")?.addEventListener("click", async () => {
    await refreshAllData();
    notify({
      type: "info",
      title: "Datos Sincronizados",
      message: "Se actualizaron métricas, catálogos y reportes desde FastAPI.",
      duration: 2400,
    });
  });
}

/* ==========================================================================
   HELPERS DE RENDERIZADO SEGURO Y BADGES SÓLIDOS
   ========================================================================== */
function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderEstadoBadge(estado, minutosRetraso = 0) {
  if (estado === "PRESENTE") {
    return `<span class="status-pill pill-present">✓ PRESENTE</span>`;
  }
  if (estado === "TARDANZA") {
    const extra = minutosRetraso > 0 ? ` (+${minutosRetraso}m)` : "";
    return `<span class="status-pill pill-late">⏱ TARDANZA${extra}</span>`;
  }
  return `<span class="status-pill pill-absent">✕ AUSENTE</span>`;
}

function renderJustificacionBadge(justEstado) {
  if (justEstado === "PENDIENTE") {
    return `<span class="status-pill pill-late">PENDIENTE</span>`;
  }
  if (justEstado === "JUSTIFICADA") {
    return `<span class="status-pill pill-present">JUSTIFICADA</span>`;
  }
  if (justEstado === "INJUSTIFICADA") {
    return `<span class="status-pill pill-absent">INJUSTIFICADA</span>`;
  }
  return `<span class="status-pill pill-neutral">N/A</span>`;
}

function renderCondicionPillHtml(condicion) {
  let cls = "pill-blue";
  if (condicion === "REGULAR") cls = "pill-present";
  else if (condicion === "EN RIESGO") cls = "pill-late";
  else if (condicion === "LIBRE") cls = "pill-absent";
  return `<span class="status-pill ${cls}">${escapeHtml(condicion)}</span>`;
}

function renderCondicionBadge(condicion, el) {
  if (!el) return;
  el.textContent = condicion;
  el.className = "status-pill";
  if (condicion === "REGULAR") el.classList.add("pill-present");
  else if (condicion === "EN RIESGO") el.classList.add("pill-late");
  else if (condicion === "LIBRE") el.classList.add("pill-absent");
  else el.classList.add("pill-blue");
}

function syncDynamicSelects() {
  const nombresCursos =
    cachedCursos.length > 0
      ? [...new Set(cachedCursos.map((c) => c.nombre))]
      : [
          "Programación III",
          "Gestión de Configuración (SCM)",
          "Bases de Datos II",
          "Arquitectura de Sistemas",
        ];

  document.querySelectorAll("[data-materia-select]").forEach((sel) => {
    const prev = sel.value;
    sel.innerHTML = nombresCursos
      .map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`)
      .join("");
    if (prev && nombresCursos.includes(prev)) sel.value = prev;
  });

  document.querySelectorAll("[data-materia-filter]").forEach((sel) => {
    const prev = sel.value;
    sel.innerHTML =
      `<option value="">Todas las materias</option>` +
      nombresCursos
        .map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`)
        .join("");
    if (prev && nombresCursos.includes(prev)) sel.value = prev;
  });

  // Selectores de docentes (Cursos y Horarios)
  const docOptions =
    `<option value="">Sin asignar</option>` +
    cachedDocentes
      .map(
        (d) =>
          `<option value="${d.id}">${escapeHtml(d.nombre_completo)} (${escapeHtml(d.especialidad)})</option>`
      )
      .join("");
  ["cur-docente", "hor-docente"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      const prev = el.value;
      el.innerHTML = docOptions;
      if (prev) el.value = prev;
    }
  });

  // Selector de cursos en Horarios
  const horCurso = document.getElementById("hor-curso");
  if (horCurso) {
    const prev = horCurso.value;
    horCurso.innerHTML = cachedCursos
      .map(
        (c) =>
          `<option value="${c.id}">[${escapeHtml(c.codigo)}] ${escapeHtml(c.nombre)} · ${escapeHtml(c.comision)}</option>`
      )
      .join("");
    if (prev) horCurso.value = prev;
  }

  // Filtro de comisiones/cursos en Informe Total
  const comisiones = [
    ...new Set([
      ...cachedAlumnos.map((a) => a.curso),
      ...cachedCursos.map((c) => c.comision),
    ]),
  ]
    .filter(Boolean)
    .sort();
  const totCursoSel = document.getElementById("tot-filter-curso");
  if (totCursoSel) {
    const prev = totCursoSel.value;
    totCursoSel.innerHTML =
      `<option value="">Todos los cursos</option>` +
      comisiones
        .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
        .join("");
    if (prev && comisiones.includes(prev)) totCursoSel.value = prev;
  }
}

/* ==========================================================================
   DASHBOARD GENERAL
   ========================================================================== */
async function refreshDashboard() {
  try {
    const data = await api.obtenerDashboard();

    document.getElementById("kpi-tasa").textContent = `${data.tasa_asistencia_global}%`;
    document.getElementById("kpi-total-registros").textContent = data.total_registros;
    document.getElementById("kpi-presentes").textContent = data.presentes;
    document.getElementById("kpi-tardanzas").textContent = data.tardanzas;
    document.getElementById("kpi-pendientes").textContent = data.justificaciones_pendientes;
    document.getElementById("kpi-ausentes").textContent = data.ausentes;
    document.getElementById("kpi-injustificadas").textContent = data.faltas_injustificadas;
    document.getElementById("kpi-total-alumnos").textContent = data.total_alumnos;
    document.getElementById("kpi-limite-superado").textContent = data.alumnos_limite_superado;
    document.getElementById("kpi-limite-tag").textContent = `Máx ${data.limite_faltas_default}`;
    document.getElementById("topbar-limit-badge").textContent =
      `Límite: ${data.limite_faltas_default} faltas`;
    document.getElementById("pending-badge-count").textContent =
      `${data.justificaciones_pendientes} pendientes`;

    renderMateriaBreakdown("materia-breakdown-list", data.por_materia);
    renderPendingJustifications(data.pendientes_revision);
    renderDashboardRecentTable(data.actividad_reciente);
  } catch (error) {
    notify({
      type: "error",
      title: "Error al cargar Dashboard",
      message: error.message,
    });
  }
}

function renderMateriaBreakdown(containerId, items) {
  const container = document.getElementById(containerId);
  if (!container) return;

  if (!items || items.length === 0) {
    container.innerHTML = `<div class="empty-state">Sin registros cargados para calcular cobertura.</div>`;
    return;
  }

  container.innerHTML = items
    .map((m) => {
      let barClass = "";
      if (m.porcentaje_asistencia < 60) barClass = "fill-red";
      else if (m.porcentaje_asistencia < 75) barClass = "fill-amber";

      return `
        <div class="materia-item">
          <div class="materia-row-top">
            <span>${escapeHtml(m.materia)}</span>
            <span class="mono-text">${m.porcentaje_asistencia}%</span>
          </div>
          <div class="materia-counts">
            <span>Total: <strong>${m.total}</strong></span>
            <span>Presentes: <strong>${m.presentes}</strong></span>
            <span>Tardanzas: <strong>${m.tardanzas}</strong></span>
            <span>Ausentes: <strong>${m.ausentes}</strong></span>
            <span>Límite: <strong>${m.limite_faltas}</strong></span>
          </div>
          <div class="solid-progress-track">
            <div class="solid-progress-fill ${barClass}" style="width: ${Math.min(100, m.porcentaje_asistencia)}%"></div>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderPendingJustifications(pendientes) {
  const container = document.getElementById("pending-list-container");
  if (!container) return;

  if (!pendientes || pendientes.length === 0) {
    container.innerHTML = `<div class="empty-state">No hay justificaciones pendientes de revisión.</div>`;
    return;
  }

  container.innerHTML = pendientes
    .map(
      (item) => `
      <div class="pending-item">
        <div>
          <strong>${escapeHtml(item.nombre_completo)}</strong>
          <span class="mono-text">(DNI ${escapeHtml(item.dni)})</span>
          &nbsp;·&nbsp;
          <span>${escapeHtml(item.materia)}</span>
          &nbsp;·&nbsp;
          <span class="mono-text">${escapeHtml(item.fecha)}</span>
          <div style="font-size:0.84rem; margin-top:3px;">
            ${renderEstadoBadge(item.estado, item.minutos_retraso)}
            &nbsp; Motivo: <em>${escapeHtml(item.observaciones || "Sin detalle")}</em>
          </div>
        </div>
        <div class="pending-actions">
          <button type="button" class="btn btn-success btn-sm" data-approve-id="${item.id}">
            ✓ Aprobar
          </button>
          <button type="button" class="btn btn-danger btn-sm" data-reject-id="${item.id}">
            ✕ Injustificada
          </button>
        </div>
      </div>
    `
    )
    .join("");

  container.querySelectorAll("[data-approve-id]").forEach((btn) => {
    btn.addEventListener("click", () =>
      handleJustificationDecision(Number(btn.dataset.approveId), "JUSTIFICADA")
    );
  });
  container.querySelectorAll("[data-reject-id]").forEach((btn) => {
    btn.addEventListener("click", () =>
      handleJustificationDecision(Number(btn.dataset.rejectId), "INJUSTIFICADA")
    );
  });
}

async function handleJustificationDecision(id, nuevoEstado) {
  try {
    const res = await api.revisarJustificacion(id, {
      justificacion_estado: nuevoEstado,
    });
    notify({
      type: nuevoEstado === "JUSTIFICADA" ? "success" : "error",
      title: "Justificación Actualizada",
      message: res.mensaje,
    });
    await refreshAllData();
  } catch (error) {
    notify({
      type: "error",
      title: "No se pudo actualizar",
      message: error.message,
    });
  }
}

function renderDashboardRecentTable(rows) {
  const tbody = document.getElementById("dashboard-recent-tbody");
  if (!tbody) return;

  if (!rows || rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;">Sin registros recientes.</td></tr>`;
    return;
  }

  tbody.innerHTML = rows
    .slice(0, 12)
    .map(
      (r) => `
      <tr>
        <td class="mono-text">#${r.id}</td>
        <td class="mono-text"><strong>${escapeHtml(r.dni)}</strong></td>
        <td>${escapeHtml(r.nombre_completo)}</td>
        <td>${escapeHtml(r.materia)}</td>
        <td class="mono-text">${escapeHtml(r.fecha)}</td>
        <td class="mono-text">${escapeHtml(r.hora_entrada || "—")}</td>
        <td class="mono-text">${escapeHtml(r.hora_salida || "En curso")}</td>
        <td>${renderEstadoBadge(r.estado, r.minutos_retraso)}</td>
        <td>${renderJustificacionBadge(r.justificacion_estado)}</td>
        <td class="mono-text">${escapeHtml(r.registrado_por)}</td>
        <td>
          <button type="button" class="btn btn-outline-navy btn-sm" data-open-report="${escapeHtml(r.dni)}">
            Informe
          </button>
        </td>
      </tr>
    `
    )
    .join("");

  tbody.querySelectorAll("[data-open-report]").forEach((btn) => {
    btn.addEventListener("click", () => openStudentReportByDni(btn.dataset.openReport));
  });
}

/* ==========================================================================
   TERMINAL RÁPIDA Y FORMULARIOS OPERATIVOS POR DNI
   ========================================================================== */
function notifyIncidenciaResult(res, defaultType, defaultTitle) {
  const control = res.control_faltas;
  if (control?.supero_limite_faltas) {
    notify({
      type: "error",
      title: "Límite de Faltas Superado",
      message: res.mensaje,
      duration: 6000,
    });
  } else if (control?.en_alerta_faltas) {
    notify({
      type: "warning",
      title: "Alerta de Límite de Faltas",
      message: res.mensaje,
      duration: 5000,
    });
  } else {
    notify({
      type: defaultType,
      title: defaultTitle,
      message: res.mensaje,
    });
  }
}

function initQuickTerminalAndForms() {
  const quickDniInput = document.getElementById("quick-dni");
  const quickPreview = document.getElementById("quick-student-preview");

  quickDniInput?.addEventListener("input", () => {
    const clean = quickDniInput.value.trim();
    if (clean.length < 7) {
      quickPreview.textContent = "Ingresá un DNI de 7 a 10 dígitos numéricos.";
      quickPreview.classList.remove("found");
      return;
    }
    const found = cachedAlumnos.find((a) => a.dni === clean);
    if (found) {
      quickPreview.textContent = `✓ Alumno identificado: ${found.nombre_completo} (${found.legajo} · ${found.curso})`;
      quickPreview.classList.add("found");
    } else {
      quickPreview.textContent = `DNI válido (${clean}): no figura en padrón, se dará de alta automáticamente.`;
      quickPreview.classList.remove("found");
    }
  });

  const getQuickValues = () => ({
    dni: document.getElementById("quick-dni").value.trim(),
    materia: document.getElementById("quick-materia").value,
    observaciones: document.getElementById("quick-obs").value.trim(),
    registrado_por: getStoredUsername() || "Docente",
  });

  document.getElementById("btn-quick-entrada")?.addEventListener("click", async () => {
    const vals = getQuickValues();
    try {
      const res = await api.registrarPresente({
        dni: vals.dni,
        materia: vals.materia,
        observaciones: vals.observaciones || "Ingreso puntual registrado por DNI",
        registrado_por: vals.registrado_por,
      });
      notify({ type: "success", title: "Entrada Presente Confirmada", message: res.mensaje });
      document.getElementById("quick-obs").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "DNI o Registro Inválido", message: error.message });
    }
  });

  document.getElementById("btn-quick-salida")?.addEventListener("click", async () => {
    const vals = getQuickValues();
    try {
      const res = await api.marcarSalida({
        dni: vals.dni,
        observaciones: vals.observaciones || undefined,
      });
      notify({ type: "info", title: "Horario de Salida Registrado", message: res.mensaje });
      document.getElementById("quick-obs").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "No se pudo marcar salida", message: error.message });
    }
  });

  document.getElementById("btn-quick-tardanza")?.addEventListener("click", async () => {
    const vals = getQuickValues();
    try {
      const res = await api.registrarTardanza({
        dni: vals.dni,
        materia: vals.materia,
        minutos_retraso: 15,
        justificacion_estado: "PENDIENTE",
        observaciones: vals.observaciones || "Llegada tarde registrada desde terminal rápida",
        registrado_por: vals.registrado_por,
      });
      notifyIncidenciaResult(res, "warning", "Tardanza Registrada");
      document.getElementById("quick-obs").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "Error al registrar tardanza", message: error.message });
    }
  });

  document.getElementById("btn-quick-ausente")?.addEventListener("click", async () => {
    const vals = getQuickValues();
    try {
      const res = await api.registrarAusente({
        dni: vals.dni,
        materia: vals.materia,
        justificacion_estado: "INJUSTIFICADA",
        observaciones: vals.observaciones || "Ausencia sin aviso registrada por DNI",
        registrado_por: vals.registrado_por,
      });
      notifyIncidenciaResult(res, "error", "Ausencia Registrada en Acta");
      document.getElementById("quick-obs").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "Error al registrar ausencia", message: error.message });
    }
  });

  document.getElementById("form-presente-dni")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api.registrarPresente({
        dni: document.getElementById("pres-dni").value.trim(),
        materia: document.getElementById("pres-materia").value,
        nombre_alumno: document.getElementById("pres-nombre").value.trim() || null,
        observaciones: document.getElementById("pres-obs").value.trim() || "Ingreso en término",
        registrado_por: getStoredUsername() || "Docente",
      });
      notify({ type: "success", title: "Presente Registrado", message: res.mensaje });
      document.getElementById("pres-dni").value = "";
      document.getElementById("pres-nombre").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "Error en Marcación", message: error.message });
    }
  });

  document.getElementById("btn-form-salida")?.addEventListener("click", async () => {
    const dni = document.getElementById("pres-dni").value.trim();
    const obs = document.getElementById("pres-obs").value.trim();
    try {
      const res = await api.marcarSalida({
        dni,
        observaciones: obs !== "Ingreso registrado en término" ? obs : undefined,
      });
      notify({ type: "info", title: "Salida Confirmada", message: res.mensaje });
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "No se pudo marcar salida", message: error.message });
    }
  });

  const incTipoSelect = document.getElementById("inc-tipo");
  const groupMinutos = document.getElementById("group-minutos-retraso");
  const btnSubmitInc = document.getElementById("btn-submit-incidencia");
  const incJustSelect = document.getElementById("inc-justificacion");

  incTipoSelect?.addEventListener("change", () => {
    const isAusente = incTipoSelect.value === "AUSENTE";
    groupMinutos.classList.toggle("hidden", isAusente);
    if (isAusente) {
      btnSubmitInc.textContent = "Registrar Ausencia en Actas";
      btnSubmitInc.className = "btn btn-danger btn-block";
      incJustSelect.value = "INJUSTIFICADA";
    } else {
      btnSubmitInc.textContent = "Registrar Tardanza en Actas";
      btnSubmitInc.className = "btn btn-amber btn-block";
      incJustSelect.value = "PENDIENTE";
    }
  });

  document.getElementById("form-incidencia-dni")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const tipo = incTipoSelect.value;
    const dni = document.getElementById("inc-dni").value.trim();
    const materia = document.getElementById("inc-materia").value;
    const justificacion_estado = incJustSelect.value;
    const nombre_alumno = document.getElementById("inc-nombre").value.trim() || null;
    const observaciones = document.getElementById("inc-obs").value.trim();
    const registrado_por = getStoredUsername() || "Docente";

    try {
      if (tipo === "TARDANZA") {
        const minutos_retraso = Number(document.getElementById("inc-minutos").value) || 15;
        const res = await api.registrarTardanza({
          dni,
          materia,
          minutos_retraso,
          justificacion_estado,
          nombre_alumno,
          observaciones,
          registrado_por,
        });
        notifyIncidenciaResult(res, "warning", "Tardanza Asentada");
      } else {
        const res = await api.registrarAusente({
          dni,
          materia,
          justificacion_estado,
          nombre_alumno,
          observaciones,
          registrado_por,
        });
        notifyIncidenciaResult(res, "error", "Ausencia Asentada");
      }
      document.getElementById("inc-dni").value = "";
      document.getElementById("inc-nombre").value = "";
      document.getElementById("inc-obs").value = "";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "No se pudo registrar incidencia", message: error.message });
    }
  });

  document.getElementById("btn-apply-filters")?.addEventListener("click", refreshFullAttendanceLog);
}

async function refreshFullAttendanceLog() {
  const tbody = document.getElementById("full-log-tbody");
  if (!tbody) return;

  const filters = {
    dni: document.getElementById("filter-dni")?.value || "",
    estado: document.getElementById("filter-estado")?.value || "",
    materia: document.getElementById("filter-materia")?.value || "",
  };

  try {
    const list = await api.listarAsistencias(filters);
    if (list.length === 0) {
      tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;">No se encontraron asistencias.</td></tr>`;
      return;
    }

    tbody.innerHTML = list
      .map((r) => {
        const canMarkExit =
          (r.estado === "PRESENTE" || r.estado === "TARDANZA") && !r.hora_salida;
        return `
          <tr>
            <td class="mono-text">#${r.id}</td>
            <td class="mono-text"><strong>${escapeHtml(r.dni)}</strong></td>
            <td>${escapeHtml(r.nombre_completo)}</td>
            <td>${escapeHtml(r.materia)}</td>
            <td class="mono-text">${escapeHtml(r.fecha)}</td>
            <td class="mono-text">${escapeHtml(r.hora_entrada || "—")}</td>
            <td class="mono-text">${escapeHtml(r.hora_salida || "—")}</td>
            <td>${renderEstadoBadge(r.estado, r.minutos_retraso)}</td>
            <td>${renderJustificacionBadge(r.justificacion_estado)}</td>
            <td class="mono-text">${escapeHtml(r.registrado_por)}</td>
            <td>
              <div style="display:flex; gap:6px;">
                ${
                  canMarkExit
                    ? `<button type="button" class="btn btn-sky btn-sm" data-exit-dni="${escapeHtml(r.dni)}" data-exit-id="${r.id}" data-exit-fecha="${escapeHtml(r.fecha)}">⇥ Salida</button>`
                    : ""
                }
                <button type="button" class="btn btn-outline-navy btn-sm" data-open-report="${escapeHtml(r.dni)}">Informe</button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("[data-exit-dni]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api.marcarSalida({
            dni: btn.dataset.exitDni,
            asistencia_id: Number(btn.dataset.exitId),
            fecha: btn.dataset.exitFecha,
          });
          notify({ type: "info", title: "Salida Marcada", message: res.mensaje });
          await refreshAllData();
        } catch (error) {
          notify({ type: "error", title: "Error al marcar salida", message: error.message });
        }
      });
    });

    tbody.querySelectorAll("[data-open-report]").forEach((btn) => {
      btn.addEventListener("click", () => openStudentReportByDni(btn.dataset.openReport));
    });
  } catch (error) {
    notify({ type: "error", title: "Error al consultar planilla", message: error.message });
  }
}

/* ==========================================================================
   PANEL DE INFORMES: INFORME TOTAL Y POR ALUMNO
   ========================================================================== */
async function refreshTotalReport() {
  try {
    const filters = {
      curso: document.getElementById("tot-filter-curso")?.value || "",
      materia: document.getElementById("tot-filter-materia")?.value || "",
      condicion: document.getElementById("tot-filter-condicion")?.value || "",
      fecha_desde: document.getElementById("tot-filter-desde")?.value || "",
      fecha_hasta: document.getElementById("tot-filter-hasta")?.value || "",
    };
    const data = await api.obtenerInformeTotal(filters);
    currentTotalReport = data;

    const g = data.resumen_global;
    document.getElementById("tot-tasa").textContent = `${g.tasa_asistencia_global}%`;
    document.getElementById("tot-registros").textContent = g.total_registros;
    document.getElementById("tot-regulares").textContent = g.alumnos_regulares;
    document.getElementById("tot-riesgo").textContent = g.alumnos_en_riesgo;
    document.getElementById("tot-libres").textContent = g.alumnos_libres;
    document.getElementById("tot-superaron").textContent = g.alumnos_limite_superado;
    document.getElementById("tot-limite-val").textContent = data.limite_faltas_vigente;

    // Cursos breakdown
    const curList = document.getElementById("tot-cursos-list");
    if (curList) {
      if (!data.por_curso.length) {
        curList.innerHTML = `<div class="empty-state">Sin datos de cursos para estos filtros.</div>`;
      } else {
        curList.innerHTML = data.por_curso
          .map((c) => {
            let barClass = "";
            if (c.porcentaje_asistencia < 60) barClass = "fill-red";
            else if (c.porcentaje_asistencia < 75) barClass = "fill-amber";
            return `
              <div class="materia-item">
                <div class="materia-row-top">
                  <span>${escapeHtml(c.curso)}</span>
                  <span class="mono-text">${c.porcentaje_asistencia}%</span>
                </div>
                <div class="materia-counts">
                  <span>Alumnos: <strong>${c.total_alumnos}</strong></span>
                  <span>Pres: <strong>${c.presentes}</strong></span>
                  <span>Tard: <strong>${c.tardanzas}</strong></span>
                  <span>Aus: <strong>${c.ausentes}</strong></span>
                  <span>En límite: <strong>${c.alumnos_limite_superado}</strong></span>
                </div>
                <div class="solid-progress-track">
                  <div class="solid-progress-fill ${barClass}" style="width: ${Math.min(100, c.porcentaje_asistencia)}%"></div>
                </div>
              </div>
            `;
          })
          .join("");
      }
    }

    renderMateriaBreakdown("tot-materias-list", data.por_materia);

    const tbody = document.getElementById("tot-alumnos-tbody");
    if (tbody) {
      if (!data.por_alumno.length) {
        tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;">No hay alumnos que coincidan con el filtro aplicado.</td></tr>`;
      } else {
        tbody.innerHTML = data.por_alumno
          .map(
            (a) => `
            <tr>
              <td class="mono-text"><strong>${escapeHtml(a.dni)}</strong></td>
              <td>${escapeHtml(a.nombre_completo)}</td>
              <td>${escapeHtml(a.curso)}</td>
              <td class="mono-text">${a.total_registros}</td>
              <td class="mono-text">${a.presentes}</td>
              <td class="mono-text">${a.tardanzas}</td>
              <td class="mono-text">${a.ausentes}</td>
              <td class="mono-text">
                <strong>${a.faltas_acumuladas} / ${a.limite_faltas}</strong>
                ${a.supero_limite_faltas ? `<span class="status-pill pill-absent" style="margin-left:6px;">EXCEDIDO</span>` : ""}
              </td>
              <td class="mono-text"><strong>${a.porcentaje_asistencia}%</strong></td>
              <td>${renderCondicionPillHtml(a.condicion_academica)}</td>
              <td>
                <button type="button" class="btn btn-outline-navy btn-sm" data-open-report="${escapeHtml(a.dni)}">
                  Ver Detalle
                </button>
              </td>
            </tr>
          `
          )
          .join("");

        tbody.querySelectorAll("[data-open-report]").forEach((btn) => {
          btn.addEventListener("click", () => openStudentReportByDni(btn.dataset.openReport));
        });
      }
    }
  } catch (error) {
    notify({ type: "error", title: "Error en Informe Total", message: error.message });
  }
}

function downloadCsv(filename, lines) {
  const csvContent = "\uFEFF" + lines.map((row) => row.join(",")).join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function exportTotalReportCsv() {
  if (!currentTotalReport) return;
  const { resumen_global, limite_faltas_vigente, por_alumno } = currentTotalReport;
  const lines = [
    ["Informe Total Institucional SICA"],
    ["Tasa Global", `${resumen_global.tasa_asistencia_global}%`],
    ["Limite de Faltas Vigente", String(limite_faltas_vigente)],
    ["Regulares", String(resumen_global.alumnos_regulares)],
    ["En Riesgo", String(resumen_global.alumnos_en_riesgo)],
    ["Libres", String(resumen_global.alumnos_libres)],
    [],
    [
      "DNI",
      "Alumno",
      "Legajo",
      "Curso",
      "Registros",
      "Presentes",
      "Tardanzas",
      "Ausentes",
      "Faltas Acumuladas",
      "Limite Faltas",
      "Porcentaje Asistencia",
      "Condicion",
    ],
    ...por_alumno.map((a) => [
      a.dni,
      a.nombre_completo.replace(/,/g, " "),
      a.legajo,
      a.curso.replace(/,/g, " "),
      String(a.total_registros),
      String(a.presentes),
      String(a.tardanzas),
      String(a.ausentes),
      String(a.faltas_acumuladas),
      String(a.limite_faltas),
      `${a.porcentaje_asistencia}%`,
      a.condicion_academica,
    ]),
  ];
  downloadCsv("informe_asistencia_total.csv", lines);
  notify({
    type: "success",
    title: "CSV Total Descargado",
    message: "Se exportó informe_asistencia_total.csv correctamente.",
  });
}

async function openStudentReportByDni(dni) {
  switchView("informe");
  switchReportSubtab("alumno");
  const input = document.getElementById("report-dni-input");
  if (input) input.value = dni;
  await fetchAndRenderStudentReport(dni);
}

async function fetchAndRenderStudentReport(dni) {
  const container = document.getElementById("report-result-container");
  const exportBtn = document.getElementById("btn-export-report-csv");

  try {
    const report = await api.obtenerInformeAlumno(dni);
    currentStudentReport = report;

    const { alumno, metricas, desglose_por_materia, historial } = report;
    const initials = `${alumno.nombre[0] || ""}${alumno.apellido[0] || ""}`.toUpperCase();

    document.getElementById("rep-initials").textContent = initials || "AL";
    document.getElementById("rep-nombre").textContent = alumno.nombre_completo;
    document.getElementById("rep-dni").textContent = alumno.dni;
    document.getElementById("rep-legajo").textContent = alumno.legajo;
    document.getElementById("rep-curso").textContent = alumno.curso;
    document.getElementById("rep-email").textContent = alumno.email || "Sin correo";
    document.getElementById("rep-pct").textContent = `${metricas.porcentaje_asistencia}%`;
    document.getElementById("rep-faltas-summary").textContent =
      `Faltas: ${metricas.faltas_acumuladas} / ${metricas.limite_faltas}`;

    renderCondicionBadge(
      metricas.condicion_academica,
      document.getElementById("rep-condicion-badge")
    );

    const banner = document.getElementById("rep-limit-banner");
    const limitText = document.getElementById("rep-limit-text");
    const limitRatio = document.getElementById("rep-limit-ratio");
    if (banner && limitText && limitRatio) {
      banner.className = "limit-alert-banner";
      limitRatio.textContent = `${metricas.faltas_acumuladas} / ${metricas.limite_faltas} faltas`;
      if (metricas.supero_limite_faltas) {
        banner.classList.add("limit-alert-danger");
        limitText.textContent =
          "LÍMITE DE FALTAS SUPERADO: el alumno quedó en condición LIBRE reglamentaria.";
      } else if (metricas.faltas_acumuladas >= metricas.limite_faltas * 0.8) {
        banner.classList.add("limit-alert-warn");
        limitText.textContent =
          `ALERTA: el alumno está próximo al límite de faltas (restan ${metricas.faltas_restantes}).`;
      } else {
        banner.classList.add("limit-alert-ok");
        limitText.textContent =
          `Situación controlada: restan ${metricas.faltas_restantes} faltas disponibles.`;
      }
    }

    document.getElementById("rep-total").textContent = metricas.total_registros;
    document.getElementById("rep-salidas").textContent = metricas.salidas_registradas;
    document.getElementById("rep-presentes").textContent = metricas.presentes;
    document.getElementById("rep-tardanzas").textContent = metricas.tardanzas;
    document.getElementById("rep-pendientes").textContent = metricas.justificaciones_pendientes;
    document.getElementById("rep-ausentes").textContent = metricas.faltas_acumuladas;
    document.getElementById("rep-injustificadas").textContent = metricas.faltas_injustificadas;
    document.getElementById("rep-restantes").textContent = metricas.faltas_restantes;

    renderMateriaBreakdown("rep-materias-list", desglose_por_materia);

    const tbody = document.getElementById("rep-historial-tbody");
    if (historial.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;">El alumno aún no registra asistencias.</td></tr>`;
    } else {
      tbody.innerHTML = historial
        .map(
          (h) => `
          <tr>
            <td class="mono-text">${escapeHtml(h.fecha)}</td>
            <td><strong>${escapeHtml(h.materia)}</strong></td>
            <td class="mono-text">${escapeHtml(h.hora_entrada || "—")}</td>
            <td class="mono-text">${escapeHtml(h.hora_salida || "—")}</td>
            <td>${renderEstadoBadge(h.estado, h.minutos_retraso)}</td>
            <td class="mono-text">${h.minutos_retraso > 0 ? `${h.minutos_retraso} min` : "0 min"}</td>
            <td>${renderJustificacionBadge(h.justificacion_estado)}</td>
            <td>${escapeHtml(h.observaciones)}</td>
          </tr>
        `
        )
        .join("");
    }

    container.classList.remove("hidden");
    exportBtn.classList.remove("hidden");
  } catch (error) {
    container.classList.add("hidden");
    exportBtn.classList.add("hidden");
    notify({ type: "error", title: "No se pudo emitir el informe", message: error.message });
  }
}

function exportCurrentReportCsv() {
  if (!currentStudentReport) return;
  const { alumno, metricas, historial } = currentStudentReport;
  const lines = [
    ["Alumno", alumno.nombre_completo],
    ["DNI", alumno.dni],
    ["Legajo", alumno.legajo],
    ["Condicion Academica", metricas.condicion_academica],
    ["Porcentaje Asistencia", `${metricas.porcentaje_asistencia}%`],
    ["Faltas Acumuladas", `${metricas.faltas_acumuladas} / ${metricas.limite_faltas}`],
    [],
    ["Fecha", "Materia", "Entrada", "Salida", "Estado", "Minutos Retraso", "Justificacion", "Observaciones"],
    ...historial.map((h) => [
      h.fecha,
      h.materia,
      h.hora_entrada || "",
      h.hora_salida || "",
      h.estado,
      String(h.minutos_retraso),
      h.justificacion_estado,
      (h.observaciones || "").replace(/,/g, ";"),
    ]),
  ];
  downloadCsv(`informe_asistencia_${alumno.dni}.csv`, lines);
  notify({
    type: "success",
    title: "CSV Descargado",
    message: `Se exportó informe_asistencia_${alumno.dni}.csv correctamente.`,
  });
}

function initReportView() {
  document.getElementById("form-search-informe")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const dni = document.getElementById("report-dni-input").value.trim();
    await fetchAndRenderStudentReport(dni);
  });

  document.getElementById("btn-export-report-csv")?.addEventListener("click", exportCurrentReportCsv);
  document.getElementById("btn-export-total-csv")?.addEventListener("click", exportTotalReportCsv);

  document.getElementById("form-filter-total")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    await refreshTotalReport();
  });

  document.getElementById("btn-reset-total-filters")?.addEventListener("click", async () => {
    document.getElementById("form-filter-total")?.reset();
    await refreshTotalReport();
  });
}

/* ==========================================================================
   GESTIÓN ACADÉMICA: ALUMNOS, DOCENTES, CURSOS, HORARIOS Y LÍMITE DE FALTAS
   ========================================================================== */
async function refreshAlumnosDirectory() {
  try {
    cachedAlumnos = await api.listarAlumnos();

    const chipsContainer = document.getElementById("student-quick-chips");
    if (chipsContainer) {
      chipsContainer.innerHTML = cachedAlumnos
        .map(
          (a) => `
          <button type="button" class="student-chip" data-chip-dni="${escapeHtml(a.dni)}">
            ${escapeHtml(a.nombre_completo)} · <span class="mono-text">${escapeHtml(a.dni)}</span>
          </button>
        `
        )
        .join("");

      chipsContainer.querySelectorAll("[data-chip-dni]").forEach((chip) => {
        chip.addEventListener("click", () => openStudentReportByDni(chip.dataset.chipDni));
      });
    }

    const tbody = document.getElementById("alumnos-tbody");
    if (tbody) {
      tbody.innerHTML = cachedAlumnos
        .map(
          (a) => `
          <tr>
            <td class="mono-text"><strong>${escapeHtml(a.dni)}</strong></td>
            <td>${escapeHtml(a.nombre_completo)}</td>
            <td class="mono-text">${escapeHtml(a.legajo)}</td>
            <td>${escapeHtml(a.curso)}</td>
            <td>
              <div style="display:flex; gap:6px;">
                <button type="button" class="btn btn-primary btn-sm" data-quick-pres="${escapeHtml(a.dni)}">
                  ✓ Presente
                </button>
                <button type="button" class="btn btn-outline-navy btn-sm" data-open-report="${escapeHtml(a.dni)}">
                  Informe
                </button>
              </div>
            </td>
          </tr>
        `
        )
        .join("");

      tbody.querySelectorAll("[data-quick-pres]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const materia = cachedCursos[0]?.nombre || "Programación III";
            const res = await api.registrarPresente({
              dni: btn.dataset.quickPres,
              materia,
              observaciones: "Presente registrado desde padrón",
              registrado_por: getStoredUsername() || "Docente",
            });
            notify({ type: "success", title: "Presente Registrado", message: res.mensaje });
            await refreshAllData();
          } catch (error) {
            notify({ type: "error", title: "Error", message: error.message });
          }
        });
      });

      tbody.querySelectorAll("[data-open-report]").forEach((btn) => {
        btn.addEventListener("click", () => openStudentReportByDni(btn.dataset.openReport));
      });
    }
  } catch (error) {
    notify({ type: "error", title: "Error al cargar alumnos", message: error.message });
  }
}

async function refreshAcademicCatalogs() {
  try {
    const [docentes, cursos, horarios, cfgFaltas] = await Promise.all([
      api.listarDocentes(),
      api.listarCursos(),
      api.listarHorarios(),
      api.obtenerConfigFaltas(),
    ]);
    cachedDocentes = docentes;
    cachedCursos = cursos;
    cachedHorarios = horarios;
    cachedConfigFaltas = cfgFaltas;

    syncDynamicSelects();

    // Config faltas form
    if (cfgFaltas) {
      const limEl = document.getElementById("cfg-limite");
      const tardEl = document.getElementById("cfg-tardanza");
      const umbEl = document.getElementById("cfg-umbral");
      if (limEl) limEl.value = cfgFaltas.limite_faltas_default;
      if (tardEl) tardEl.value = cfgFaltas.equivalencia_tardanza;
      if (umbEl) umbEl.value = cfgFaltas.umbral_alerta_porcentaje;
    }

    // Tabla Docentes
    const docTbody = document.getElementById("docentes-tbody");
    if (docTbody) {
      docTbody.innerHTML =
        docentes.length === 0
          ? `<tr><td colspan="5" style="text-align:center;">Sin docentes cargados.</td></tr>`
          : docentes
              .map(
                (d) => `
                <tr>
                  <td class="mono-text"><strong>${escapeHtml(d.dni)}</strong></td>
                  <td>${escapeHtml(d.nombre_completo)}</td>
                  <td class="mono-text">${escapeHtml(d.legajo)}</td>
                  <td>${escapeHtml(d.especialidad)}</td>
                  <td>
                    <button type="button" class="btn btn-danger btn-sm" data-del-docente="${d.id}">
                      Eliminar
                    </button>
                  </td>
                </tr>
              `
              )
              .join("");

      docTbody.querySelectorAll("[data-del-docente]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const res = await api.eliminarDocente(Number(btn.dataset.delDocente));
            notify({ type: "info", title: "Docente Eliminado", message: res.mensaje });
            await refreshAcademicCatalogs();
          } catch (error) {
            notify({ type: "error", title: "Error", message: error.message });
          }
        });
      });
    }

    // Tabla Cursos
    const curTbody = document.getElementById("cursos-tbody");
    if (curTbody) {
      curTbody.innerHTML =
        cursos.length === 0
          ? `<tr><td colspan="8" style="text-align:center;">Sin cursos cargados.</td></tr>`
          : cursos
              .map(
                (c) => `
                <tr>
                  <td class="mono-text"><strong>${escapeHtml(c.codigo)}</strong></td>
                  <td><strong>${escapeHtml(c.nombre)}</strong></td>
                  <td>${escapeHtml(c.comision)}</td>
                  <td>${escapeHtml(c.docente_nombre || "Sin asignar")}</td>
                  <td class="mono-text"><span class="status-pill pill-absent">${c.limite_faltas} faltas</span></td>
                  <td class="mono-text">${c.cupo_maximo}</td>
                  <td class="mono-text">${c.total_horarios}</td>
                  <td>
                    <button type="button" class="btn btn-danger btn-sm" data-del-curso="${c.id}">
                      Eliminar
                    </button>
                  </td>
                </tr>
              `
              )
              .join("");

      curTbody.querySelectorAll("[data-del-curso]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const res = await api.eliminarCurso(Number(btn.dataset.delCurso));
            notify({ type: "info", title: "Curso Eliminado", message: res.mensaje });
            await refreshAcademicCatalogs();
          } catch (error) {
            notify({ type: "error", title: "Error", message: error.message });
          }
        });
      });
    }

    // Tabla Horarios
    const horTbody = document.getElementById("horarios-tbody");
    if (horTbody) {
      horTbody.innerHTML =
        horarios.length === 0
          ? `<tr><td colspan="6" style="text-align:center;">Sin horarios cargados.</td></tr>`
          : horarios
              .map(
                (h) => `
                <tr>
                  <td><strong>${escapeHtml(h.dia_semana)}</strong></td>
                  <td class="mono-text">${escapeHtml(h.hora_inicio)} - ${escapeHtml(h.hora_fin)}</td>
                  <td>
                    <strong>${escapeHtml(h.curso_nombre)}</strong>
                    <small style="display:block;">${escapeHtml(h.curso_codigo)} · ${escapeHtml(h.comision)}</small>
                  </td>
                  <td>${escapeHtml(h.docente_nombre || "Sin asignar")}</td>
                  <td><span class="status-pill pill-neutral">${escapeHtml(h.aula)}</span></td>
                  <td>
                    <button type="button" class="btn btn-danger btn-sm" data-del-horario="${h.id}">
                      Quitar
                    </button>
                  </td>
                </tr>
              `
              )
              .join("");

      horTbody.querySelectorAll("[data-del-horario]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const res = await api.eliminarHorario(Number(btn.dataset.delHorario));
            notify({ type: "info", title: "Horario Eliminado", message: res.mensaje });
            await refreshAcademicCatalogs();
          } catch (error) {
            notify({ type: "error", title: "Error", message: error.message });
          }
        });
      });
    }
  } catch (error) {
    notify({ type: "error", title: "Error al cargar catálogos", message: error.message });
  }
}

function initAcademicForms() {
  // Alumnos
  document.getElementById("form-nuevo-alumno")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const saved = await api.guardarAlumno({
        dni: document.getElementById("alu-dni").value.trim(),
        legajo: document.getElementById("alu-legajo").value.trim() || null,
        nombre: document.getElementById("alu-nombre").value.trim(),
        apellido: document.getElementById("alu-apellido").value.trim(),
        curso: document.getElementById("alu-curso").value.trim(),
        email: document.getElementById("alu-email").value.trim(),
      });
      notify({
        type: "success",
        title: "Alumno Guardado",
        message: `${saved.nombre_completo} (DNI ${saved.dni}) actualizado en el padrón.`,
      });
      e.target.reset();
      document.getElementById("alu-curso").value = "3° Año - Comisión A";
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "Datos de Alumno Inválidos", message: error.message });
    }
  });

  // Docentes
  document.getElementById("form-nuevo-docente")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const saved = await api.guardarDocente({
        dni: document.getElementById("doc-dni").value.trim(),
        legajo: document.getElementById("doc-legajo").value.trim() || null,
        nombre: document.getElementById("doc-nombre").value.trim(),
        apellido: document.getElementById("doc-apellido").value.trim(),
        especialidad: document.getElementById("doc-especialidad").value.trim(),
        email: document.getElementById("doc-email").value.trim(),
      });
      notify({
        type: "success",
        title: "Docente Guardado",
        message: `${saved.nombre_completo} (${saved.especialidad}) registrado correctamente.`,
      });
      e.target.reset();
      document.getElementById("doc-especialidad").value = "Ingeniería de Software";
      await refreshAcademicCatalogs();
    } catch (error) {
      notify({ type: "error", title: "Error al guardar docente", message: error.message });
    }
  });

  // Cursos
  document.getElementById("form-nuevo-curso")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const docVal = document.getElementById("cur-docente").value;
    try {
      const saved = await api.crearCurso({
        codigo: document.getElementById("cur-codigo").value.trim(),
        nombre: document.getElementById("cur-nombre").value.trim(),
        comision: document.getElementById("cur-comision").value.trim(),
        docente_id: docVal ? Number(docVal) : null,
        limite_faltas: Number(document.getElementById("cur-limite").value),
        cupo_maximo: Number(document.getElementById("cur-cupo").value),
      });
      notify({
        type: "success",
        title: "Curso Creado",
        message: `[${saved.codigo}] ${saved.nombre} (Límite: ${saved.limite_faltas} faltas).`,
      });
      e.target.reset();
      document.getElementById("cur-comision").value = "3° Año - Comisión A";
      document.getElementById("cur-limite").value =
        cachedConfigFaltas?.limite_faltas_default || 5;
      document.getElementById("cur-cupo").value = 40;
      await refreshAcademicCatalogs();
    } catch (error) {
      notify({ type: "error", title: "Error al crear curso", message: error.message });
    }
  });

  // Configuración Global de Límite de Faltas
  document.getElementById("form-config-faltas")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api.actualizarConfigFaltas({
        limite_faltas_default: Number(document.getElementById("cfg-limite").value),
        equivalencia_tardanza: Number(document.getElementById("cfg-tardanza").value),
        umbral_alerta_porcentaje: Number(document.getElementById("cfg-umbral").value),
        aplicar_a_cursos_existentes: Boolean(
          document.getElementById("cfg-sync-cursos").checked
        ),
      });
      notify({
        type: "success",
        title: "Límite de Faltas Actualizado",
        message: `Nuevo límite institucional: ${res.limite_faltas_default} faltas.`,
      });
      await refreshAllData();
    } catch (error) {
      notify({ type: "error", title: "Error de configuración", message: error.message });
    }
  });

  // Horarios
  document.getElementById("form-nuevo-horario")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const docVal = document.getElementById("hor-docente").value;
    try {
      const saved = await api.crearHorario({
        curso_id: Number(document.getElementById("hor-curso").value),
        docente_id: docVal ? Number(docVal) : null,
        dia_semana: document.getElementById("hor-dia").value,
        hora_inicio: document.getElementById("hor-inicio").value,
        hora_fin: document.getElementById("hor-fin").value,
        aula: document.getElementById("hor-aula").value.trim(),
      });
      notify({
        type: "success",
        title: "Horario Registrado",
        message: `${saved.curso_nombre} · ${saved.dia_semana} ${saved.hora_inicio}-${saved.hora_fin} (${saved.aula}).`,
      });
      document.getElementById("hor-aula").value = "";
      await refreshAcademicCatalogs();
    } catch (error) {
      notify({ type: "error", title: "Conflicto o Dato Inválido", message: error.message });
    }
  });
}

/* ==========================================================================
   VISTA 5: USUARIOS Y ROLES (MULTIUSUARIO)
   ========================================================================== */
async function refreshUsuariosTable() {
  const tbody = document.getElementById("usuarios-tbody");
  const pill = document.getElementById("users-count-pill");
  if (!tbody) return;

  try {
    const users = await api.listarUsuarios();
    const profile = getStoredProfile();
    const isAdmin = profile && ROLES_ADMIN.includes(profile.rol);

    if (pill) pill.textContent = `${users.length} usuarios`;

    tbody.innerHTML = users
      .map((u) => {
        const isSelf = profile && profile.id === u.id;
        const roleCell = isAdmin
          ? `<select class="input-sm" data-user-role="${u.id}">
              ${ROLES_CATALOGO.map(
                (rol) =>
                  `<option value="${escapeHtml(rol)}" ${rol === u.rol ? "selected" : ""}>${escapeHtml(rol)}</option>`
              ).join("")}
            </select>`
          : `<span class="status-pill pill-navy">${escapeHtml(u.rol)}</span>`;

        const actionCell = isAdmin
          ? `<button type="button" class="btn ${u.activo ? "btn-danger" : "btn-success"} btn-sm" data-toggle-user="${u.id}" data-next-active="${!u.activo}" ${isSelf ? "disabled" : ""}>
              ${u.activo ? "Desactivar" : "Activar"}
            </button>`
          : `<span class="status-pill pill-neutral">Solo lectura</span>`;

        return `
          <tr>
            <td class="mono-text">#${u.id}</td>
            <td class="mono-text"><strong>${escapeHtml(u.username)}</strong>${isSelf ? " (vos)" : ""}</td>
            <td>${escapeHtml(u.nombre_completo)}</td>
            <td>${escapeHtml(u.email)}</td>
            <td>${roleCell}</td>
            <td class="mono-text">${u.sesiones_activas}</td>
            <td>
              <span class="status-pill ${u.activo ? "pill-present" : "pill-absent"}">
                ${u.activo ? "ACTIVO" : "INACTIVO"}
              </span>
            </td>
            <td>${actionCell}</td>
          </tr>
        `;
      })
      .join("");

    if (isAdmin) {
      tbody.querySelectorAll("[data-user-role]").forEach((sel) => {
        sel.addEventListener("change", async () => {
          try {
            const updated = await api.actualizarUsuario(Number(sel.dataset.userRole), {
              rol: sel.value,
            });
            notify({
              type: "success",
              title: "Rol Actualizado",
              message: `${updated.username} ahora tiene rol ${updated.rol}.`,
            });
            await refreshUsuariosTable();
          } catch (error) {
            notify({ type: "error", title: "Error al cambiar rol", message: error.message });
            await refreshUsuariosTable();
          }
        });
      });

      tbody.querySelectorAll("[data-toggle-user]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const nextState = btn.dataset.nextActive === "true";
            const updated = await api.actualizarUsuario(Number(btn.dataset.toggleUser), {
              activo: nextState,
            });
            notify({
              type: nextState ? "success" : "warning",
              title: "Estado de Cuenta Actualizado",
              message: `La cuenta ${updated.username} quedó ${updated.activo ? "ACTIVA" : "INACTIVA"}.`,
            });
            await refreshUsuariosTable();
          } catch (error) {
            notify({ type: "error", title: "No se pudo actualizar", message: error.message });
          }
        });
      });
    }
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;">${escapeHtml(error.message)}</td></tr>`;
  }
}

/* ==========================================================================
   SINCRONIZACIÓN GLOBAL Y ARRANQUE
   ========================================================================== */
async function refreshAllData() {
  await Promise.all([
    refreshAcademicCatalogs(),
    refreshAlumnosDirectory(),
    refreshDashboard(),
    refreshFullAttendanceLog(),
    refreshTotalReport(),
  ]);
  if (currentStudentReport?.alumno?.dni) {
    await fetchAndRenderStudentReport(currentStudentReport.alumno.dni);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  startInstitutionalClock();
  initNavigation();
  initQuickTerminalAndForms();
  initReportView();
  initAcademicForms();

  initAuthFlow({
    onAuthenticated: async () => {
      await refreshAllData();
      await refreshUsuariosTable();
    },
    onLoggedOut: () => {
      currentStudentReport = null;
      currentTotalReport = null;
      switchView("dashboard");
    },
  });
});
