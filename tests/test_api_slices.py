"""Pruebas de integración de los Vertical Slices y del Frontend estático."""

from fastapi.testclient import TestClient


def test_health_and_frontend_serving(client: TestClient):
    """Verifica endpoint de salud y entrega del frontend HTML/CSS."""
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    body = res_health.json()
    assert body["arquitectura"] == "Vertical Slicing"
    assert body["multiusuario"] is True
    for expected_slice in (
        "auth",
        "alumnos",
        "docentes",
        "cursos",
        "horarios",
        "configuracion",
        "registrar_asistencia",
        "tardanzas_ausencias",
        "informe_alumno",
    ):
        assert expected_slice in body["slices"]

    res_index = client.get("/")
    assert res_index.status_code == 200
    assert "SICA Institucional" in res_index.text

    res_css = client.get("/css/styles.css")
    assert res_css.status_code == 200
    assert "#0284C7" in res_css.text
    assert "#10B981" in res_css.text


def test_slice_auth_register_and_login(client: TestClient):
    """Verifica registro, login con token Bearer y rechazo de clave errónea."""
    reg_res = client.post(
        "/api/auth/register",
        json={
            "username": "prof.lopez",
            "nombre_completo": "Ing. Laura López",
            "email": "llopez@instituto-scm.edu.ar",
            "rol": "Docente Titular",
            "password": "claveSegura123",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["usuario"]["username"] == "prof.lopez"
    assert reg_res.json()["access_token"]

    login_res = client.post(
        "/api/auth/login",
        json={"username": "prof.lopez", "password": "claveSegura123"},
    )
    assert login_res.status_code == 200
    assert (
        login_res.json()["usuario"]["email"] == "llopez@instituto-scm.edu.ar"
    )
    assert login_res.json()["access_token"]

    bad_login = client.post(
        "/api/auth/login",
        json={"username": "prof.lopez", "password": "incorrecta"},
    )
    assert bad_login.status_code == 401


def test_slice_registrar_asistencia_y_salida_por_dni(client: TestClient):
    """Verifica entrada, prevención de duplicados, salida y validación DNI."""
    pres_res = client.post(
        "/api/asistencias/presente",
        json={
            "dni": "  45999888  ",
            "materia": "Programación III",
            "nombre_alumno": "Sofía Benítez",
            "fecha": "2026-11-10",
            "hora_entrada": "08:00:00",
            "observaciones": "Ingreso puntual",
        },
    )
    assert pres_res.status_code == 201
    registro = pres_res.json()["registro"]
    assert registro["dni"] == "45999888"
    assert registro["estado"] == "PRESENTE"
    assert registro["hora_entrada"] == "08:00:00"
    assert registro["hora_salida"] is None

    dup_res = client.post(
        "/api/asistencias/presente",
        json={
            "dni": "45999888",
            "materia": "Programación III",
            "fecha": "2026-11-10",
        },
    )
    assert dup_res.status_code == 409

    bad_time_res = client.post(
        "/api/asistencias/salida",
        json={
            "dni": "45999888",
            "fecha": "2026-11-10",
            "hora_salida": "07:30:00",
        },
    )
    assert bad_time_res.status_code == 422

    salida_res = client.post(
        "/api/asistencias/salida",
        json={
            "dni": "45999888",
            "fecha": "2026-11-10",
            "hora_salida": "12:30:00",
        },
    )
    assert salida_res.status_code == 200
    assert salida_res.json()["registro"]["hora_salida"] == "12:30:00"

    invalid_res = client.post(
        "/api/asistencias/presente",
        json={"dni": "12345", "materia": "Programación III"},
    )
    assert invalid_res.status_code == 422


def test_slice_tardanza_ausente_e_informe_por_alumno(client: TestClient):
    """Verifica ciclo completo de incidencias, justificaciones e informe."""
    dni_test = "46111222"

    r1 = client.post(
        "/api/asistencias/presente",
        json={
            "dni": dni_test,
            "materia": "Programación III",
            "fecha": "2026-11-01",
            "hora_entrada": "08:00:00",
            "nombre_alumno": "Tomás Silva",
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/asistencias/tardanza",
        json={
            "dni": dni_test,
            "materia": "Programación III",
            "fecha": "2026-11-02",
            "hora_entrada": "08:20:00",
            "minutos_retraso": 20,
            "justificacion_estado": "PENDIENTE",
            "observaciones": "Demora en tren",
        },
    )
    assert r2.status_code == 201
    tardanza_id = r2.json()["registro"]["id"]
    assert r2.json()["registro"]["estado"] == "TARDANZA"

    r3 = client.post(
        "/api/asistencias/ausente",
        json={
            "dni": dni_test,
            "materia": "Bases de Datos II",
            "fecha": "2026-11-03",
            "justificacion_estado": "INJUSTIFICADA",
            "observaciones": "Sin aviso",
        },
    )
    assert r3.status_code == 201
    assert r3.json()["registro"]["estado"] == "AUSENTE"

    inf_res = client.get(f"/api/informes/alumno/{dni_test}")
    assert inf_res.status_code == 200
    informe = inf_res.json()
    assert informe["alumno"]["dni"] == dni_test
    assert informe["metricas"]["total_registros"] == 3
    assert informe["metricas"]["presentes"] == 1
    assert informe["metricas"]["tardanzas"] == 1
    assert informe["metricas"]["ausentes"] == 1
    assert informe["metricas"]["faltas_injustificadas"] == 1
    assert informe["metricas"]["justificaciones_pendientes"] == 1
    assert informe["metricas"]["porcentaje_asistencia"] == 50.0
    assert informe["metricas"]["condicion_academica"] == "LIBRE"

    patch_res = client.patch(
        f"/api/asistencias/{tardanza_id}/justificacion",
        json={"justificacion_estado": "JUSTIFICADA"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["registro"]["justificacion_estado"] == (
        "JUSTIFICADA"
    )

    inf_actualizado = client.get(f"/api/informes/alumno/{dni_test}").json()
    assert inf_actualizado["metricas"]["porcentaje_asistencia"] == 66.7
    assert inf_actualizado["metricas"]["condicion_academica"] == "EN RIESGO"
