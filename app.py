from pathlib import Path

from flask_migrate import upgrade
from app import create_app

app = create_app()

if __name__ == "__main__":
    if app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///pokemon.db":
        with app.app_context():
            upgrade(directory=str(Path(__file__).resolve().parent / "migrations"))
    app.run()
