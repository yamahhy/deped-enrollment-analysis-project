"""figures.py: the right number of files, titles computed from the data."""
import pytest

from src import analyze, database, figures
from tests.test_pipeline import small_df


@pytest.fixture
def results():
    con = database.build(small_df(), ":memory:")
    yield analyze.run(con)
    con.close()


def test_make_all_creates_at_most_six_non_empty_pngs(results, tmp_path):
    paths = figures.make_all(results, tmp_path)
    assert 1 <= len(paths) <= figures.MAX_FIGURES
    assert all(p.exists() and p.stat().st_size > 5_000 and p.suffix == ".png" for p in paths)


def test_figure_list_respects_the_course_limit():
    assert len(figures.FIGURES) <= 6


def test_level_labels_cover_every_grade():
    assert figures._level_of("Kinder") == "Kinder"
    assert figures._level_of("Grade 6").startswith("Elementary")
    assert figures._level_of("Grade 10").startswith("Junior")
    assert figures._level_of("Grade 11").startswith("Senior")
    assert figures._level_of("Non-graded") == "Non-graded"
