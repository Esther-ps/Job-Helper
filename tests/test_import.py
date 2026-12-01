"""Pruebas de humo del layout del paquete."""


def test_import_job_helper() -> None:
    import job_helper

    assert job_helper.__version__ == "0.1.0"


def test_import_composition() -> None:
    from job_helper import composition

    assert composition.build_app() is None