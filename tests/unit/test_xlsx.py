import pytest

from sabor.xlsx import read_sheets

from .helpers import REAL_SHEET, write_xlsx


def test_reads_the_challenge_spreadsheet():
    sheets = read_sheets(REAL_SHEET)
    assert list(sheets) == ["Despensa", "Precos"]
    assert len(sheets["Despensa"]) == 38
    assert sheets["Precos"][1] == ["Arroz branco tipo 1", "5", "kg", "24,9"]


@pytest.mark.parametrize("shared", [False, True])
def test_reads_inline_and_shared_strings_and_keeps_gaps(tmp_path, shared):
    path = write_xlsx(tmp_path / "a.xlsx", {"Um": [["a", None, 3], ["Pão & ovo"]]}, shared=shared)
    assert read_sheets(path) == {"Um": [["a", "", "3"], ["Pão & ovo"]]}


def test_three_decimals_are_not_thousands(tmp_path):
    path = write_xlsx(tmp_path / "a.xlsx", {"Um": [[0.125, 12.345, 1234.5, 2e-05]]})
    assert read_sheets(path) == {"Um": [["0,125", "12,345", "1234,5", "0,00002"]]}


def test_reports_a_file_that_is_not_a_spreadsheet(tmp_path):
    path = tmp_path / "x.xlsx"
    path.write_text("not a zip")
    with pytest.raises(ValueError, match="planilha"):
        read_sheets(path)
