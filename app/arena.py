"""Rules for the League's alternating-turn format."""
from pathlib import Path
import json
from math import prod
from secrets import randbelow
from .training import lineup, account, training

DATA = Path(__file__).parent
TYPES = json.loads((DATA / 'typing_data.json').read_text())
CHART = json.loads((DATA / 'multipliers.json').read_text())


def roster(trainer):
    data = account(trainer)
    team = []
    for p in lineup(trainer):
        stats = training(p,data)
        team.append(dict(name=p.pokemon_name.title(), sprite=data.get('pictures',{}).get(p.pokemon_name) or p.front_shiny_url,
                         types=TYPES.get(p.pokemon_name, []), hp=stats['hp'],
                         maximum=stats['hp'], attack=stats['attack'],
                         defense=stats['defense'], level=stats['level']))
    return team


# Original move names and balancing for this project's League format.
ELEMENTS = {
    'normal':'Echo', 'fire':'Cinder', 'water':'Tidal', 'electric':'Volt',
    'grass':'Briar', 'ice':'Frost', 'fighting':'Iron', 'poison':'Venom',
    'ground':'Dune', 'flying':'Gale', 'psychic':'Mind', 'bug':'Silk',
    'rock':'Crag', 'ghost':'Veil', 'dragon':'Drake', 'dark':'Dusk',
    'steel':'Alloy', 'fairy':'Prism',
}
# Each row supplies four original actions and a signature power / accuracy tradeoff.
LOADOUTS = {
    'Pikachu': ('Zip Step', 'Circuit Snap', 'Dynamo Dash', 'Coil Guard', 1.35, 85),
    'Snorlax': ('Lazy Bump', 'Dream Echo', 'Midnight Rumble', 'Pillow Block', 1.65, 68),
    'Mewtwo': ('Mind Flick', 'Focus Lens', 'Orbit Collapse', 'Aura Shell', 1.55, 72),
    'Charizard': ('Wing Clip', 'Ember Trail', 'Sky Furnace', 'Scale Cover', 1.45, 78),
    'Gengar': ('Shade Tap', 'Hollow Bell', 'Phantom Loop', 'Haze Screen', 1.6, 70),
    'Muk': ('Goo Jab', 'Venom Arc', 'Sludge Spiral', 'Gel Shield', 1.5, 75),
    'Raichu': ('Tail Feint', 'Current Wave', 'Storm Circuit', 'Static Shroud', 1.4, 82),
    'Ditto': ('Soft Bounce', 'Ripple Tap', 'Mirror Ripple', 'Flex Guard', 1.3, 88),
    'Slowpoke': ('Drowsy Tap', 'Foam Curl', 'Daydream Tide', 'Calm Shell', 1.45, 78),
    'Lugia': ('Swift Wing', 'Mind Wake', 'Tempest Choir', 'Wind Cover', 1.55, 72),
}


def moves(actor, target):
    """Compute legal actions and their previews from the same server-side values."""
    kinds = actor['types'] or ['neutral']
    primary, secondary = kinds[0], kinds[-1]
    prefix = ELEMENTS.get(primary, 'Pulse')
    suffix = ['Cascade', 'Surge', 'Burst', 'Vortex'][actor['attack'] % 4]
    jab, focus, signature, guard, force, aim = LOADOUTS.get(actor['name'], (
        'Quick jab', prefix+' Arc', f'{prefix} {suffix}', 'Brace & tap', 1.50, 75))
    base = 10 + 30 * actor['attack'] / (target['defense'] + 50)
    options = {}
    for key, label, kind, power, accuracy, crit in [
        ('strike', jab, 'neutral', .90, 100, 5),
        ('focus', focus, primary, 1, 95, 20),
        ('burst', signature, secondary, force, aim, 10),
        ('guard', guard, 'neutral', .45, 100, 0),
    ]:
        factor = prod(CHART.get(kind, {}).get(t, 1) for t in target['types'])
        damage = base * power * factor
        if kind == actor.get('weather_type'):
            damage *= 1.15
        if actor.get('status')=='Burn':
            damage *= .75
        if actor.get('status')=='Paralysis':
            accuracy -= 20
        if target.get('maximum'):
            cap = {'strike': .50, 'focus': .55, 'burst': .65, 'guard': .30}[key]
            damage = min(damage, max(1, int(target['maximum'] * cap)))
        if target.get('guard'):
            damage *= .5
        options[key] = dict(status=STATUS.get(kind),label=label, kind=kind, factor=factor, accuracy=accuracy,
                            crit=crit, damage=max(1, round(damage)) if factor else 0)
    return options


def play(state, action):
    """Resolve a submitted turn against the saved snapshot, including pre-upgrade games."""
    side = state['turn']
    team, enemies = state['teams'][side], state['teams'][1-side]
    actor, target = team[0], enemies[0]
    potions = state.setdefault('potions', [2, 2])
    event = dict(side=side, effect='swap', amount=0, critical=False)
    if action=='rest' and actor.get('status') in ('Sleep','Freeze'):
        event.update(effect='rest')
        detail = f"{actor['name']} recovered from {actor['status']}."
    elif action.startswith('swap-'):
        index = int(action[5:])
        if not 0 < index < len(team) or team[index]['hp'] <= 0:
            raise ValueError
        team[0], team[index] = team[index], team[0]
        detail = f"{team[0]['name']} replaced {actor['name']}."
    elif action == 'potion':
        amount = min(35, actor['maximum'] - actor['hp'])
        if not potions[side] or amount <= 0:
            raise ValueError
        actor['hp'] += amount
        potions[side] -= 1
        event.update(effect='heal', amount=amount)
        detail = f"{actor['name']} recovered {amount} HP."
    else:
        move = moves(actor, target).get(action)
        if not move or not move['factor']:
            raise ValueError
        detail = f"{actor['name']} used {move['label']}."
        if randbelow(100) >= move['accuracy']:
            event.update(effect='miss')
            detail += ' Missed!'
        else:
            critical = randbelow(100) < move['crit']
            damage = min(target['hp'], round(move['damage'] * (1.5 if critical else 1)))
            if target.get('maximum'):
                damage = min(damage, max(1, int(target['maximum']*(.375 if target.get('guard') else .75))))
            target['hp'] -= damage
            event.update(effect='hit', amount=damage, critical=critical, kind=move['kind'])
            if critical:
                detail += ' Critical hit!'
            detail += f" {target['name']} lost {damage} HP."
            if action == 'guard':
                actor['guard'] = True
                detail += ' Guard up.'
            if not target['hp']:
                event['knockout'] = True
                detail += f" {target['name']} fainted."
                enemies.sort(key=lambda p: p['hp'] == 0)
    target.pop('guard', None)
    state['event'] = event
    state['log'] = [f"{state['round']} · {detail}", *state['log'][:5]]
    state['round'] += 1
    state['turn'] = 1-side
    return not enemies[0]['hp']


def records(users, battles):
    board = {u.id: dict(id=u.id, avatar=u.avatar or '🦊', name=u.first_name, wins=0, losses=0, draws=0) for u in users}
    for b in battles:
        if None in (b.attacker_score, b.defender_score):
            continue
        for uid, ours, theirs in [(b.attacker_id, b.attacker_score, b.defender_score),
                                  (b.defender_id, b.defender_score, b.attacker_score)]:
            if uid in board:
                board[uid]['wins' if ours > theirs else 'losses' if ours < theirs else 'draws'] += 1
    return sorted(board.values(), key=lambda x: (-x['wins'], -x['draws'], x['losses'], x['id']))

STATUS = {'poison':'Poison', 'fire':'Burn', 'electric':'Paralysis', 'ice':'Freeze',
          'grass':'Sleep', 'psychic':'Sleep', 'ghost':'Sleep', 'water':'Freeze',
          'flying':'Paralysis', 'dragon':'Burn', 'bug':'Poison'}


def choose(state):
    """Prefer a certain knockout, otherwise compare expected damage and recovery."""
    side = state['turn']
    actor, target = [state['teams'][i][0] for i in (side,1-side)]
    options = moves(actor,target)
    mode = state.get('difficulty', 'Medium')
    if mode == 'Easy':
        return ('strike','guard')[randbelow(2)]
    if options['strike']['damage'] >= target['hp']:
        return 'strike'
    if mode == 'Expert' and state.get('last_switch', -10) < state['round'] - 4:
        choices = [(i,p) for i,p in enumerate(state['teams'][side]) if i and p['hp']]
        if choices:
            def advantage(p):
                return max(m['damage'] for m in moves(p,target).values()) - max(
                    m['damage'] for m in moves(target,p).values())
            i, best = max(choices,key=lambda pair:advantage(pair[1]))
            if actor.get('status') in ('Sleep','Freeze') or advantage(best)>advantage(actor)+16:
                state['last_switch']=state['round']
                return f'swap-{i}'
    if mode == 'Medium' and randbelow(100)<25:
        return 'strike'
    threshold = .35 if mode=='Medium' else .48
    if actor['hp'] < actor['maximum']*threshold and state['potions'][side] and actor['maximum']-actor['hp'] >= 20:
        return 'potion'
    def score(k):
        m = options[k]
        bonus = 4 if mode in ('Hard','Expert') and m['status'] and not target.get('status') and m['factor'] else 0
        return (min(m['damage'],target['hp'])+bonus)*m['accuracy']*(1+m['crit']/200)
    return max(options,key=score)


def resolve(state, action):
    """Apply a temporary condition once per active turn. Bench turns pause it."""
    side = state['turn']
    actor = state['teams'][side][0]
    target = state['teams'][1-side][0]
    status = actor.get('status')
    blocked = status in ('Sleep','Freeze') and not action.startswith('swap-')
    if blocked:
        action = 'rest'
    ended = play(state,action)
    text = []
    if status:
        if status=='Poison' and actor['hp']>1:
            loss = min(actor['hp']-1,max(1,actor['maximum']//10))
            actor['hp'] -= loss
            actor['taken']=actor.get('taken',0)+loss
            text.append(f'Poison cost {loss} HP.')
        actor['left'] -= 1
        if not actor['left']:
            actor.pop('status')
    ev = state['event']
    if ev['effect']=='hit':
        actor['dealt']=actor.get('dealt',0)+ev['amount']
        target['taken']=target.get('taken',0)+ev['amount']
        actor['kos']=actor.get('kos',0)+int(not target['hp'])
    if ev['effect']=='hit' and target['hp'] and not target.get('status'):
        effect = STATUS.get(ev.get('kind'))
        if effect and randbelow(100)<30:
            target.update(status=effect,left=1 if effect in ('Sleep','Freeze') else 2)
            text.append(f"{target['name']} · {effect}.")
    if text:
        state['log'][0] += ' '+' '.join(text)
    return ended
