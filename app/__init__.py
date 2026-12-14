from flask import Flask
from config import Config
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_moment import Moment

# Initialize Packages
login = LoginManager()
db = SQLAlchemy()
migrate = Migrate()
moment = Moment()

VERSION = '1.0.0'


def create_app(overrides=None):
    # Init app
    app = Flask(__name__)

    # Link the config
    app.config.from_object(Config)
    app.config.update(LEAGUE_VERSION=VERSION, MAX_CONTENT_LENGTH=128*1024,
                      SESSION_COOKIE_SAMESITE='Lax', REMEMBER_COOKIE_SAMESITE='Lax')
    if overrides:
        app.config.update(overrides)

    @app.after_request
    def browser_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'"
        return response


    # Register Packages
    login.init_app(app)
    db.init_app(app)
    migrate.init_app(app, db)
    moment.init_app(app)

    # Configure Login Settings
    login.login_view = 'auth.login'
    login.login_message = 'You must log in to access this page.'
    login.login_message_category = 'warning'

    # Importing Blueprints
    from .blueprints.main import main
    from .blueprints.auth import auth

    from .avatars import avatar_info
    app.jinja_env.globals.update(avatar_info=avatar_info)

    # Register Blueprints
    app.register_blueprint(main)
    app.register_blueprint(auth)
    
    

    return app