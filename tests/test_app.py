from streamlit.testing.v1 import AppTest


def test_staff_and_student_views(tmp_path, monkeypatch):
    monkeypatch.setenv("ECOBITE_HOME", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1
    app.number_input[0].set_value(15).run()
    assert not app.exception
    app.selectbox[0].select("Student view").run()
    assert not app.exception
    app.text_input[0].set_value("Vegetable curry")
    app.button[0].click().run()
    assert not app.exception
    assert app.success
    assert (tmp_path / "suggestions.sqlite3").is_file()
