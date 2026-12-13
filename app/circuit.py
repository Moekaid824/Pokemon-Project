"""Competition rules, replay frames and trainer-owned collection transfers."""
from secrets import choice
from .training import account
from .league import journal
from .models import db, Trade
from .arena import resolve, choose
from copy import deepcopy

VENUES = ('Harbor', 'Aurora', 'Ember')
GYMS = {
    'Harbor': ('Captain Finn','Medium','Defense +10%','Tide'),
    'Aurora': ('Sage Lux','Hard','HP +10%','Prism'),
    'Ember': ('Ranger Sol','Expert','Attack +10%','Flare'),
}
TITLES = ('Rookie','Explorer','Strategist','Trailblazer','Ace')


def portrait(data, member):
    return data.get('pictures',{}).get(member.pokemon_name) or member.front_shiny_url


def available(user, data, give, get):
    return give in data['box'] and get not in data['box'] and not user.caught_pokemon.filter_by(pokemon_name=get).first()


def trade_pair(sender, receiver, offered, wanted, exchange=False):
    a,b=journal(sender),journal(receiver)
    if (sender.id==receiver.id or offered==wanted or not available(sender,a,offered,wanted)
        or not available(receiver,b,wanted,offered)):
        return False
    if not exchange:
        return True
    for key in ('xp','pictures','variants'):
        left,right=a.setdefault(key,{}),b.setdefault(key,{})
        value,other=left.pop(offered,None),right.pop(wanted,None)
        if other is not None:
            left[wanted]=other
        if value is not None:
            right[offered]=value
    for trainer, data, give, get in ((sender,a,offered,wanted),(receiver,b,wanted,offered)):
        data['box'].remove(give)
        data['box'].append(get)
        for key in ('seen','owned'):
            data[key]=sorted(set(data[key])|{get})
        trainer.progress=data
    return True


def retire_offers(uid,name):
    for row in Trade.query.filter(Trade.status=='pending', db.or_(
        db.and_(Trade.sender==uid,Trade.offered==name),
        db.and_(Trade.receiver==uid,Trade.wanted==name))):
        row.status='expired'


def snapshot(state, text):
    if 'frames' not in state:
        return
    teams=[[[p['name'],p['hp'],p['maximum'],p.get('status',''),bool(p.get('guard'))]
            for p in team] for team in state['teams']]
    state['frames'].append(dict(teams=teams, text=text, potions=list(state['potions'])))


def other_semifinal(team):
    # Two AI coaches contest the second bracket using the same damage rules.
    practice=dict(teams=[deepcopy(team),deepcopy(team[::-1])],potions=[1,1],
                  round=1,turn=0,log=[],difficulty='Hard')
    for _ in range(200):
        if resolve(practice,choose(practice)):
            return 1-practice['turn']
    return int(sum(p['hp'] for p in practice['teams'][1])>sum(p['hp'] for p in practice['teams'][0]))


def prepare(state,user,event,venue):
    data=account(user)
    state.update(venue=venue if venue in VENUES else data.get('venue','Harbor'),frames=[],event_mode=event)
    rivals=state['teams'][1]
    if event in GYMS:
        leader,_,_,badge=GYMS[event]
        state.update(coach=leader,venue=event,badge=badge)
        stat={'Harbor':'defense','Aurora':'maximum','Ember':'attack'}[event]
        for p in rivals:
            p[stat]=round(p[stat]*1.1)
            p['hp']=p['maximum']
    elif event=='Crown':
        state.update(coach='Champion Iris Vale',stage='Championship',venue='Aurora')
        state['potions'][1]=3
        for p in rivals:
            p['maximum'] = p['hp'] = round(1.1*p['maximum'])
    elif event=='Cup':
        rival=data.get('finalist')
        state.update(coach=rival or 'Scout Vale',stage='Final' if rival else 'Semifinal',
                     finalist=rival or ('Arden','Indigo')[other_semifinal(rivals)])
    snapshot(state,'Opening lineup')


def honor(state,user,won):
    data=account(user)
    mode=state.get('event_mode')
    if mode in GYMS and won:
        data['gym_badges']=sorted(set(data.get('gym_badges',[]))|{state['badge']})
    if mode=='Crown' and won:
        data['title']='Champion'
        data['championships']=data.get('championships',0)+1
    if mode=='Cup':
        if state['stage']=='Final':
            data.pop('finalist',None)
            if won:
                data['cups']=data.get('cups',0)+1
        elif won:
            data['finalist']=state['finalist']
    user.progress=data
