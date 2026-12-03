"""Pruebas de la política pura de sesión de LinkedIn."""

import time

from job_helper.domain.session_policy import SessionVerdict, decide_session

_VALID_LI_AT = {"name": "li_at", "value": "token-valido", "expires": -1}


def test_decide_session_acepta_sesion_con_li_at() -> None:
    verdict = decide_session(
        webdriver=False,
        cookies=[_VALID_LI_AT],
    )

    assert verdict == SessionVerdict.ACCEPTED


def test_decide_session_rechaza_modo_automatizacion() -> None:
    verdict = decide_session(webdriver=True, cookies=[])

    assert verdict == SessionVerdict.AUTOMATION_DETECTED


def test_decide_session_pide_primer_login_sin_li_at() -> None:
    verdict = decide_session(
        webdriver=False,
        cookies=[{"name": "session", "value": "x", "expires": -1}],
    )

    assert verdict == SessionVerdict.FIRST_LOGIN_REQUIRED


def test_decide_session_rechaza_li_at_sin_valor() -> None:
    verdict = decide_session(
        webdriver=False,
        cookies=[{"name": "li_at", "value": "", "expires": -1}],
    )

    assert verdict == SessionVerdict.FIRST_LOGIN_REQUIRED


def test_decide_session_rechaza_li_at_caducada() -> None:
    now = time.time()
    verdict = decide_session(
        webdriver=False,
        cookies=[{"name": "li_at", "value": "antigua", "expires": now - 60}],
        now=now,
    )

    assert verdict == SessionVerdict.FIRST_LOGIN_REQUIRED


def test_decide_session_legacy_solo_nombres() -> None:
    verdict = decide_session(webdriver=False, cookie_names=["li_at"])

    assert verdict == SessionVerdict.ACCEPTED


def test_decide_session_prioriza_automatizacion_sobre_la_cookie() -> None:
    verdict = decide_session(webdriver=True, cookies=[_VALID_LI_AT])

    assert verdict == SessionVerdict.AUTOMATION_DETECTED
