"""A local, disposable portfolio demo. No player data is loaded or copied."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from secrets import token_hex

from flask import Response, abort, flash, redirect, request
from flask_login import login_user
from flask_migrate import upgrade
from flask_wtf import FlaskForm

from app import create_app, db
from app.arena import TYPES
from app.models import Catch, User


def sample(name):
    if name not in TYPES:
        return None
    # Repeatable demo stats, separate from the live API and normal game saves.
    a,b,c = sha256(name.encode()).digest()[:3]
    return dict(pokemon_name=name, hp_stat=75+a%46, attack_stat=60+b%46,
                defense_stat=60+c%46, ability_name='demo', base_experience=100,
                shiny=None, front_shiny_url='/emblem/'+TYPES[name][0]+'.svg')


EMBLEMS = {
    'electric':('#ffbb31','M58 13 24 56H45L39 87 77 39H55Z'),
    'water':('#38c4ff','M50 14Q4 76 50 82Q96 76 50 14'),
    'fire':('#ff7543','M50 86Q7 74 36 37L39 53Q59 36 51 12Q101 72 50 86'),
    'grass':('#40d795','M24 75Q13 27 80 19Q81 85 30 78L65 36Z'),
    'psychic':('#f784da','M11 50Q50 2 89 50Q50 98 11 50M30 50A20 20 0 1 0 70 50A20 20 0 1 0 30 50'),
    'ghost':('#bba4ff','M50 12 85 50 50 88 15 50ZM50 32 34 50 50 68 66 50Z'),
    'normal':('#ffdf9f','M50 16A34 34 0 1 1 49 16M50 30A20 20 0 1 0 51 30')
}


def demo_app():
    app=create_app(dict(DEMO=True,SQLALCHEMY_DATABASE_URI='sqlite://',SECRET_KEY=token_hex(32),
                        SESSION_COOKIE_NAME='league_demo',SAMPLE_LOOKUP=sample))
    from app.blueprints.main.routes import LOOKUP_ERRORS, fetch_species

    trainers = [('River', 'pikachu snorlax mewtwo charizard gengar'),
                ('Ashen', 'muk raichu ditto slowpoke lugia')]

    def load(name):
        try:
            info = fetch_species(name)
            if info and info['pokemon_name'] == name and info['front_shiny_url']:
                return info
        except LOOKUP_ERRORS:
            pass
        return sample(name)

    roster = [name for _, names in trainers for name in names.split()]
    print('Loading demo teams from PokéAPI…', flush=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        species = dict(zip(roster, pool.map(load, roster)))
    offline = {name for name, info in species.items()
               if info['front_shiny_url'].startswith('/emblem/')}
    if offline:
        print('Using offline emblems for', ', '.join(sorted(offline)), flush=True)
    with app.app_context():
        upgrade()
        for player, names in trainers:
            user=User(first_name=player,last_name='Demo',email=player.lower()+'@example.invalid',
                      password=User().hash_password(token_hex(24)),
                      progress=dict(kit=1,order=names.split(),coins=85,reserve=2,stone=1,
                                    salve=3,net=2,trail_clears=6,xp=dict(zip(names.split(), [35, 60, 100, 85, 25])),
                                    seen_art={n:species[n]['front_shiny_url'] for n in names.split()}))
            for name in names.split():
                member=Catch()
                member.from_dict(species[name])
                user.caught_pokemon.append(member)
            db.session.add(user)
            db.session.flush()
        db.session.commit()

    @app.post('/demo')
    def enter_demo():
        player=request.form.get('player',type=int)
        if not FlaskForm().validate_on_submit() or player not in (1,2):
            abort(400)
        login_user(db.session.get(User,player))
        if offline:
            flash('Some team data could not load. Using type emblems and sample stats for '
                  + ', '.join(sorted(offline)) + '. Restart the demo when online to retry.', 'warning')
        return redirect('/')

    @app.get('/emblem/<kind>.svg')
    def emblem(kind):
        color,path=EMBLEMS.get(kind,('#75e5d5','M50 12 60 38 87 40 66 58 73 85 50 70 27 85 34 58 13 40 40 38Z'))
        return Response(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
          <circle cx="60" cy="60" r="48" fill="#142448" stroke="{color}" stroke-width="4"/>
          <circle cx="60" cy="60" r="43" fill="none" stroke="#ffffff" opacity=".38"/>
          <path transform="translate(10 10)" fill="{color}" fill-rule="evenodd" d="{path}"/></svg>""",
          mimetype='image/svg+xml')
    return app


if __name__=='__main__':
    demo_app().run(host='127.0.0.1',port=5050,threaded=False,debug=False)
