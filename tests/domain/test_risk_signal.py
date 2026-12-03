"""Pruebas de detect_risk (escenarios 1–5)."""

from job_helper.domain.risk_signal import RiskSignal, detect_risk


def test_detect_risk_devuelve_captcha_ante_un_checkpoint() -> None:
    pages = (
        ("https://www.linkedin.com/checkpoint/challenge", "LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "Verificación CAPTCHA"),
        ("https://www.linkedin.com/jobs/search/", "Security CHECKPOINT"),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) == RiskSignal.CAPTCHA


def test_detect_risk_devuelve_actividad_inusual_ante_el_aviso() -> None:
    titles = (
        "Unusual activity on your account",
        "Account RESTRICTED",
        "Suspicious activity detected",
    )

    for title in titles:
        assert (
            detect_risk(url="https://www.linkedin.com/jobs/search/", title=title)
            == RiskSignal.UNUSUAL_ACTIVITY
        )


def test_detect_risk_devuelve_sesion_cerrada_ante_la_redireccion_al_login() -> None:
    pages = (
        ("https://www.linkedin.com/login", "LinkedIn"),
        ("https://www.linkedin.com/authwall", "LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "Sign in to LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "INICIA SESIÓN en LinkedIn"),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) == RiskSignal.SESSION_CLOSED


def test_detect_risk_no_devuelve_senal_ante_una_pagina_normal() -> None:
    pages = (
        ("https://www.linkedin.com/jobs/search/", "Empleos de Python | LinkedIn"),
        ("https://www.linkedin.com/jobs/view/123", "Desarrollador Python | LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", ""),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) is None


def test_detect_risk_no_marca_falsos_positivos_por_subcadena_en_titulo() -> None:
    assert (
        detect_risk(
            url="https://www.linkedin.com/jobs/search/",
            title="Account unrestricted",
        )
        is None
    )
    assert (
        detect_risk(
            url="https://www.linkedin.com/jobs/search/",
            title="Assignment overview",
        )
        is None
    )


def test_detect_risk_reconoce_titulos_en_espanol() -> None:
    pages = (
        ("https://www.linkedin.com/jobs/search/", "Actividad inusual detectada"),
        ("https://www.linkedin.com/jobs/search/", "Cuenta restringida"),
        ("https://www.linkedin.com/jobs/search/", "Verificación de seguridad"),
        ("https://www.linkedin.com/jobs/search/", "Entrar en LinkedIn"),
    )
    expected = (
        RiskSignal.UNUSUAL_ACTIVITY,
        RiskSignal.UNUSUAL_ACTIVITY,
        RiskSignal.CAPTCHA,
        RiskSignal.SESSION_CLOSED,
    )

    for (url, title), signal in zip(pages, expected, strict=True):
        assert detect_risk(url=url, title=title) == signal


def test_detect_risk_prioriza_captcha_sobre_las_demas_senales() -> None:
    captcha = detect_risk(
        url="https://www.linkedin.com/checkpoint/login",
        title="Unusual activity · Sign in",
    )
    unusual_activity = detect_risk(
        url="https://www.linkedin.com/authwall",
        title="Account restricted",
    )

    assert captcha == RiskSignal.CAPTCHA
    assert unusual_activity == RiskSignal.UNUSUAL_ACTIVITY
