"""Unranked expeditions. Only the first clear of each stop pays coins."""
from secrets import choice, randbelow
from .arena import TYPES, moves, play

# Map coordinates are percentages of the illustrated coastline.
REGIONS = ['The Ember Coast', 'Moonlit Isles', 'Skyfall Range']
BOSSES = ['Cinder Guardian', 'Lunar Guardian', 'Sky Guardian']
STOPS = [
    ('Fern Hollow', 'Grass · Bug', 'grass bug', 18, 69, 65),
    ('Glasswater Bay', 'Water · Ice', 'water ice', 41, 33, 80),
    ('Copper Ridge', 'Rock · Ground', 'rock ground', 65, 64, 95),
    ('Cinder Peak', 'Fire · Dragon', 'fire dragon', 83, 23, 110),
    ('Mist Shore', 'Water · Ghost', 'water ghost', 17, 32, 90),
    ('Dusk Grove', 'Dark · Grass', 'dark grass', 37, 68, 100),
    ('Moon Lake', 'Fairy · Psychic', 'fairy psychic', 61, 28, 110),
    ('Starfall', 'Ice · Dark', 'ice dark', 83, 61, 120),
    ('High Pass', 'Ground · Fighting', 'ground fighting', 17, 68, 105),
    ('Wind Spire', 'Flying · Normal', 'flying normal', 38, 28, 115),
    ('Iron Vale', 'Steel · Electric', 'steel electric', 61, 63, 125),
    ('Sky Crown', 'Dragon · Flying', 'dragon flying', 83, 25, 135),
]


def candidates(index, owned):
    kinds = set(STOPS[index][2].split())
    return [n for n, types in TYPES.items() if kinds.intersection(types) and n not in owned
            and '-' not in n and n.isalpha()]


def begin(index, team, info, boss=False):
    name = info['pokemon_name']
    scale = STOPS[index][-1] + (25 if boss else 0)
    def stat(key):
        return max(1, (info[key+'_stat'] or 1)*scale//100)
    wild = dict(name=name.title(), sprite=info['front_shiny_url'], types=TYPES.get(name, []),
                hp=stat('hp'), maximum=stat('hp'), defense=stat('defense'), attack=stat('attack'))
    return dict(boss=boss, index=index, info=info, party=True, teams=[team,[wild]], round=1, turn=0, log=[])


def odds(game):
    foe = game['teams'][1][0]
    hp, total = foe['hp'], foe['maximum']
    if hp == total:
        return 0
    return 100 if hp*4 <= total else 25 + 80*(total-hp)//total


def advance(game, action, item=None):
    lead, foe = [side[0] for side in game['teams']]
    if action == 'catch' and odds(game) and not game.get('boss'):
        chance = 100 if item == 'snare' else odds(game) + (20 if item == 'net' else 0)
        if randbelow(100) < chance:
            return 'caught'
        game['log'].insert(0, 'The catch failed!')
        game['turn'] = 1
        game['round'] += 1
    elif action == 'salve':
        amount = min(30,lead['maximum']-lead['hp'])
        if amount <= 0 or lead['hp'] <= 0:
            raise ValueError
        lead['hp'] += amount
        game['event'] = dict(effect='heal')
        game['log'].insert(0, f"{lead['name']} recovered {amount} HP.")
        game['turn'] = 1
        game['round'] += 1
    elif action.startswith('swap-'):
        play(game, action)
    elif action in moves(lead, foe):
        if play(game, action):
            return 'won'
    else:
        raise ValueError
    game['player_effect'] = 'throw' if action=='catch' else game['event']['effect']
    replies = [k for k,m in moves(foe, lead).items() if m['factor']]
    if play(game, choice(replies)):
        return 'lost'
    return 'active'
