from copy import deepcopy
import json
from pathlib import Path

PATHS = json.loads(Path(__file__).with_name('paths.json').read_text())
ITEMS = {
    'salve': ('Field salve', 12, 'Restore up to 30 HP to your active teammate in Adventure. Uses one turn.'),
    'net': ('Trail net', 10, 'Adds 20 percentage points to one wild catch attempt.'),
    'snare': ('Star snare', 25, 'Guarantees one wild catch after you deal damage.'),
    'stone': ('Evolution stone', 55, 'Evolve an eligible level 2 member early. Level 3 evolutions stay free.'),
    'reserve': ('Extra potion', 30, 'Adds one potion to your next match. Up to three in storage.'),
    'kit': ('Training kit', 65, 'Permanent +2 attack and defense for the team. Up to three upgrades.'),
}


def account(user):
    data = deepcopy(user.progress or dict(coins=50, reserve=0, kit=0, xp={}, order=[]))
    for key in ITEMS:
        data.setdefault(key, 0)
    return data


def lineup(user):
    order = account(user)['order']
    return sorted(user.caught_pokemon.all(), key=lambda p: (
        order.index(p.pokemon_name) if p.pokemon_name in order else len(order), p.id))


def training(p, data):
    name = p.pokemon_name
    xp = data['xp'].get(name, 0)
    level = min(20, 1 + xp//50)
    bonus = 2*(level-1 + data['kit'])
    return dict(level=level, xp=xp, bonus=bonus, paths=PATHS.get(name, []),
                hp=max(1,p.hp_stat or 1)+3*(level-1),
                attack=(p.attack_stat or 1)+bonus, defense=(p.defense_stat or 1)+bonus)


def supply(user):
    data = account(user)
    if data['reserve']:
        data['reserve'] -= 1
        user.progress = data
        return 3
    return 2


def award(user, team, won, solo):
    coins, xp = ((15, 25) if solo else (40, 50)) if won else (0, 10)
    data = account(user)
    data['coins'] += coins
    for member in team:
        name = member['name'].lower()
        data['xp'][name] = min(950, data['xp'].get(name, 0) + xp)
    user.progress = data
    return f'+{coins} coins · +{xp} XP per team member'
