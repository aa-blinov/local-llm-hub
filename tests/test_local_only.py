"""The panel answers only pages of its own: another site must not press its buttons.

The API carries no password and lives on a loopback port, so the check is the name a request was
addressed by - the Host header and the page it came from.
"""
import pytest

from llm_hub.app import foreign_request


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765", "[::1]:8765"])
def test_the_panels_own_address_is_allowed(host):
    assert foreign_request(host, None) is None
    assert foreign_request(host, "http://127.0.0.1:8765") is None
    assert foreign_request(host, "http://localhost:8765/panel") is None


def test_the_same_default_port_is_allowed():
    assert foreign_request("127.0.0.1", "http://127.0.0.1") is None
    assert foreign_request("localhost", "http://localhost") is None


def test_an_origin_without_a_port_is_not_the_panel_on_another_port():
    answer = foreign_request("127.0.0.1:8765", "http://localhost")
    assert answer and "another program" in answer


def test_another_page_is_refused_and_says_what_to_do():
    answer = foreign_request("127.0.0.1:8765", "https://example.com")
    assert answer and "another page" in answer and "Open the panel" in answer


def test_a_name_that_is_not_this_mac_is_refused():
    """A hostile domain pointed at 127.0.0.1 arrives with its own Host header."""
    answer = foreign_request("evil.example:8765", None)
    assert answer and "panel's own address" in answer


def test_a_request_without_an_origin_is_a_tool_on_this_mac():
    """curl and the window's own startup check send no Origin and are let through."""
    assert foreign_request("127.0.0.1:8765", None) is None


def test_the_origin_of_a_file_page_is_not_the_panel():
    assert foreign_request("127.0.0.1:8765", "null") is not None


def test_another_program_on_localhost_is_refused():
    """A dev server or a notebook on localhost has its own port: it is not this panel."""
    answer = foreign_request("127.0.0.1:8765", "http://localhost:3000")
    assert answer and "another program" in answer and "Open the" in answer


def test_the_panels_own_port_is_allowed_on_both_names():
    assert foreign_request("127.0.0.1:8765", "http://localhost:8765") is None
    assert foreign_request("localhost:8765", "http://127.0.0.1:8765") is None
