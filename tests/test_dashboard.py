from pathlib import Path

import pytest


# A third-party deprecation warning (pyparsing, used by matplotlib) is ignored for this test only; the project keeps
# warnings as errors everywhere else.
@pytest.mark.filterwarnings("ignore::Warning")
def test_dashboard_runs_the_engine_headless() -> None:
    """The dashboard script executes end to end against the real engine (no stored results)."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py"), default_timeout=300)
    app.run()
    assert not app.exception, app.exception
    assert len(app.dataframe) >= 1
