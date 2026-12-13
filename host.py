"""Optional private HTTPS play behind a local Tailscale Serve proxy."""
import secrets
from pathlib import Path
from flask import render_template_string, request, session, redirect
from flask_migrate import upgrade
from flask_wtf import FlaskForm
from app import create_app

GATE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Join private league</title><link rel="stylesheet" href="/static/css/styles.css">
<main><section class="panel"><h1>Join private league</h1>
<form method="post" action="/join">{{ form.hidden_tag() }}
<label>Invite code<input name="invite" type="password" required></label>
<button>Continue</button></form>{% if error %}<p>Check your code and try again.</p>{% endif %}
</section></main></html>"""


def private_app(code):
    app = create_app()
    app.config.update(SESSION_COOKIE_NAME='league_private', SESSION_COOKIE_SECURE=True,
                      SESSION_COOKIE_SAMESITE='Lax', REMEMBER_COOKIE_SECURE=True)
    admission = secrets.token_hex(16)

    @app.before_request
    def require_invite():
        if request.endpoint == 'static' or session.get('admission') == admission:
            return
        form = FlaskForm()
        if request.path == '/join' and form.validate_on_submit():
            if secrets.compare_digest(request.form.get('invite','').strip().encode(), code.encode()):
                session.clear()
                session['admission'] = admission
                return redirect('/')
        return render_template_string(GATE, form=form, error=request.method=='POST'), 403

    @app.post('/join')
    def joined():
        return redirect('/')

    return app


if __name__ == '__main__':
    from waitress import serve
    code = secrets.token_urlsafe(12)
    app = private_app(code)
    if app.config['SQLALCHEMY_DATABASE_URI'] == 'sqlite:///pokemon.db':
        with app.app_context():
            upgrade(directory=str(Path(__file__).resolve().parent / 'migrations'))
    print('Private league invite code', code, flush=True)
    serve(app, host='127.0.0.1', port=8050, url_scheme='https')
