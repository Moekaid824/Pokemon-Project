"""Trainer records, practice opponents and match summaries."""
from datetime import datetime, timezone
from secrets import SystemRandom

from .arena import TYPES
from .models import Catch, Duel
from .training import account

DIFFICULTIES = ('Easy', 'Medium', 'Hard', 'Expert')
rng = SystemRandom()


def today():
    return datetime.now(timezone.utc).date().isoformat()


def journal(user):
    data = account(user)
    active = [p.pokemon_name for p in user.caught_pokemon]
    data.setdefault('box', [])
    data['owned'] = sorted(set(data.get('owned', [])) | set(active) | set(data['box']) | set(data['xp']))
    data['seen'] = sorted(set(data.get('seen', [])) | set(data['owned']))
    return data


def discover(user, names, caught=False):
    data = journal(user)
    data['seen'] = sorted(set(data['seen']).union(names))
    if caught:
        data['owned'] = sorted(set(data['owned']).union(names))
    user.progress = data


def trainer_card(user):
    data = journal(user)
    rows = Duel.query.filter((Duel.challenger == user.id) | (Duel.recipient == user.id),
                             Duel.status == 'finished').all()
    wins = solo = expert = live = 0
    for row in rows:
        scores = row.state.get('scores')
        side = int(row.challenger != user.id)
        if scores and scores[side] > scores[1-side]:
            wins += 1
            live += int(not row.state.get('solo'))
            if row.state.get('event_mode','Practice') != 'Practice':
                continue
            solo += int(row.state.get('solo', False))
            expert += int(row.state.get('difficulty') == 'Expert')
    xp = 10*len(data['owned']) + 20*len(rows) + 30*wins
    badges = [('First catch', 'Collect 1 species', bool(data['owned'])),
              ('Scout', 'See 10 species', len(data['seen']) >= 10),
              ('Collector', 'Collect 10 species', len(data['owned']) >= 10),
              ('Practice ace', 'Beat Nova', solo > 0),
              ('Rival', 'Win a live match', live > 0),
              ('Expert', 'Beat Nova on Expert', expert > 0)]
    return dict(xp=xp, level=1+xp//100, badges=badges, coins=data['coins'],
                claimed=data.get('claim') == today(), seen=len(data['seen']), owned=len(data['owned']))


def opponents_for(team, difficulty):
    """Sample the local species cache without exposing trainer IDs or their progress."""
    pool = {c.pokemon_name:c for c in Catch.query.all() if c.pokemon_name and c.hp_stat}
    names = rng.sample(sorted(pool), len(team))
    # Include a different species whenever the cache offers one.
    active = {p['name'].lower() for p in team}
    extra = sorted(set(pool)-active)
    if extra and set(names)==active:
        names[0] = rng.choice(extra)
    if len(team)>1 and names==[p['name'].lower() for p in team]:
        names.reverse()
    result = []
    scale = dict(Easy=.78, Medium=1, Hard=1.06, Expert=1.12)[difficulty]
    for name, rival in zip(names, team):
        c = pool[name]
        # Blend the sampled stats with the player's stats to keep small teams competitive.
        def scaled(base, key):
            return max(1, round((.6*base+.4*rival[key])*scale))
        hp = scaled(c.hp_stat,'maximum')
        result.append(dict(name=name.title(), sprite=c.front_shiny_url, types=TYPES.get(name, []),
                           maximum=hp, hp=hp, attack=scaled(c.attack_stat or 1,'attack'),
                           defense=scaled(c.defense_stat or 1,'defense'),level=rival.get('level',1)))
    return result


def report(duel, side):
    if not duel or 'scores' not in duel.state:
        return None
    game = duel.state
    team = game['teams'][side]
    mvp = max(team,key=lambda p:(p.get('kos',0),p.get('dealt',0)))
    total = lambda key: sum(p.get(key,0) for p in team)
    return dict(mode=game.get('event_mode','Practice'),turns=game['round']-1, dealt=total('dealt'), taken=total('taken'),
                kos=total('kos'), mvp=mvp['name'] if total('dealt') else '—',
                tracked=game.get('tracking',False), difficulty=game.get('difficulty','Classic'),
                scores=game['scores'], status=duel.status, id=duel.id)


# Daily tasks use the same UTC boundary as the daily login reward.
QUESTS = {
    'finish': ('Finish a match', 1, 3),
    'kos': ('Score three knockouts', 3, 5),
    'gym': ('Win a gym match', 1, 7),
}


def quest_log(data):
    log = data.get('quests', {})
    return log if log.get('date') == today() else {'date': today(), 'claimed': []}


def track_match(user, state, side):
    from .circuit import GYMS
    data = account(user)
    log = quest_log(data)
    counts = dict(finish=1, kos=sum(p.get('kos', 0) for p in state['teams'][side]),
                  gym=int(state.get('event_mode') in GYMS and state['scores'][side] > state['scores'][1-side]))
    for key, amount in counts.items():
        log[key] = min(QUESTS[key][1], log.get(key, 0) + amount)
    data['quests'] = log
    user.progress = data
