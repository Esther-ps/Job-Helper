"""Comprueba que el paquete y sus capas son importables."""


def test_package_imports() -> None:
    import job_helper
    import job_helper.application
    import job_helper.composition
    import job_helper.domain
    import job_helper.infrastructure
    import job_helper.infrastructure.ai
    import job_helper.infrastructure.browser
    import job_helper.infrastructure.storage

    assert job_helper.__version__ == "0.1.0"


def test_domain_model_import_path() -> None:
    from job_helper.domain.model import DomainModel

    assert DomainModel.model_config.get("frozen") is True
