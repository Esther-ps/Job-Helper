from job_helper.application.notebook_cover_letter_session import CoverLetterSessionStore


def test_session_store_preserves_drafts_per_offer() -> None:
    store = CoverLetterSessionStore()
    store.save("aaa", draft="borrador A", pending="pendiente A")
    store.save("bbb", draft="borrador B", pending="")
    assert store.load("aaa").draft == "borrador A"
    assert store.load("aaa").pending == "pendiente A"
    assert store.load("bbb").draft == "borrador B"
