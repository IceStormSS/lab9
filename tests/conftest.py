"""Спільні pytest-фікстури для тестів застосунку.

Фікстура ``app`` створює окрему тимчасову базу даних SQLite для кожного тесту,
тому integration-тести не змінюють робочу ``db.sqlite``.
"""
import pytest

import models


@pytest.fixture()
def app(tmp_path):
    """Flask-застосунок із тимчасовою тестовою базою даних.

    База створюється у ``tmp_path`` (унікальна для кожного тесту) та
    заповнюється початковими даними через ``models.init_db``.
    """
    from app import app as flask_app

    original_database = flask_app.config['DATABASE']
    flask_app.config.update(
        TESTING=True,
        DATABASE=str(tmp_path / 'test.sqlite'),
    )

    with flask_app.app_context():
        models.init_db(flask_app)

    yield flask_app

    flask_app.config['DATABASE'] = original_database


@pytest.fixture()
def client(app):
    """Тестовий HTTP-клієнт Flask, прив'язаний до тимчасової БД."""
    return app.test_client()
