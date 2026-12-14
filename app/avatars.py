"""Starter portraits and additional choices from a trainer's collection."""

PORTRAITS = {
    'pikachu': 25, 'snorlax': 143, 'mewtwo': 150, 'charizard': 6, 'gengar': 94,
    'muk': 89, 'raichu': 26, 'ditto': 132, 'slowpoke': 79, 'lugia': 249,
    'exeggcute': 102, 'tirtouga': 564, 'carbink': 703,
}
LEGACY = dict(zip('🦊🐼🦁🐯🐺🐙🐸🦉', PORTRAITS))


def avatar_name(value):
    return value if value in PORTRAITS else LEGACY.get(value, 'pikachu')


def portrait_choices(user):
    from flask import g
    from app.league import journal
    from app.models import Catch

    # Short database keys fit the existing avatar column even for long form names.
    choices = [(name, name.title()) for name in PORTRAITS]
    members = Catch.query.filter(Catch.pokemon_name.in_(journal(user)['owned'])).order_by(
        Catch.pokemon_name, Catch.id)
    g.profile_members = {}
    added = set(PORTRAITS)
    for member in members:
        name = member.pokemon_name
        if name in added or not member.front_shiny_url:
            continue
        key = f'c{member.id}'
        g.profile_members[key] = member
        choices.append((key, name.replace('-', ' ').title()))
        added.add(name)
    return choices


def avatar_info(value):
    from flask import g
    from app.models import Catch, db

    if value and value.startswith('c') and value[1:].isdigit() and value.isascii():
        member = getattr(g, 'profile_members', {}).get(value) or db.session.get(Catch, int(value[1:]))
        if member and member.front_shiny_url:
            return member.pokemon_name, member.front_shiny_url
    name = avatar_name(value)
    return name, f'https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{PORTRAITS[name]}.png'
