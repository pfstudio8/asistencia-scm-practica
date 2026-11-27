"""Lógica de negocio de Informes de Asistencia por Alumno y Total."""

from collections import defaultdict
from typing import Optional

from fastapi import HTTPException, status

from backend.features.informe_alumno import repository
from backend.features.informe_alumno.schemas import (
    AlumnoResumenInfo,
    CursoResumen,
    DashboardResumenResponse,
    HistorialAlumnoItem,
    InformeAlumnoResponse,
    InformeTotalResponse,
    MateriaResumen,
    MetricasAlumno,
    ResumenAlumnoTotalItem,
    ResumenGlobalTotal,
)
from backend.shared.database import (
    DEFAULT_EQUIVALENCIA_TARDANZA,
    DEFAULT_LIMITE_FALTAS,
    DEFAULT_UMBRAL_ALERTA_PCT,
    calcular_faltas_de_registros,
    get_limite_faltas_config,
)
from backend.shared.validators import normalizar_dni


def _calcular_puntaje_registro(
    registro: dict,
    equivalencia_tardanza: float = DEFAULT_EQUIVALENCIA_TARDANZA,
) -> float:
    """Asigna puntaje reglamentario según estado y justificación.

    - PRESENTE: 1.0
    - TARDANZA JUSTIFICADA: 1.0
    - TARDANZA PENDIENTE / INJUSTIFICADA: 1.0 - equivalencia_tardanza (0.5)
    - AUSENTE JUSTIFICADA: 1.0
    - AUSENTE INJUSTIFICADA / PENDIENTE: 0.0
    """
    estado = registro.get("estado")
    justif = registro.get("justificacion_estado", "NO_APLICA")

    if estado == "PRESENTE":
        return 1.0
    if estado == "TARDANZA":
        if justif == "JUSTIFICADA":
            return 1.0
        return max(0.0, 1.0 - equivalencia_tardanza)
    if estado == "AUSENTE":
        return 1.0 if justif == "JUSTIFICADA" else 0.0
    return 0.0


def _calcular_porcentaje_registros(
    registros: list[dict],
    equivalencia_tardanza: float = DEFAULT_EQUIVALENCIA_TARDANZA,
) -> float:
    """Calcula el porcentaje efectivo de asistencia."""
    if not registros:
        return 100.0
    puntaje_total = sum(
        _calcular_puntaje_registro(r, equivalencia_tardanza)
        for r in registros
    )
    return round((puntaje_total / len(registros)) * 100.0, 1)


def _calcular_porcentaje_efectivo(
    presentes: int,
    tardanzas: int,
    total: int,
    justificadas: int = 0,
) -> float:
    """Función auxiliar compatible para cálculos rápidos."""
    if total == 0:
        return 100.0
    puntaje = presentes + justificadas + (tardanzas * 0.5)
    return round((min(puntaje, float(total)) / total) * 100.0, 1)


def _determinar_condicion(
    porcentaje: float,
    total: int,
    faltas_acumuladas: float = 0.0,
    limite_faltas: float = DEFAULT_LIMITE_FALTAS,
    umbral_alerta_pct: float = DEFAULT_UMBRAL_ALERTA_PCT,
) -> str:
    """Determina la condición académica combinando porcentaje y límite."""
    if total == 0:
        return "SIN REGISTROS"
    if faltas_acumuladas >= limite_faltas:
        return "LIBRE"
    if porcentaje < 60.0:
        return "LIBRE"
    umbral_faltas = limite_faltas * (umbral_alerta_pct / 100.0)
    if porcentaje < 75.0 or faltas_acumuladas >= umbral_faltas:
        return "EN RIESGO"
    return "REGULAR"


def _agrupar_por_materia(
    registros: list[dict],
    equivalencia_tardanza: float = DEFAULT_EQUIVALENCIA_TARDANZA,
    limite_default: float = DEFAULT_LIMITE_FALTAS,
    limites_materia: Optional[dict[str, float]] = None,
) -> list[MateriaResumen]:
    """Agrupa métricas de asistencia y faltas por materia."""
    limites_map = limites_materia or {}
    grupos: dict[str, dict] = defaultdict(
        lambda: {
            "registros": [],
            "total": 0,
            "presentes": 0,
            "tardanzas": 0,
            "ausentes": 0,
        }
    )
    for reg in registros:
        mat = reg["materia"]
        grupos[mat]["registros"].append(reg)
        grupos[mat]["total"] += 1
        if reg["estado"] == "PRESENTE":
            grupos[mat]["presentes"] += 1
        elif reg["estado"] == "TARDANZA":
            grupos[mat]["tardanzas"] += 1
        elif reg["estado"] == "AUSENTE":
            grupos[mat]["ausentes"] += 1

    resultado = []
    for materia, stats in sorted(grupos.items(), key=lambda x: x[0]):
        pct = _calcular_porcentaje_registros(
            stats["registros"],
            equivalencia_tardanza,
        )
        faltas = calcular_faltas_de_registros(
            stats["registros"],
            equivalencia_tardanza,
        )
        lim = limites_map.get(materia.strip().lower(), limite_default)
        resultado.append(
            MateriaResumen(
                materia=materia,
                total=stats["total"],
                presentes=stats["presentes"],
                tardanzas=stats["tardanzas"],
                ausentes=stats["ausentes"],
                faltas_acumuladas=faltas,
                limite_faltas=lim,
                porcentaje_asistencia=pct,
            )
        )
    return resultado


def _build_resumen_alumno_item(
    alumno: dict,
    registros: list[dict],
    cfg: dict,
    limite_efectivo: float,
) -> ResumenAlumnoTotalItem:
    """Construye una fila consolidada de métricas para un alumno."""
    total = len(registros)
    presentes = sum(1 for r in registros if r["estado"] == "PRESENTE")
    tardanzas = sum(1 for r in registros if r["estado"] == "TARDANZA")
    ausentes = sum(1 for r in registros if r["estado"] == "AUSENTE")
    eq_tard = cfg["equivalencia_tardanza"]
    faltas = calcular_faltas_de_registros(registros, eq_tard)
    restantes = round(max(0.0, limite_efectivo - faltas), 2)
    supero = faltas >= limite_efectivo
    pct = _calcular_porcentaje_registros(registros, eq_tard)
    condicion = _determinar_condicion(
        porcentaje=pct,
        total=total,
        faltas_acumuladas=faltas,
        limite_faltas=limite_efectivo,
        umbral_alerta_pct=cfg["umbral_alerta_porcentaje"],
    )
    return ResumenAlumnoTotalItem(
        dni=alumno["dni"],
        nombre_completo=alumno["nombre_completo"],
        legajo=alumno["legajo"],
        curso=alumno["curso"],
        total_registros=total,
        presentes=presentes,
        tardanzas=tardanzas,
        ausentes=ausentes,
        faltas_acumuladas=faltas,
        limite_faltas=limite_efectivo,
        faltas_restantes=restantes,
        supero_limite_faltas=supero,
        porcentaje_asistencia=pct,
        condicion_academica=condicion,
    )


def generar_informe_por_alumno(dni_raw: str) -> InformeAlumnoResponse:
    """Genera el informe detallado de asistencia y faltas para un DNI."""
    dni = normalizar_dni(dni_raw)
    if not dni:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "El DNI ingresado no es válido. Debe contener entre "
                "7 y 10 dígitos numéricos."
            ),
        )

    alumno = repository.fetch_alumno_by_dni(dni)
    if not alumno:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existen registros para el alumno con DNI {dni}.",
        )

    cfg = get_limite_faltas_config()
    limites_mat = repository.fetch_limites_por_materia()
    limite_global = cfg["limite_faltas_default"]
    eq_tard = cfg["equivalencia_tardanza"]

    historial_raw = repository.fetch_historial_by_dni(dni)
    total = len(historial_raw)
    presentes = sum(1 for r in historial_raw if r["estado"] == "PRESENTE")
    tardanzas = sum(1 for r in historial_raw if r["estado"] == "TARDANZA")
    ausentes = sum(1 for r in historial_raw if r["estado"] == "AUSENTE")
    faltas_injust = sum(
        1
        for r in historial_raw
        if r["estado"] == "AUSENTE"
        and r["justificacion_estado"] == "INJUSTIFICADA"
    )
    justif_pend = sum(
        1 for r in historial_raw if r["justificacion_estado"] == "PENDIENTE"
    )
    salidas = sum(1 for r in historial_raw if r.get("hora_salida"))
    faltas_acum = calcular_faltas_de_registros(historial_raw, eq_tard)
    restantes = round(max(0.0, limite_global - faltas_acum), 2)
    supero_limite = faltas_acum >= limite_global

    porcentaje = _calcular_porcentaje_registros(historial_raw, eq_tard)
    condicion = _determinar_condicion(
        porcentaje=porcentaje,
        total=total,
        faltas_acumuladas=faltas_acum,
        limite_faltas=limite_global,
        umbral_alerta_pct=cfg["umbral_alerta_porcentaje"],
    )

    return InformeAlumnoResponse(
        alumno=AlumnoResumenInfo(
            dni=alumno["dni"],
            nombre=alumno["nombre"],
            apellido=alumno["apellido"],
            nombre_completo=alumno["nombre_completo"],
            legajo=alumno["legajo"],
            email=alumno.get("email", ""),
            curso=alumno["curso"],
        ),
        metricas=MetricasAlumno(
            total_registros=total,
            presentes=presentes,
            tardanzas=tardanzas,
            ausentes=ausentes,
            faltas_injustificadas=faltas_injust,
            justificaciones_pendientes=justif_pend,
            salidas_registradas=salidas,
            faltas_acumuladas=faltas_acum,
            limite_faltas=limite_global,
            faltas_restantes=restantes,
            supero_limite_faltas=supero_limite,
            porcentaje_asistencia=porcentaje,
            condicion_academica=condicion,
        ),
        desglose_por_materia=_agrupar_por_materia(
            historial_raw,
            equivalencia_tardanza=eq_tard,
            limite_default=limite_global,
            limites_materia=limites_mat,
        ),
        historial=[HistorialAlumnoItem(**r) for r in historial_raw],
    )


def generar_informe_total(
    curso: Optional[str] = None,
    materia: Optional[str] = None,
    condicion: Optional[str] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
) -> InformeTotalResponse:
    """Genera el panel consolidado de asistencia total y comparativo."""
    cfg = get_limite_faltas_config()
    limites_mat = repository.fetch_limites_por_materia()
    limite_vigente = (
        limites_mat.get(
            materia.strip().lower(), cfg["limite_faltas_default"]
        )
        if materia and materia.strip()
        else cfg["limite_faltas_default"]
    )
    eq_tard = cfg["equivalencia_tardanza"]

    alumnos = repository.fetch_all_alumnos(curso=curso)
    registros = repository.fetch_registros_filtrados(
        curso=curso,
        materia=materia,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )

    reg_por_dni: dict[str, list[dict]] = defaultdict(list)
    for reg in registros:
        reg_por_dni[reg["dni"]].append(reg)

    por_alumno_all = [
        _build_resumen_alumno_item(
            alumno=al,
            registros=reg_por_dni.get(al["dni"], []),
            cfg=cfg,
            limite_efectivo=limite_vigente,
        )
        for al in alumnos
    ]

    if condicion and condicion.strip():
        cond_target = condicion.strip().upper()
        por_alumno_filtered = [
            item
            for item in por_alumno_all
            if item.condicion_academica == cond_target
        ]
    else:
        por_alumno_filtered = por_alumno_all

    # Desglose por curso
    alumnos_por_curso: dict[str, list[ResumenAlumnoTotalItem]] = defaultdict(
        list
    )
    for item in por_alumno_all:
        alumnos_por_curso[item.curso].append(item)

    regs_por_curso: dict[str, list[dict]] = defaultdict(list)
    for reg in registros:
        regs_por_curso[reg["curso"]].append(reg)

    por_curso: list[CursoResumen] = []
    for curso_name in sorted(alumnos_por_curso.keys()):
        al_list = alumnos_por_curso[curso_name]
        cur_regs = regs_por_curso.get(curso_name, [])
        por_curso.append(
            CursoResumen(
                curso=curso_name,
                total_alumnos=len(al_list),
                total_registros=len(cur_regs),
                presentes=sum(
                    1 for r in cur_regs if r["estado"] == "PRESENTE"
                ),
                tardanzas=sum(
                    1 for r in cur_regs if r["estado"] == "TARDANZA"
                ),
                ausentes=sum(
                    1 for r in cur_regs if r["estado"] == "AUSENTE"
                ),
                alumnos_limite_superado=sum(
                    1 for a in al_list if a.supero_limite_faltas
                ),
                porcentaje_asistencia=_calcular_porcentaje_registros(
                    cur_regs, eq_tard
                ),
            )
        )

    resumen_global = ResumenGlobalTotal(
        total_alumnos=len(por_alumno_all),
        total_registros=len(registros),
        presentes=sum(1 for r in registros if r["estado"] == "PRESENTE"),
        tardanzas=sum(1 for r in registros if r["estado"] == "TARDANZA"),
        ausentes=sum(1 for r in registros if r["estado"] == "AUSENTE"),
        faltas_injustificadas=sum(
            1
            for r in registros
            if r["estado"] == "AUSENTE"
            and r["justificacion_estado"] == "INJUSTIFICADA"
        ),
        justificaciones_pendientes=sum(
            1 for r in registros if r["justificacion_estado"] == "PENDIENTE"
        ),
        tasa_asistencia_global=_calcular_porcentaje_registros(
            registros, eq_tard
        ),
        alumnos_regulares=sum(
            1 for a in por_alumno_all if a.condicion_academica == "REGULAR"
        ),
        alumnos_en_riesgo=sum(
            1 for a in por_alumno_all if a.condicion_academica == "EN RIESGO"
        ),
        alumnos_libres=sum(
            1 for a in por_alumno_all if a.condicion_academica == "LIBRE"
        ),
        alumnos_sin_registros=sum(
            1
            for a in por_alumno_all
            if a.condicion_academica == "SIN REGISTROS"
        ),
        alumnos_limite_superado=sum(
            1 for a in por_alumno_all if a.supero_limite_faltas
        ),
    )

    return InformeTotalResponse(
        filtros_aplicados={
            "curso": curso,
            "materia": materia,
            "condicion": condicion,
            "fecha_desde": fecha_desde,
            "fecha_hasta": fecha_hasta,
        },
        limite_faltas_vigente=limite_vigente,
        resumen_global=resumen_global,
        por_materia=_agrupar_por_materia(
            registros,
            equivalencia_tardanza=eq_tard,
            limite_default=cfg["limite_faltas_default"],
            limites_materia=limites_mat,
        ),
        por_curso=por_curso,
        por_alumno=por_alumno_filtered,
    )


def obtener_resumen_dashboard() -> DashboardResumenResponse:
    """Calcula KPIs consolidados para la vista principal de Dashboard."""
    cfg = get_limite_faltas_config()
    limites_mat = repository.fetch_limites_por_materia()
    eq_tard = cfg["equivalencia_tardanza"]
    limite_default = cfg["limite_faltas_default"]

    raw = repository.fetch_dashboard_raw_data()
    registros = raw["registros"]
    alumnos = raw["alumnos"]

    reg_por_dni: dict[str, list[dict]] = defaultdict(list)
    for reg in registros:
        reg_por_dni[reg["dni"]].append(reg)

    superaron = sum(
        1
        for al in alumnos
        if calcular_faltas_de_registros(
            reg_por_dni.get(al["dni"], []),
            eq_tard,
        )
        >= limite_default
    )

    total = len(registros)
    presentes = sum(1 for r in registros if r["estado"] == "PRESENTE")
    tardanzas = sum(1 for r in registros if r["estado"] == "TARDANZA")
    ausentes = sum(1 for r in registros if r["estado"] == "AUSENTE")
    pendientes_list = [
        r for r in registros if r["justificacion_estado"] == "PENDIENTE"
    ]
    faltas_injust = sum(
        1
        for r in registros
        if r["estado"] == "AUSENTE"
        and r["justificacion_estado"] == "INJUSTIFICADA"
    )
    tasa_global = _calcular_porcentaje_registros(registros, eq_tard)

    return DashboardResumenResponse(
        total_registros=total,
        presentes=presentes,
        tardanzas=tardanzas,
        ausentes=ausentes,
        justificaciones_pendientes=len(pendientes_list),
        faltas_injustificadas=faltas_injust,
        total_alumnos=raw["total_alumnos"],
        limite_faltas_default=limite_default,
        alumnos_limite_superado=superaron,
        tasa_asistencia_global=tasa_global,
        por_materia=_agrupar_por_materia(
            registros,
            equivalencia_tardanza=eq_tard,
            limite_default=limite_default,
            limites_materia=limites_mat,
        ),
        pendientes_revision=[
            HistorialAlumnoItem(**r) for r in pendientes_list[:15]
        ],
        actividad_reciente=[HistorialAlumnoItem(**r) for r in registros[:25]],
    )


def obtener_reporte_estadistico_compatible() -> dict:
    """Mantiene compatibilidad estructural con obtener_reporte_estadistico."""
    raw = repository.fetch_dashboard_raw_data()
    registros = raw["registros"]
    return {
        "total_asistencias": len(registros),
        "detalle": registros,
    }
