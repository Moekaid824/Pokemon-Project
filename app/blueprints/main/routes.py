import re
import secrets
import time
from copy import deepcopy
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from app.arena import TYPES, roster, moves, resolve, choose, records
from app.training import account, lineup, training, supply, award, ITEMS
from app.models import Duel, Seat, Trade
from app.circuit import GYMS, VENUES, TITLES, snapshot, prepare, honor, trade_pair, retire_offers, portrait
from flask import abort, session, current_app
from app.league import QUESTS, quest_log, track_match
from app.league import (DIFFICULTIES, discover, journal, opponents_for,
                        report, today, trainer_card)

import requests
from sqlalchemy.orm import joinedload
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm

from . import main
from app.blueprints.auth.forms import PokemonForm, BattleForm
from app.models import User, Catch, Battle, db, pokemon_team

TEAM_LIMIT = 5


def opponents():
    return User.query.filter(User.id != current_user.id, User.caught_pokemon.any()).all()


@main.get('/guide')
def guide():
    return render_template('guide.html')


@main.route('/')
@login_required
def home():
    return render_template('home.html', tasks=QUESTS, daily_log=quest_log(account(current_user)), users=opponents(), team=lineup(current_user), card=trainer_card(current_user), form=FlaskForm())


def fetch_species(name):
    """Fetch and normalize the same species data for gameplay and demo lineups."""
    response = requests.get(f'https://pokeapi.co/api/v2/pokemon/{name}/', timeout=8)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    data = response.json()
    stats = {item['stat']['name']: item['base_stat'] for item in data['stats']}
    return dict(pokemon_name=data['name'],
                ability_name=data['abilities'][0]['ability']['name'],
                base_experience=data['base_experience'],
                front_shiny_url=data['sprites'].get('front_default') or data['sprites'].get('front_shiny'),
                shiny=data['sprites'].get('front_shiny'),
                attack_stat=stats['attack'], hp_stat=stats['hp'], defense_stat=stats['defense'])


LOOKUP_ERRORS = (requests.RequestException, ValueError, TypeError, KeyError, IndexError, AttributeError)


def lookup(name):
    name = name.strip().lower()
    if not re.fullmatch(r'[a-z0-9-]+', name):
        flash('Enter a Pokémon name or number.', 'warning')
        return
    try:
        info = fetch_species(name)
        if not info:
            flash('No Pokémon found with that name or number.', 'warning')
        return info
    except LOOKUP_ERRORS:
        if current_app.config.get('DEMO'):
            fallback = current_app.config['SAMPLE_LOOKUP'](name)
            if fallback:
                flash('PokéAPI unavailable. Using demo stats and a type emblem.', 'warning')
                return fallback
        flash('Could not load Pokémon data. Please try again.', 'danger')


@main.route('/pokemon', methods=['GET', 'POST'])
@login_required
def pokemon():
    form = PokemonForm()
    if request.form.get('encounter') and FlaskForm().validate_on_submit():
        info = lookup(str(secrets.randbelow(1025) + 1))
    else:
        info = lookup(form.name.data) if form.validate_on_submit() else None
    if info:
        variant='Standard'
        if request.form.get('encounter'):
            roll=secrets.randbelow(100)
            if roll<5 and info['shiny']:
                variant='Shiny'
                info['front_shiny_url']=info['shiny']
            elif roll<20:
                variant='Rare'
        info['variant']=variant
        session['find']=[current_user.id,info['pokemon_name'],variant]
        progress=account(current_user)
        progress.setdefault('seen_art',{})[info['pokemon_name']]=info['front_shiny_url']
        current_user.progress=progress
        discover(current_user, [info['pokemon_name']])
        db.session.commit()
    return render_template('pokemon.html', form=form, pokemon_info=info)


@main.post('/caught_pokemon/<pokename>')
@login_required
def caught_pokemon(pokename):
    if not FlaskForm().validate_on_submit():
        return 'Invalid form', 400
    team = current_user.caught_pokemon.all()
    if info := lookup(pokename):
        name = info['pokemon_name']
        data = journal(current_user)
        found=session.pop('find',None)
        variant=found[2] if found and found[:2]==[current_user.id,name] else 'Standard'
        if name in data['box']:
            flash('Already in storage. Open your collection to add it to the team.', 'warning')
        elif any(member.pokemon_name == name for member in team):
            flash(f'{name.title()} is already on your team.', 'warning')
        else:
            member = Catch.query.filter_by(pokemon_name=name).first()
            if member is None:
                member = Catch()
                member.from_dict(info)
            db.session.add(member)
            data.setdefault('variants',{})[name]=variant
            data.setdefault('pictures',{})[name]=info['shiny'] if variant=='Shiny' else info['front_shiny_url']
            if variant!='Standard':
                data['coins']+=10
                flash(f'{variant} catch · +10 coins!', 'success')
            current_user.progress=data
            discover(current_user, [name], caught=True)
            if len(team) >= TEAM_LIMIT:
                data=account(current_user)
                data['box'].append(name)
                current_user.progress=data
                flash(f'Your team already has five Pokémon. Caught {name.title()} and sent it to storage.', 'success')
            else:
                current_user.caught_pokemon.append(member)
                flash(f'Caught {name.title()}!', 'success')
            db.session.commit()
    return redirect(url_for('main.pokemon'))


@main.route('/team', methods=['GET', 'POST'])
@login_required
def team():
    form = FlaskForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            return 'Invalid form', 400
        member_id = request.form.get('remove_pokemon', type=int)
        member=next((p for p in lineup(current_user) if p.id==member_id),None)
        if not member:
            return 'Not on team',404
        data=journal(current_user)
        data['box'].append(member.pokemon_name)
        data['order']=[p.pokemon_name for p in lineup(current_user) if p.id!=member_id]
        current_user.progress=data
        # Remove all matching links, including duplicate catches in older databases.
        removed = db.session.execute(pokemon_team.delete().where(
            pokemon_team.c.owner_id == current_user.id, pokemon_team.c.pokemon_id == member_id))
        db.session.commit()
        if removed.rowcount:
            flash('Moved to storage. Your XP is saved.', 'success')
        return redirect(url_for('main.team'))
    team=lineup(current_user)
    data=account(current_user)
    return render_template('pokemon_teams.html', team=team, form=form, wallet=data,
                           move_sets={p['name'].lower():moves(p,dict(types=[],defense=50)) for p in roster(current_user)},
                           stats={p.id:training(p,data) for p in team})


def my_battles():
    return Battle.query.filter(
        (Battle.attacker_id == current_user.id) | (Battle.defender_id == current_user.id)
    ).order_by(Battle.id.desc())


def results():
    rows = my_battles().options(joinedload(Battle.attacker), joinedload(Battle.defender)).limit(20).all()
    history = []
    duels = {d.result_id: d.status for d in Duel.query.filter(
        Duel.result_id.in_([b.id for b in rows])).all()}
    for match in rows:
        started = match.attacker_id == current_user.id
        rival = match.defender if started else match.attacker
        ours, theirs = match.attacker_score, match.defender_score
        if not started:
            ours, theirs = theirs, ours
        outcome = 'Score unavailable'
        if None not in (ours, theirs):
            outcome = 'Draw' if ours == theirs else ('You won' if ours > theirs else 'You lost')
        history.append(dict(id=match.id, rival=f'{rival.first_name} #{rival.id}' if rival else 'Former trainer',
                            ours=ours, theirs=theirs, outcome=outcome, started=started, mode=duels.get(match.id)))
    return history


@main.after_app_request
def private_pages(response):
    if request.endpoint != 'static':
        response.cache_control.no_store = True
    return response


def last_duel():
    uid = current_user.id
    return Duel.query.filter((Duel.challenger == uid) | (Duel.recipient == uid)).order_by(Duel.id.desc()).first()


def expired(duel):
    return duel and duel.status == 'pending' and time.time() - duel.updated >= 300


def revision(duel):
    if not duel:
        return '0'
    return f'{duel.id}-{duel.version}' + ('-expired' if expired(duel) else '')


def signal(duel):
    if not duel:
        return '0', ''
    side = user_side(duel)
    rival = db.session.get(User, duel.challenger if side else duel.recipient).first_name
    if duel.state.get('solo'):
        rival=duel.state.get('coach','Coach Nova')
    if expired(duel):
        message = 'Challenge expired'
    elif duel.status == 'pending':
        message = f'{rival} challenged you' if side else f'Waiting for {rival}'
    elif duel.status == 'active':
        message = f'Your turn against {rival}' if side == duel.state['turn'] else f"Waiting for {rival} to move"
    elif duel.state.get('solo'):
        a,b=duel.state['scores']
        message=f'You {"won" if a>b else "lost"} against {rival} · {a} : {b}'
    elif duel.result_id:
        match = db.session.get(Battle, duel.result_id)
        a, b = match.attacker_score, match.defender_score
        if side:
            a, b = b, a
        message = f'You {"won" if a > b else "lost"} against {rival} · {a} : {b}'
    else:
        message = f'Challenge {duel.status}'
    return revision(duel), message


@main.app_context_processor
def battle_context():
    if not current_user.is_authenticated:
        return {}
    duel = last_duel()
    token, message = signal(duel)
    return dict(signout_form=FlaskForm(), progress=account(current_user), portrait=portrait, token=token, message=message, duel=duel, types=TYPES,
                ongoing=bool(duel and not expired(duel) and duel.status in ('pending','active')),
                history=results() if request.endpoint in ('main.battle','main.home') else [])


@main.get('/battle/results')
@login_required
def battle_results():
    duel = last_duel()
    token = revision(duel)
    if token == request.args.get('after'):
        return '', 204
    return dict(token=token, message=signal(duel)[1], history=results())


@main.get('/standings')
@login_required
def standings():
    board = records(User.query.all(), Battle.query.all())
    return render_template('standings.html', board=board,
                           mine=next(r for r in board if r['id'] == current_user.id))


def release(duel, status):
    duel.status = status
    Seat.query.filter_by(duel_id=duel.id).delete()


def challenge(opponent):
    now = int(time.time())
    for uid in (current_user.id, opponent.id):
        seat = db.session.get(Seat, uid)
        if seat:
            existing = db.session.get(Duel, seat.duel_id)
            if existing.status == 'pending' and now - existing.updated >= 300:
                release(existing, 'expired')
            else:
                flash('One trainer already has a challenge or match in progress.', 'warning')
                return
    duel = Duel(challenger=current_user.id, recipient=opponent.id, updated=now)
    db.session.add(duel)
    db.session.flush()
    db.session.add_all([Seat(trainer_id=uid, duel_id=duel.id) for uid in (current_user.id, opponent.id)])
    db.session.commit()


@main.route('/battle', methods=['GET', 'POST'])
@login_required
def battle():
    trainers = {user.id: user for user in opponents()}
    form = BattleForm(defender_id=request.args.get('user_id', type=int))
    form.defender_id.choices = [(uid, f'{user.first_name} #{uid}') for uid, user in trainers.items()]
    ready = current_user.caught_pokemon.first() is not None
    if request.method == 'POST':
        if ready and form.validate_on_submit():
            try:
                challenge(trainers[form.defender_id.data])
            except (IntegrityError, StaleDataError):
                db.session.rollback()
                flash('A challenge changed. Check the arena.', 'warning')
        else:
            flash('Check both teams and try again.', 'warning')
        return redirect(url_for('main.battle'))
    duel = last_duel()
    side = user_side(duel) if duel else 0
    rival = db.session.get(User, duel.challenger if side else duel.recipient) if duel else None
    options = {}
    if duel and duel.status == 'active':
        teams = duel.state['teams']
        options = moves(teams[side][0], teams[1-side][0])
    result = db.session.get(Battle, duel.result_id) if duel and duel.result_id else None
    won = bool(result and ((result.attacker_score > result.defender_score) != bool(side)))
    if duel and duel.state.get('solo'):
        rival=dict(first_name=duel.state.get('coach','Coach Nova'),avatar='🤖')
        if 'scores' in duel.state:
            a,b=duel.state['scores']
            won=a>b
    practice_rows = Duel.query.filter_by(challenger=current_user.id,recipient=current_user.id).filter(
        Duel.status.in_(['finished','forfeit'])).order_by(Duel.id.desc()).limit(20)
    logs = [report(row,0) for row in practice_rows] if not duel or duel.status!='active' else []
    return render_template('battle.html', summary=report(duel,side), solos=logs, modes=DIFFICULTIES, won=won, server_time=time.time(), form=form, ready=ready, side=side, rival=rival,
                           options=options)


def finish(duel, state, surrender):
    scores = [sum(p['hp'] for p in team) for team in state['teams']]
    if surrender is not None:
        scores[surrender] = 0
    solo=state.get('solo',False)
    rewards=[]
    for i,uid in enumerate([duel.challenger] if solo else [duel.challenger,duel.recipient]):
        rewards.append(award(db.session.get(User,uid),state['teams'][i],scores[i]>scores[1-i],solo)
                       if surrender is None else 'No rewards for forfeits')
    if solo:
        honor(state,db.session.get(User,duel.challenger),scores[0]>scores[1])
    if surrender is not None:
        snapshot(state,'Forfeit · '+('Challenger' if surrender==0 else 'Opponent')+' withdrew.')
    state.update(scores=scores,rewards=rewards)
    if surrender is None:
        for side, uid in enumerate([duel.challenger] if solo else [duel.challenger,duel.recipient]):
            track_match(db.session.get(User,uid), state, side)
    duel.state=state
    if solo:
        release(duel,'forfeit' if surrender is not None else 'finished')
        return
    result = Battle(attacker_id=duel.challenger, defender_id=duel.recipient,
                    attacker_score=scores[0], defender_score=scores[1])
    db.session.add(result)
    db.session.flush()
    duel.result_id = result.id
    release(duel, 'forfeit' if surrender is not None else 'finished')


def apply_action(duel, action):
    side = user_side(duel)
    now = int(time.time())
    if duel.status == 'pending':
        if now - duel.updated >= 300:
            release(duel, 'expired')
        elif action == ('decline' if side else 'cancel'):
            release(duel, 'declined' if side else 'cancelled')
        elif action == 'accept' and side:
            teams = [roster(db.session.get(User, uid)) for uid in (duel.challenger, duel.recipient)]
            if not all(teams):
                release(duel, 'cancelled')
                flash('Both trainers need a team.', 'warning')
            else:
                duel.state = new_game([db.session.get(User,uid) for uid in (duel.challenger,duel.recipient)])
                duel.status = 'active'
        else:
            raise ValueError
    elif duel.status == 'active':
        state = deepcopy(duel.state)
        if action == 'forfeit':
            finish(duel, state, side)
        else:
            bot=state.get('solo') and state['turn']==1
            late=time.time()>=state.get('deadline',float('inf'))
            if bot:
                if action!='tick':
                    raise ValueError
                action=choose(state)
            elif late:
                action='strike'
            elif side!=state['turn'] or action=='tick':
                raise ValueError
            ended=resolve(state,action)
            if late and not bot:
                state['log'][0]='Time up · '+state['log'][0]
            snapshot(state,state['log'][0])
            state['deadline']=time.time()+30
            if ended:
                finish(duel,state,None)
            else:
                duel.state=state
    else:
        raise ValueError
    duel.updated = now
    db.session.commit()


@main.post('/battle/<int:duel_id>/move')
@login_required
def move(duel_id):
    if not FlaskForm().validate_on_submit():
        return 'Invalid form', 400
    duel = db.get_or_404(Duel, duel_id)
    if current_user.id not in (duel.challenger, duel.recipient):
        return 'Not a participant', 403
    try:
        if request.form.get('action')=='tick' and (
                duel.status!='active' or duel.version!=request.form.get('version',type=int)):
            return redirect(url_for('main.battle'))
        if duel.version != request.form.get('version', type=int):
            raise ValueError
        apply_action(duel, request.form.get('action', ''))
    except (ValueError, StaleDataError, IntegrityError):
        db.session.rollback()
        flash('That action is no longer available. Check whose turn it is.', 'warning')
    return redirect(url_for('main.battle'))

def user_side(duel):
    return int(duel.challenger != current_user.id)


def new_game(users, difficulty='Medium', event='Practice'):
    teams = [roster(user) for user in users]
    solo = len(users)==1
    if not all(teams):
        raise ValueError
    supplies = [supply(user) for user in users]
    if solo:
        if difficulty not in DIFFICULTIES:
            raise ValueError
        teams.append(opponents_for(teams[0], difficulty))
        supplies.append(0 if difficulty=='Easy' else 2)
    for side, user in enumerate(users):
        discover(user,[p['name'].lower() for p in teams[1-side]])
    state=dict(turn=0 if solo else 1, teams=teams, round=1, log=[], solo=solo,
                tracking=True, difficulty=difficulty if solo else None, potions=supplies, deadline=time.time()+30)
    prepare(state,users[0],event if solo else 'Live',account(users[0]).get('venue'))
    return state


@main.post('/practice')
@login_required
def practice():
    if not FlaskForm().validate_on_submit():
        return 'Invalid form',400
    uid=current_user.id
    try:
        seat=db.session.get(Seat,uid)
        if seat:
            previous=db.session.get(Duel,seat.duel_id)
            if not expired(previous):
                raise ValueError
            release(previous,'expired')
        event=request.form.get('mode','Practice')
        if event in GYMS:
            difficulty=GYMS[event][1]
        elif event=='Crown':
            data=account(current_user)
            if not data.get('cups') or not {v[3] for v in GYMS.values()}.issubset(data.get('gym_badges',[])):
                abort(403)
            difficulty='Expert'
        elif event=='Cup':
            difficulty='Expert' if account(current_user).get('finalist') else 'Hard'
        elif event=='Practice':
            difficulty=request.form.get('difficulty','Medium')
        else:
            abort(400)
        weather=request.form.get('weather','Clear') if event=='Practice' else 'Clear'
        boosts={'Rain':'water','Sun':'fire','Storm':'electric','Snow':'ice'}
        if weather!='Clear' and weather not in boosts:
            abort(400)
        game=new_game([current_user],difficulty,event)
        if weather in boosts:
            game['weather']=weather
            for team in game['teams']:
                for p in team:
                    p['weather_type']=boosts[weather]
        duel=Duel(challenger=uid, recipient=uid, status='active',
                  state=game, updated=int(time.time()))
        db.session.add(duel)
        db.session.flush()
        db.session.add(Seat(trainer_id=uid,duel_id=duel.id))
        db.session.commit()
    except (ValueError,IntegrityError,StaleDataError):
        db.session.rollback()
        flash('Finish your current match and check your lineup first.', 'warning')
    return redirect(url_for('main.battle'))


@main.get('/backpack')
@login_required
def backpack():
    return render_template('backpack.html', items=ITEMS)


@main.route('/shop',methods=['GET','POST'])
@login_required
def shop():
    form=FlaskForm()
    wallet=account(current_user)
    if request.method=='POST':
        if not form.validate_on_submit():
            return 'Invalid form',400
        key=request.form.get('buy')
        if key not in ITEMS or wallet[key]>=3 or wallet['coins']<ITEMS[key][1]:
            flash('Check your balance and storage limit.', 'warning')
        else:
            wallet['coins']-=ITEMS[key][1]
            wallet[key]+=1
            current_user.progress=wallet
            db.session.commit()
            flash('Purchased '+ITEMS[key][0]+'.','success')
        return redirect(url_for('main.shop'))
    return render_template('shop.html',form=form,wallet=wallet,items=ITEMS)


@main.post('/lineup/<int:member_id>')
@login_required
def arrange(member_id):
    if not FlaskForm().validate_on_submit():
        return 'Invalid form',400
    team=lineup(current_user)
    p=next((p for p in team if p.id==member_id),None)
    if not p:
        return 'Not on team',404
    data=journal(current_user)
    names=[m.pokemon_name for m in team]
    i=names.index(p.pokemon_name)
    dest=request.form.get('position',type=int)
    branch=request.form.get('evolve')
    if branch:
        stats=training(p,data)
        early=stats['level']==2 and data['stone']>0 and request.form.get('stone')=='1'
        if branch not in stats['paths'] or (stats['level']<3 and not early) or branch in names or branch in data['box']:
            flash('Requires level 3 and an evolution outside your team and storage.', 'warning')
            return redirect(url_for('main.team'))
        evolved=Catch.query.filter_by(pokemon_name=branch).first()
        if not evolved:
            info=lookup(branch)
            if not info:
                return redirect(url_for('main.team'))
            evolved=Catch()
            evolved.from_dict(info)
            db.session.add(evolved)
        if early:
            data['stone']-=1
        current_user.caught_pokemon.remove(p)
        current_user.caught_pokemon.append(evolved)
        data['xp'][branch]=max(data['xp'].get(branch,0),data['xp'].pop(p.pokemon_name,0))
        data.setdefault('pictures',{})[branch]=evolved.front_shiny_url
        data.setdefault('variants',{})[branch]='Standard'
        names[i]=branch
        data['owned']=sorted(set(data['owned'])|{branch})
        data['seen']=sorted(set(data['seen'])|{branch})
        flash(f'{branch.title()} joined your team!', 'success')
    elif dest is not None and 0<=dest<len(names):
        names.insert(dest,names.pop(i))
    else:
        return 'Invalid slot',400
    data['order']=names
    current_user.progress=data
    db.session.commit()
    return redirect(url_for('main.team'))


@main.app_errorhandler(StaleDataError)
def retry_profile(error):
    db.session.rollback()
    flash('Your progress changed in another window. Please retry.', 'warning')
    return redirect(url_for('main.home'))


@main.post('/quests/<key>')
@login_required
def claim_quest(key):
    if not FlaskForm().validate_on_submit() or key not in QUESTS:
        abort(400)
    data=account(current_user)
    log=quest_log(data)
    label,goal,coins=QUESTS[key]
    if log.get(key,0)>=goal and key not in log['claimed']:
        log['claimed'].append(key)
        data.update(quests=log,coins=data['coins']+coins)
        current_user.progress=data
        db.session.commit()
        flash(f'{label} · +{coins} coins','success')
    return redirect(url_for('main.home'))


@main.post('/daily')
@login_required
def daily():
    if not FlaskForm().validate_on_submit():
        return 'Invalid form', 400
    data = journal(current_user)
    date = today()
    if data.get('claim') != date:
        data['claim'] = date
        data['coins'] += 20
        item = data['reserve'] < 3
        if item:
            data['reserve'] += 1
        current_user.progress = data
        db.session.commit()
        flash('Daily reward · 20 coins' + (' and one reserve potion.' if item else '. Potion storage full.'), 'success')
    return redirect(url_for('main.home'))


@main.get('/collection')
@login_required
def collection():
    team = lineup(current_user)
    data = journal(current_user)
    names = set(data['owned'])
    seen = set(data['seen'])
    rows = Catch.query.filter(Catch.pokemon_name.in_(data['box'])).order_by(Catch.pokemon_name)
    stored = {p.pokemon_name:p for p in rows}
    query = request.args.get('q','').strip().lower()
    category = request.args.get('filter','seen')
    indices = {'seen':seen,'caught':names,'missing':set(TYPES)-seen,'all':set(TYPES)|seen}
    elements=sorted({t for kinds in TYPES.values() for t in kinds})
    element=request.args.get('element','')
    if element not in elements:
        element=''
    selected = [name for name in sorted(indices.get(category,seen))
                if query in name and (not element or element in TYPES.get(name,[]))]
    page = max(1,min((len(selected)+35)//36,request.args.get('page',1,type=int)))
    gallery=dict(data.get('seen_art',{}))
    for member in Catch.query.filter(Catch.pokemon_name.in_(seen)):
        gallery[member.pokemon_name]=portrait(data,member)
    return render_template('collection.html', gallery=gallery, elements=elements, element=element, team=team, stored=stored, data=data,
                           entries=selected[(page-1)*36:page*36], total=len(selected),
                           page=page, category=category, query=query, form=FlaskForm())


@main.post('/storage/<int:member_id>')
@login_required
def restore(member_id):
    if not FlaskForm().validate_on_submit():
        return 'Invalid form',400
    team = lineup(current_user)
    data = journal(current_user)
    member = db.get_or_404(Catch,member_id)
    names = [p.pokemon_name for p in team]
    if member.pokemon_name not in data['box'] or member.pokemon_name in names:
        return 'Not in storage',403
    if len(team) >= TEAM_LIMIT:
        slot = request.form.get('slot',type=int)
        if slot is None or not 0 <= slot < len(team):
            return 'Select a slot',400
        data['box'].append(names[slot])
        names[slot] = member.pokemon_name
        current_user.caught_pokemon.remove(team[slot])
    else:
        names.append(member.pokemon_name)
    retire_offers(current_user.id,member.pokemon_name)
    data['box'].remove(member.pokemon_name)
    data['order'] = names
    current_user.progress = data
    current_user.caught_pokemon.append(member)
    db.session.commit()
    flash(f'{member.pokemon_name.title()} joined your team.', 'success')
    return redirect(url_for('main.team'))


@main.route('/circuit',methods=['GET','POST'])
@login_required
def circuit():
    titles=TITLES+(('Champion',) if account(current_user).get('championships') else ())
    form=FlaskForm()
    if request.method=='POST':
        if not form.validate_on_submit():
            abort(400)
        title,venue=request.form.get('title'),request.form.get('venue')
        if title not in titles or venue not in VENUES:
            abort(400)
        data=account(current_user)
        data.update(title=title,venue=venue)
        current_user.progress=data
        db.session.commit()
        flash('Trainer settings saved. Stadium changes apply to your next match.', 'success')
        return redirect(url_for('main.circuit'))
    uid=current_user.id
    rows=Duel.query.filter((Duel.challenger==uid)|(Duel.recipient==uid),
                           Duel.status.in_(['finished','forfeit'])).order_by(Duel.id.desc()).all()
    matches=[report(row,user_side(row)) for row in rows if row.state.get('scores')]
    return render_template('circuit.html',form=form,gyms=GYMS,venues=VENUES,titles=titles,
        card=trainer_card(current_user),matches=matches,archive=[d for d in rows if d.state.get('frames')],
        wins=sum(d.state['scores'][user_side(d)]>d.state['scores'][1-user_side(d)]
                 for d in rows if d.state.get('scores')),ready=bool(lineup(current_user)))


@main.get('/replay/<int:match_id>')
@login_required
def replay(match_id):
    duel=db.get_or_404(Duel,match_id)
    if current_user.id not in (duel.challenger,duel.recipient) or not duel.state.get('frames') or duel.status=='active':
        abort(404)
    side=user_side(duel)
    rival=duel.state.get('coach','Coach Nova') if duel.state['solo'] else db.session.get(
        User,duel.challenger if side else duel.recipient).first_name
    return render_template('replay.html',match=duel,perspective=side,other=rival)


@main.route('/trades',methods=['GET','POST'])
@login_required
def trades():
    uid=current_user.id
    form=FlaskForm()
    if request.method=='POST':
        if not form.validate_on_submit():
            abort(400)
        action=request.form.get('action')
        if action=='visibility':
            data=journal(current_user)
            data['show_box']=request.form.get('share')=='yes'
            current_user.progress=data
            db.session.commit()
            flash('Storage visibility saved.', 'success')
            return redirect(url_for('main.trades'))
        if action=='offer':
            target=db.get_or_404(User,request.form.get('trainer',type=int))
            give=request.form.get('give','')
            want=request.form.get('want','').strip().lower()
            if not trade_pair(current_user,target,give,want):
                flash('Both species must be in storage and new to the receiving lineups.', 'warning')
            elif Trade.query.filter_by(sender=uid,receiver=target.id,offered=give,wanted=want,status='pending').first():
                flash('This offer is already pending.', 'warning')
            else:
                db.session.add(Trade(sender=uid,receiver=target.id,offered=give,wanted=want))
                flash('Trade offered.', 'trade-sent')
        else:
            offer=db.get_or_404(Trade,request.form.get('offer',type=int))
            if offer.status!='pending':
                abort(409)
            if uid==offer.sender and action=='cancel':
                offer.status='cancelled'
            elif uid==offer.receiver and action=='decline':
                offer.status='declined'
            elif uid==offer.receiver and action=='accept':
                sender=db.session.get(User,offer.sender)
                if any(db.session.get(Seat,k) for k in (uid,sender.id)):
                    flash('Finish active matches or cancel challenges before accepting.', 'warning')
                elif trade_pair(sender,current_user,offer.offered,offer.wanted,True):
                    offer.status='accepted'
                    retire_offers(uid,offer.wanted)
                    retire_offers(sender.id,offer.offered)
                    flash('Trade complete. Check Dex storage.', 'success')
                else:
                    offer.status='expired'
            else:
                abort(403)
        db.session.commit()
        return redirect(url_for('main.trades'))
    offers=Trade.query.filter((Trade.receiver==uid)|(Trade.sender==uid)).order_by(Trade.id.desc()).all()
    people={u.id:u for u in User.query.order_by(User.id)}
    others=[k for k in people if k!=uid]
    selected=request.args.get('trainer',type=int)
    if selected not in others:
        selected=others[0] if others else None
    mine=journal(current_user)
    peer=journal(people[selected]) if selected else {}
    visible=peer.get('box',[]) if peer.get('show_box') else []
    names=set(mine['box'])|set(visible)
    for offer in offers:
        if offer.status=='pending':
            names.update([offer.offered,offer.wanted])
    members={p.pokemon_name:p for p in Catch.query.filter(Catch.pokemon_name.in_(names))}
    def preview(owner,name):
        member=members.get(name)
        if not member:
            return dict(name=name)
        data=account(people[owner])
        # Compare portable stats, excluding each trainer's permanent kit.
        stats=training(member,dict(data,kit=0))
        return dict(name=name,image=portrait(data,member),kind=data.get('variants',{}).get(name),**stats)
    return render_template('trades.html',form=form,offers=offers,box=mine['box'],selected=selected,
                           visible=visible,preview=preview,sharing=peer.get('show_box'),
                           users={k:u.first_name for k,u in people.items()})


@main.get('/trades/updates')
@login_required
def trade_updates():
    uid=current_user.id
    rows=Trade.query.with_entities(Trade.id,Trade.version,Trade.receiver,Trade.status).filter(
        (Trade.receiver==uid)|(Trade.sender==uid)).all()
    return dict(incoming=sum(r.receiver==uid and r.status=='pending' for r in rows),
                revision=sum(r.version for r in rows)),200,{'Cache-Control':'no-store'}


@main.route('/adventure', methods=['GET', 'POST'])
@login_required
def adventure():
    from app.trail import STOPS, REGIONS, BOSSES, candidates, begin, advance, odds
    form = FlaskForm()
    data = journal(current_user)
    count = data.get('trail_clears', 0)
    game = data.get('trail')
    team = roster(current_user)
    owned = set(data['box']) | {p['name'].lower() for p in team}
    if game and not game.get('party'):
        # Upgrade a lead-only save without resetting damage or changing its opponent.
        lead = game['teams'][0][0]
        game['teams'][0].extend([p for p in team if p['name'] != lead['name']][:TEAM_LIMIT-1])
        game['party'] = True
    unlocked = min(count//4, len(REGIONS)-1)
    region = request.args.get('region', unlocked, type=int)
    if game:
        region = game['index']//4
    if not 0 <= region <= unlocked:
        region = unlocked
    roaming = int(time.time()//3600) % min(4, count-region*4+1) + region*4
    back = redirect(url_for('main.adventure', region=region))
    if request.method == 'GET':
        options = moves(game['teams'][0][0], game['teams'][1][0]) if game else {}
        return render_template('adventure.html', form=form, stops=STOPS, count=count, game=game,
                               team=team, options=options, odds=odds(game) if game else 0,
                               region=region, regions=REGIONS, bosses=BOSSES, roaming=roaming,
                               duplicate=game and game['info']['pokemon_name'] in owned)
    if not form.validate_on_submit():
        abort(400)
    if request.form.get('revision', type=int) != current_user.revision:
        flash('This trail has changed. Check your current turn.', 'warning')
        return back
    action = request.form.get('action','')
    if not game:
        index = request.form.get('stop', type=int)
        boss = 'boss' in request.form
        if boss:
            index = request.form.get('boss',type=int)
            if index is None or index%4 != 3 or count <= index:
                abort(400)
        if action != 'start' or not team or index not in range(min(count+1,len(STOPS))):
            abort(400)
        back = redirect(url_for('main.adventure',region=index//4))
        pool = candidates(index, owned)
        if not pool:
            pool = candidates(index, set())
        info = lookup(secrets.choice(pool))
        if not info:
            cached = Catch.query.filter(Catch.pokemon_name.in_(pool)).first()
            if not cached:
                return back
            info = {c.name:getattr(cached,c.name) for c in Catch.__table__.columns if c.name!='id'}
            flash('Using a locally saved encounter.', 'warning')
        name = info['pokemon_name']
        data['trail'] = begin(index,team,info,boss)
        data['trail']['rare'] = not boss and secrets.randbelow(100) < (25 if index==roaming else 5)
        data.setdefault('seen_art',{})[name] = info['front_shiny_url']
        current_user.progress = data
        discover(current_user,[name])
    elif action == 'leave':
        data.pop('trail')
        current_user.progress = data
        flash('Back at camp. Your route progress is saved.', 'success')
    else:
        info = game['info']
        name = info['pokemon_name']
        if action == 'catch' and name in owned:
            flash('You already own this species. Win by knockout or leave.', 'warning')
            return back
        if action == 'salve':
            if data['salve'] <= 0:
                abort(400)
            data['salve'] -= 1
        item = request.form.get('gear') if action=='catch' else None
        if item:
            if item not in ('net','snare') or data[item] < 1 or odds(game)>=100:
                abort(400)
            data[item] -= 1
        try:
            outcome = advance(game,action,item)
        except ValueError:
            abort(400)
        if outcome != 'active':
            data.pop('trail')
        if outcome == 'lost':
            reason = 'Your lead fainted.' if len(game['teams'][0])==1 else 'Your team fainted.'
            flash(reason+' Your team has recovered.', 'warning trail-lost')
        if outcome in ('won','caught'):
            if outcome == 'caught':
                member = Catch.query.filter_by(pokemon_name=name).first()
                if member is None:
                    member = Catch()
                    member.from_dict(info)
                    db.session.add(member)
                data.setdefault('pictures',{})[name] = info['front_shiny_url']
                data.setdefault('variants',{})[name] = 'Rare' if game.get('rare') else 'Standard'
                if len(team) >= TEAM_LIMIT:
                    data['box'].append(name)
                    destination = 'Dex storage'
                else:
                    current_user.caught_pokemon.append(member)
                    destination = 'My Team'
                flash(f'Caught {name.title()}! Added to {destination}.', 'success trail-caught')
            else:
                flash(f'You knocked out {name.title()}.', 'success trail-won')
            if game.get('boss') and region not in data.setdefault('guardians',[]):
                data['guardians'].append(region)
                data['coins'] += 30
                flash(BOSSES[region]+' defeated · +30 coins!', 'success')
            if game['index'] == count:
                data['trail_clears'] = count+1
                data['coins'] += 10
                message = STOPS[count+1][0]+' unlocked' if count+1<len(STOPS) else 'All regions cleared'
                flash(message+' · +10 coins!', 'success')
        current_user.progress = data
        if outcome == 'caught':
            discover(current_user,[name],caught=True)
    db.session.commit()
    return back
