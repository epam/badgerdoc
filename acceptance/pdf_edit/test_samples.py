"""Controls for the acceptance fixtures and download reader. No stack needed."""

import pytest
from outcomes import check_form, check_ledger
from samples import NAME, form, ledger, scan


def test_native_form_and_last_record_are_readable():
    check_form(form(("Ada",) * 3, "R42"), "Ada", "R42")
    check_ledger(ledger(21, "Ada", "R42"), 21, "Ada", "R42")


@pytest.mark.parametrize(
    "broken",
    [
        pytest.param(
            form(("Ada", NAME, "Ada")), id="partial-single-instruction"
        ),
        pytest.param(form(("Ada", "Ada", "Eva")), id="mixed-versions"),
        pytest.param(scan(), id="image-only"),
    ],
)
def test_incomplete_copies_fail_the_download_check(broken):
    with pytest.raises(AssertionError):
        check_form(broken, "Ada")
