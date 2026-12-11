"""Ticket RCP-5: the page in the till-slip design, read from the live DOM of the real page."""


def test_the_harness_sets_the_viewport_and_emulates_reduced_motion(page):
    page.set_viewport(1024, 800)
    assert page.eval("[innerWidth, innerHeight]") == [1024, 800]
    page.reduce_motion()
    assert page.eval("matchMedia('(prefers-reduced-motion: reduce)').matches") is True
    page.reduce_motion(False)
    assert page.eval("matchMedia('(prefers-reduced-motion: reduce)').matches") is False
