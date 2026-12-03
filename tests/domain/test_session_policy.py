"""Pruebas de la política pura de sesión de LinkedIn."""

from job_helper.domain.session_policy import SessionVerdict, decide_session


def test_decide_session_acepta_sesion_con_li_at() -> None:
    verdict = decide_session(webdriver=False, cookie_names=["li_at"])

    assert verdict == SessionVerdict.ACCEPTED


def test_decide_session_rechaza_modo_automatizacion() -> None:
    verdict = decide_session(webdriver=True, cookie_names=[])

    assert verdict == SessionVerdict.AUTOMATION_DETECTED


def test_decide_session_pide_primer_login_sin_li_at() -> None:
    verdict = decide_session(webdriver=False, cookie_names=["session", "other"])

    assert verdict == SessionVerdict.FIRST_LOGIN_REQUIRED


def test_decide_session_mira_solo_el_nombre_de_las_cookies() -> None:
    expired_cookies = [{"name": "li_at", "expires": 1}]
    cookie_names = (cookie["name"] for cookie in expired_cookies)

    verdict = decide_session(webdriver=False, cookie_names=cookie_names)

    assert verdict == SessionVerdict.ACCEPTED


def test_decide_session_prioriza_automatizacion_sobre_la_cookie() -> None:
    verdict = decide_session(webdriver=True, cookie_names=["li_at"])

    assert verdict == SessionVerdict.AUTOMATION_DETECTED
