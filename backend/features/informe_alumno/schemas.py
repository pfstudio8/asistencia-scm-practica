"""Esquemas Pydantic del Vertical Slice de Informes por Alumno y Total."""

from typing import Optional

from pydantic import BaseModel


class AlumnoResumenInfo(BaseModel):
    """Datos identificatorios del alumno en su informe."""

    dni: str
    nombre: str
    apellido: str
    nombre_completo: str
    legajo: str
    email: str
    curso: str


class MetricasAlumno(BaseModel):
    """Indicadores de asistencia, faltas y condición académica del alumno."""

    total_registros: int
    presentes: int
    tardanzas: int
    ausentes: int
    faltas_injustificadas: int
    justificaciones_pendientes: int
    salidas_registradas: int
    faltas_acumuladas: float = 0.0
    limite_faltas: float = 5.0
    faltas_restantes: float = 5.0
    supero_limite_faltas: bool = False
    porcentaje_asistencia: float
    condicion_academica: str


class MateriaResumen(BaseModel):
    """Resumen de asistencia agrupado por materia."""

    materia: str
    total: int
    presentes: int
    tardanzas: int
    ausentes: int
    faltas_acumuladas: float = 0.0
    limite_faltas: float = 5.0
    porcentaje_asistencia: float


class CursoResumen(BaseModel):
    """Resumen de asistencia agrupado por curso/comisión."""

    curso: str
    total_alumnos: int
    total_registros: int
    presentes: int
    tardanzas: int
    ausentes: int
    alumnos_limite_superado: int
    porcentaje_asistencia: float


class HistorialAlumnoItem(BaseModel):
    """Ítem cronológico del historial de asistencia."""

    id: int
    dni: str
    nombre_completo: str
    legajo: str
    materia: str
    estado: str
    fecha: str
    hora_entrada: Optional[str] = None
    hora_salida: Optional[str] = None
    minutos_retraso: int
    justificacion_estado: str
    observaciones: str
    registrado_por: str


class InformeAlumnoResponse(BaseModel):
    """Informe completo de asistencia para un alumno específico."""

    alumno: AlumnoResumenInfo
    metricas: MetricasAlumno
    desglose_por_materia: list[MateriaResumen]
    historial: list[HistorialAlumnoItem]


class ResumenAlumnoTotalItem(BaseModel):
    """Fila consolidada por alumno dentro del informe total institucional."""

    dni: str
    nombre_completo: str
    legajo: str
    curso: str
    total_registros: int
    presentes: int
    tardanzas: int
    ausentes: int
    faltas_acumuladas: float
    limite_faltas: float
    faltas_restantes: float
    supero_limite_faltas: bool
    porcentaje_asistencia: float
    condicion_academica: str


class ResumenGlobalTotal(BaseModel):
    """Totales institucionales consolidados para el panel de informes."""

    total_alumnos: int
    total_registros: int
    presentes: int
    tardanzas: int
    ausentes: int
    faltas_injustificadas: int
    justificaciones_pendientes: int
    tasa_asistencia_global: float
    alumnos_regulares: int
    alumnos_en_riesgo: int
    alumnos_libres: int
    alumnos_sin_registros: int
    alumnos_limite_superado: int


class InformeTotalResponse(BaseModel):
    """Panel consolidado de informes de asistencia total y por alumno."""

    filtros_aplicados: dict[str, Optional[str]]
    limite_faltas_vigente: float
    resumen_global: ResumenGlobalTotal
    por_materia: list[MateriaResumen]
    por_curso: list[CursoResumen]
    por_alumno: list[ResumenAlumnoTotalItem]


class DashboardResumenResponse(BaseModel):
    """KPIs consolidados y actividad reciente para la Dashboard."""

    total_registros: int
    presentes: int
    tardanzas: int
    ausentes: int
    justificaciones_pendientes: int
    faltas_injustificadas: int
    total_alumnos: int
    limite_faltas_default: float = 5.0
    alumnos_limite_superado: int = 0
    tasa_asistencia_global: float
    por_materia: list[MateriaResumen]
    pendientes_revision: list[HistorialAlumnoItem]
    actividad_reciente: list[HistorialAlumnoItem]
