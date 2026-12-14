from copy import deepcopy
import re
import unittest
from unittest.mock import patch

import requests
from flask_migrate import upgrade
from app import create_app, db
from app.models import Battle, User, Catch, Duel, Seat
from config import Config


class AppTest(unittest.TestCase):
    def setUp(self):
        with patch.object(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://'):
            self.app = create_app()
        self.app.testing = True
        with self.app.app_context():
            upgrade()
        self.client = self.app.test_client()

    def post(self, path, **data):
        page = self.client.get('/auth/login')
        data['csrf_token'] = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', page.data)[1].decode()
        return self.client.post(path, data=data, follow_redirects=True)

    def signup(self, name):
        credentials = dict(email=name+'@example.com', password='test1234')
        details = dict(first_name=name, last_name='Trainer', confirm_password='test1234', **credentials)
        self.assertIn(b'successfully registered', self.post('/auth/register', **details).data)
        self.assertIn(b'already in use', self.post('/auth/register', **details).data)
        self.assertIn(b'Welcome back', self.post('/auth/login', **credentials).data)

    @patch('app.blueprints.main.routes.requests.get')
    def test_teams(self, get):
        get.return_value.json.return_value = dict(name='example', base_experience=100,
            abilities=[dict(ability=dict(name='test'))], sprites=dict(front_shiny='test.png'),
            stats=[dict(stat=dict(name=k), base_stat=v) for k,v in [('attack',55),('defense',40),('hp',35)]])
        self.signup('Alpha')
        self.assertIn(b'example', self.post('/pokemon', name=' Example ').data)
        self.assertEqual(self.client.post('/caught_pokemon/example').status_code, 400)
        self.assertIn(b'Caught', self.post('/caught_pokemon/example').data)
        self.assertIn(b'already on', self.post('/caught_pokemon/example').data)
        self.post('/auth/logout')
        self.signup('Beta')
        self.post('/caught_pokemon/example')
        self.assertIn(b'Waiting for Alpha', self.post('/battle', defender_id=1).data)
        self.post('/battle/1/move',version=1,action='cancel')
        self.post('/battle', defender_id=2)
        self.assertIn(b'team is empty', self.post('/team', remove_pokemon=1).data)
        with self.app.app_context():
            self.assertEqual(Battle.query.count(), 0)
            self.assertEqual(db.session.get(User, 1).caught_pokemon.count(), 1)
            p = Catch.query.one()
            self.assertEqual((p.hp_stat,p.attack_stat,p.defense_stat),(35,55,40))
        for i in range(5):
            get.return_value.json.return_value['name'] = str(i)
            self.post('/caught_pokemon/'+str(i))
        get.return_value.json.return_value['name']='six'
        self.assertIn(b'already has five', self.post('/caught_pokemon/6').data)
        self.assertIn(b"Swap with", self.client.get("/collection").data)
        self.post("/storage/7",slot=0)
        self.assertIn(b"Six",self.client.get("/team").data)
        self.post('/pokemon', encounter=1)
        self.assertRegex(get.call_args.args[0], r'/pokemon/[0-9]+/$')
        get.side_effect = requests.Timeout
        self.assertIn(b'Please try again', self.post('/pokemon', name='test').data)

    @patch('app.arena.randbelow',return_value=40)
    def test_both_trainers_see_saved_scores(self,roll):
        self.signup('One')
        first = self.client
        self.client = self.app.test_client()
        self.signup('Two')
        second = self.client
        with self.app.app_context():
            for uid in (1, 2):
                db.session.get(User, uid).catch_pokemon(
                    Catch(pokemon_name='test', hp_stat=uid*10, attack_stat=30, defense_stat=20))
        self.post('/battle', defender_id=1)
        move = '/battle/1/move'
        self.post(move,version=1,action='accept')  # challenger cannot accept
        self.client = first
        self.post(move,version=1,action='accept')
        self.assertIn(b'Your turn', first.get('/battle').data)
        self.client = second
        self.post(move, version=2, action='strike')  # out of turn
        self.client = first
        self.post(move, version=2, action='strike')
        self.post(move, version=2, action='strike')  # stale replay
        self.client=second
        self.post(move,version=3,action='strike')
        self.client=first
        self.post(move,version=4,action='strike')
        self.assertIn(b'You won', first.get('/battle').data)
        self.assertIn(b'You lost', second.get('/battle').data)
        with self.app.app_context():
            self.assertEqual(Battle.query.count(), 1)
            self.assertEqual(Seat.query.count(), 0)
            Catch.query.update({'hp_stat': 100})
            db.session.commit()
        for client, expected in [(first, (5, 0)), (second, (0, 5))]:
            row = client.get('/battle/results').json['history'][0]
            self.assertEqual((row['ours'], row['theirs']), expected)
        self.assertIn(b'1 W', first.get('/standings').data)
        self.post('/battle',defender_id=2)
        self.client = self.app.test_client()
        self.signup('Three')
        self.assertEqual(self.client.get('/battle/results').json['history'], [])
        self.assertEqual(self.post('/battle/2/move',version=1,action='accept').status_code,403)
        self.client = second
        self.post('/battle/2/move',version=1,action='decline')
        self.assertIn(b'declined', first.get('/battle').data)
        self.post('/battle', defender_id=1)
        self.client = first
        self.post('/battle/3/move',version=1,action='accept')
        self.post('/battle/3/move',version=2,action='forfeit')
        self.assertIn(b'1 W', second.get('/standings').data)
        with self.app.app_context():
            self.assertEqual(Battle.query.count(),2)
            self.assertEqual(Seat.query.count(),0)

    def test_type_and_switch(self):
        from app.arena import moves, play
        def member(kind):
            return dict(name=kind, types=[kind], attack=70, defense=55, hp=60)
        water, fire, ground = map(member,['water','fire','ground'])
        self.assertEqual(moves(water,fire)['focus']['factor'],2)
        self.assertEqual(moves(fire,water)['focus']['factor'],0.5)
        self.assertEqual(moves(member('electric'),ground)['focus']['factor'],0)
        state = dict(teams=[[fire,ground],[water]],turn=0,log=[],round=1)
        self.assertFalse(play(state,'swap-1'))
        with patch('app.arena.randbelow',return_value=40):
            self.assertFalse(play(state,'focus'))
        self.assertEqual(state['teams'][0][0],fire)
        self.assertEqual(ground['hp'],0)
        with self.assertRaises(ValueError):
            play(state,'swap-1')

    def test_legacy_and_expired(self):
        self.signup('First')
        self.client = self.app.test_client()
        self.signup('Second')
        with self.app.app_context():
            for uid in (1,2):
                db.session.get(User,uid).catch_pokemon(Catch(pokemon_name='pikachu',hp_stat=35))
            Battle(attacker_id=2,defender_id=1,attacker_score=1180,defender_score=1196).save_to_db()
            Battle(attacker_id=2,defender_id=1).save_to_db()
        self.post('/battle',defender_id=1)
        with self.app.app_context():
            Duel.query.first().updated = 1
            db.session.commit()
        self.assertIn(b'Challenge expired',self.client.get('/battle').data)
        self.post('/battle',defender_id=1)
        with self.app.app_context():
            self.assertEqual(Duel.query.count(),2)
            self.assertEqual(Seat.query.count(),2)
        self.assertIn(b'0 W',self.client.get('/standings').data)
        self.assertIn(b'1 L',self.client.get('/standings').data)

    def game(self):
        def member(name, kind):
            return dict(name=name, types=[kind], hp=100, maximum=100, attack=50, defense=50)
        return dict(teams=[[member('Muk','poison')],[member('Pikachu','electric')]],
                    turn=0, log=[], round=1)

    def test_sets_and_accuracy(self):
        from app.arena import LOADOUTS, TYPES, moves, play
        g = self.game()
        actor, enemy = g['teams'][0][0], g['teams'][1][0]
        for name, kinds in TYPES.items():
            opts = moves(dict(actor, name=name.title(), types=kinds), enemy)
            self.assertEqual(len(set(m['label'] for m in opts.values())), 4)
        self.assertEqual(len({label for row in LOADOUTS.values() for label in row[:4]}), 40)
        with patch('app.arena.randbelow',return_value=99):
            play(g,'burst')
        self.assertEqual(enemy['hp'],100)
        self.assertEqual(g['event']['effect'],'miss')
        self.assertEqual(g['turn'],1)

    def test_guard_and_critical(self):
        from app.arena import play, moves
        g = self.game()
        with patch('app.arena.randbelow',return_value=0):
            play(g,'guard')
            target = g['teams'][0][0]
            damage = moves(g['teams'][1][0],target)['strike']['damage']
            self.assertEqual(damage,11)
            play(g,'strike')
        self.assertEqual(target['hp'],100-round(damage*1.5))
        self.assertTrue(g['event']['critical'])
        self.assertFalse(target.get('guard'))

    def test_potions(self):
        from app.arena import play
        g = self.game()
        member = g['teams'][0][0]
        with self.assertRaises(ValueError):
            play(g,'potion')
        member['hp']=60
        play(g,'potion')
        self.assertEqual(member['hp'],95)
        self.assertEqual(g['potions'],[1,2])
        g['turn']=0
        play(g,'potion')
        self.assertEqual(member['hp'],100)
        g['turn']=0
        member['hp']=60
        with self.assertRaises(ValueError):
            play(g,'potion')

    def test_avatar(self):
        self.signup('One')
        with self.app.app_context():
            User.query.one().avatar='🐼'
            db.session.commit()
        page=self.client.get('/auth/edit_profile')
        self.assertIn('data-icon="snorlax"',page.text)
        self.assertEqual(page.text.count('name="avatar"'),13)
        details=dict(first_name='One',last_name='Trainer',email='one@example.com')
        self.post('/auth/edit_profile',avatar='invalid',**details)
        with self.app.app_context():
            self.assertEqual(User.query.one().avatar,'🐼')
        page=self.post('/auth/edit_profile',avatar='gengar',**details)
        self.assertIn('data-icon="gengar"',page.text)
        self.assertIn('pokemon/94.png',page.text)
        with self.app.app_context():
            self.assertEqual(User.query.one().avatar,'gengar')
        self.assertIn('data-icon="gengar"',self.client.get('/standings').text)

    def test_status_and_caps(self):
        from app.arena import resolve, moves
        for kind,status in [('fire','Burn'),('ice','Freeze'),('psychic','Sleep'),
                            ('electric','Paralysis'),('poison','Poison')]:
            game=self.game()
            a,b=game['teams'][0][0],game['teams'][1][0]
            a['types']=[kind]
            with patch('app.arena.randbelow',return_value=0):
                resolve(game,'focus')
            self.assertEqual(b['status'],status)
            hp=b['hp']
            with patch('app.arena.randbelow',return_value=50):
                resolve(game,'strike')
            if status in ['Sleep','Freeze']:
                self.assertNotIn('status',b)
                self.assertEqual(a['hp'],100)
            if status=='Poison':
                self.assertEqual(b['hp'],hp-10)
        game=self.game()
        a,b=game['teams'][0][0],game['teams'][1][0]
        a['attack']=105
        b.update(hp=35,maximum=35,defense=40)
        self.assertEqual([m['damage'] for m in moves(a,b).values()],[17,19,22,10])

    def single(self):
        self.signup('Moe')
        with self.app.app_context():
            db.session.get(User,1).catch_pokemon(Catch(pokemon_name='pikachu',hp_stat=35,
                attack_stat=55,defense_stat=40,ability_name='static'))

    @patch('app.arena.randbelow',return_value=40)
    def test_practice_and_timer(self,roll):
        self.single()
        self.post('/shop',buy='reserve')
        self.post('/shop',buy='reserve')
        self.post('/practice')
        with self.app.app_context():
            d=Duel.query.one()
            self.assertEqual(d.state['potions'],[3,2])
            self.assertEqual(db.session.get(User,1).progress['coins'],20)
            d.state=dict(d.state,deadline=1)
            db.session.commit()
        self.post('/battle/1/move',action='tick',version=2)
        with self.app.app_context():
            self.assertIn('Time up',Duel.query.one().state['log'][0])
        self.post('/battle/1/move',action='tick',version=3)
        self.post('/battle/1/move',action='burst',version=4)
        with self.app.app_context():
            d=Duel.query.one()
            self.assertEqual(d.status,'finished')
            self.assertEqual(Battle.query.count(),0)
            data=db.session.get(User,1).progress
            self.assertEqual(data['coins'],35)
            self.assertEqual(data['xp']['pikachu'],25)
            self.assertEqual(Seat.query.count(),0)

    def test_evolution_and_lineup(self):
        from app.training import lineup
        self.single()
        with self.app.app_context():
            from app.training import account
            u=db.session.get(User,1)
            u.catch_pokemon(Catch(pokemon_name='muk',hp_stat=105,attack_stat=105,defense_stat=75,ability_name='test'))
            Catch(pokemon_name='raichu',hp_stat=60,attack_stat=90,defense_stat=55,ability_name='test').save_to_db()
            data=account(u)
            data['xp']['pikachu']=100
            u.progress=data
            db.session.commit()
        self.post('/lineup/1',position=1)
        self.post('/lineup/1',evolve='raichu')
        with self.app.app_context():
            u=db.session.get(User,1)
            self.assertEqual([p.pokemon_name for p in lineup(u)],['muk','raichu'])
            self.assertEqual(u.progress['xp']['raichu'],100)
            self.assertNotIn('pikachu',u.progress['xp'])

    def test_daily_once_and_account_storage(self):
        self.single()
        with patch('app.blueprints.main.routes.today',return_value='2026-12-12'):
            self.post('/daily')
            self.post('/daily')
        with self.app.app_context():
            progress=db.session.get(User,1).progress
            self.assertEqual((progress['coins'],progress['reserve']),(70,1))
        with patch('app.blueprints.main.routes.today',return_value='2026-12-13'):
            self.post('/daily')
        self.post('/team',remove_pokemon=1)
        self.assertIn(b'Add to team',self.client.get('/collection').data)
        first=self.client
        self.client=self.app.test_client()
        self.signup('Two')
        self.assertEqual(self.post('/storage/1').status_code,403)
        self.client=first
        self.post('/storage/1')
        with self.app.app_context():
            user=db.session.get(User,1)
            self.assertEqual(user.progress['coins'],90)
            self.assertEqual(user.progress['box'],[])
            self.assertEqual(user.caught_pokemon.count(),1)

    def test_random_lineup_and_difficulty(self):
        from app.arena import roster, choose
        from app.league import DIFFICULTIES, opponents_for
        self.single()
        with self.app.app_context():
            Catch(pokemon_name='muk',hp_stat=105,attack_stat=105,defense_stat=75).save_to_db()
            team=roster(db.session.get(User,1))
            hp=[]
            for mode in DIFFICULTIES:
                bot=opponents_for(team,mode)
                hp.append(bot[0]['hp'])
                self.assertEqual(bot[0]['name'],'Muk')
                choice=choose(dict(teams=[team,bot],turn=1,potions=[2,2],difficulty=mode,round=1))
                self.assertIn(choice,('strike','focus','burst','guard'))
            self.assertEqual(sorted(set(hp)),hp)
        self.post('/practice',difficulty='Invalid')
        with self.app.app_context():
            self.assertEqual(Duel.query.count(),0)

    def test_summary_damage_and_mvp(self):
        from app.arena import resolve
        from app.league import report
        game=self.game()
        game.update(tracking=True,difficulty='Hard',solo=True)
        with patch('app.arena.randbelow',return_value=40):
            while not resolve(game,'strike'):
                pass
        game['scores']=[game['teams'][i][0]['hp'] for i in (0,1)]
        d=Duel(state=game,status='finished')
        a,b=report(d,0),report(d,1)
        self.assertEqual((a['dealt'],b['taken'],a['kos'],a['mvp']),(100,100,1,'Muk'))
        self.assertEqual(b['dealt'],a['taken'])
        self.assertEqual(a['difficulty'],'Hard')

    @patch('app.arena.randbelow',return_value=47)
    def test_circuit_and_private_replay(self,roll):
        self.single()
        self.post('/circuit',title='Ace',venue='Aurora')
        for index,mode in enumerate(['Harbor','Cup','Cup'],1):
            self.post('/practice',mode=mode)
            with self.app.app_context():
                d=db.session.get(Duel,index)
                self.assertEqual(d.state['venue'],'Harbor' if index==1 else 'Aurora')
                if index>1:
                    self.assertEqual(d.state['stage'],'Semifinal' if index==2 else 'Final')
                state=deepcopy(d.state)
                state['teams'][1][0]['hp']=1
                d.state=state
                db.session.commit()
                version=d.version
            self.assertEqual(self.client.get(f'/replay/{index}').status_code,404)
            self.post(f'/battle/{index}/move',version=version,action='strike')
            self.assertEqual(self.client.get(f'/replay/{index}').status_code,200)
        with self.app.app_context():
            data=db.session.get(User,1).progress
            self.assertEqual(data['gym_badges'],['Tide'])
            self.assertEqual(data['cups'],1)
            self.assertNotIn('finalist',data)
            frames=db.session.get(Duel,3).state['frames']
            self.assertEqual(len(frames),2)
            self.assertEqual(frames[-1]['teams'][1][0][1],0)
        self.client=self.app.test_client()
        self.signup('Observer')
        self.assertEqual(self.client.get('/replay/1').status_code,404)

    def test_trade_consent_and_expiry(self):
        self.single()
        self.post('/team',remove_pokemon=1)
        first=self.client
        self.client=second=self.app.test_client()
        self.signup('Bob')
        with self.app.app_context():
            db.session.get(User,2).catch_pokemon(Catch(pokemon_name='muk',hp_stat=105))
        self.post('/team',remove_pokemon=2)
        self.client=first
        args=dict(action='offer',trainer=2,give='pikachu',want='muk')
        self.post('/trades',**args)
        self.assertEqual(self.post('/trades',action='accept',offer=1).status_code,403)
        self.post('/storage/1')
        self.client=second
        self.assertEqual(self.post('/trades',action='accept',offer=1).status_code,409)
        self.client=first
        self.post('/team',remove_pokemon=1)
        self.post('/trades',**args)
        self.client=second
        self.assertIn(b'Trade complete',self.post('/trades',action='accept',offer=2).data)
        self.assertEqual(self.post('/trades',action='accept',offer=2).status_code,409)
        with self.app.app_context():
            self.assertEqual(db.session.get(User,1).progress['box'],['muk'])
            self.assertEqual(db.session.get(User,2).progress['box'],['pikachu'])

    @patch('app.blueprints.main.routes.requests.get')
    def test_special_encounter(self,get):
        self.signup('Tester')
        get.return_value.json.return_value=dict(name='example',base_experience=100,
            abilities=[dict(ability=dict(name='test'))],sprites=dict(front_default='a.png',front_shiny='b.png'),
            stats=[dict(stat=dict(name=k),base_stat=50) for k in ['attack','defense','hp']])
        with patch('app.blueprints.main.routes.secrets.randbelow',return_value=1):
            self.assertIn(b'Shiny',self.post('/pokemon',encounter=1).data)
        self.post('/caught_pokemon/example')
        self.post('/caught_pokemon/example')
        with self.app.app_context():
            data=db.session.get(User,1).progress
            self.assertEqual(data['coins'],60)
            self.assertEqual(data['pictures']['example'],'b.png')

    def test_private_gate(self):
        from host import private_app
        with patch.object(Config,'SQLALCHEMY_DATABASE_URI','sqlite://'):
            client=private_app('invite').test_client()
        url='https://league.test'
        page=client.get('/auth/login',base_url=url)
        self.assertEqual(page.status_code,403)
        token=re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',page.data)[1].decode()
        for code,status in [('bad',403),('invite',302)]:
            result=client.post('/join',base_url=url,data=dict(invite=code,csrf_token=token))
            self.assertEqual(result.status_code,status)
        self.assertEqual(client.get('/auth/login',base_url=url).status_code,200)

    def test_storage_visibility_and_alerts(self):
        self.single()
        self.post('/team',remove_pokemon=1)
        first=self.client
        self.client=second=self.app.test_client()
        self.signup('Bob')
        with self.app.app_context():
            db.session.get(User,2).catch_pokemon(Catch(pokemon_name='muk',hp_stat=105))
        self.post('/team',remove_pokemon=2)
        self.assertNotIn(b'value="pikachu"',self.client.get('/trades').data)
        self.client=first
        self.post('/trades',action='visibility',share='yes')
        self.client=second
        page=self.client.get('/trades').data
        self.assertIn(b'value="pikachu"',page)
        self.assertIn(b'HP 35',page)
        self.post('/trades',action='offer',trainer=1,give='muk',want='pikachu')
        self.assertEqual(second.get('/trades/updates').json['incoming'],0)
        self.assertEqual(first.get('/trades/updates').json['incoming'],1)
        self.client=first
        self.post('/trades',action='decline',offer=1)
        self.assertEqual(first.get('/trades/updates').json['incoming'],0)
        self.post('/trades',action='visibility',share='no')
        self.assertNotIn(b'value="pikachu"',second.get('/trades').data)

    def test_guard_after_cap_and_weather(self):
        from app.arena import moves
        a=dict(name='Test',attack=240,types=['water'])
        b=dict(defense=40,maximum=60,types=['fire'])
        self.assertEqual(moves(a,b)['focus']['damage'],33)
        b['guard']=True
        self.assertEqual(moves(a,b)['focus']['damage'],16)
        b.update(maximum=500,guard=False)
        plain=moves(a,b)
        a.update(weather_type='water')
        self.assertGreater(moves(a,b)['focus']['damage'],plain['focus']['damage'])
        self.assertEqual(moves(a,b)['strike'],plain['strike'])

    def test_champion_gate_and_weather(self):
        from app.training import account
        self.single()
        self.assertEqual(self.post('/practice',mode='Crown').status_code,403)
        self.assertEqual(self.post('/practice',weather='fake').status_code,400)
        with self.app.app_context():
            u=User.query.one()
            u.progress=dict(account(u),gym_badges=['Tide','Prism','Flare'],cups=1)
            db.session.commit()
        self.assertIn(b'Championship',self.post('/practice',mode='Crown',weather='Storm').data)
        with self.app.app_context():
            self.assertNotIn('weather',Duel.query.one().state)

    def test_stone_purchase_and_consumption(self):
        from app.training import account
        self.single()
        self.post('/daily')
        self.post('/shop',buy='stone')
        with self.app.app_context():
            u=User.query.one()
            self.assertEqual(u.progress['coins'],15)
            u.progress=dict(account(u),xp={'pikachu':50})
            Catch(pokemon_name='raichu',hp_stat=60,attack_stat=90,defense_stat=55,ability_name='test').save_to_db()
        self.assertIn(b'Use stone',self.client.get('/team').data)
        self.post('/lineup/1',evolve='raichu',stone='1')
        with self.app.app_context():
            self.assertEqual(User.query.one().progress['stone'],0)
            self.assertEqual(User.query.one().progress['xp']['raichu'],50)

    @patch('app.arena.randbelow',return_value=40)
    def test_quest_rewards_once(self,roll):
        self.single()
        self.post('/quests/finish')
        self.post('/practice',weather='Storm')
        self.post('/battle/1/move',action='forfeit',version=1)
        self.post('/quests/finish')
        from app.training import account
        with self.app.app_context():
            self.assertEqual(account(User.query.one())['coins'],50)
        self.post('/practice')
        for v,action in enumerate(['strike','tick','burst'],1):
            self.post('/battle/2/move',action=action,version=v)
        self.post('/quests/finish')
        self.post('/quests/finish')
        with self.app.app_context():
            self.assertEqual(User.query.one().progress['coins'],68)
            with patch('app.league.today',return_value='2099-01-01'):
                from app.league import quest_log
                self.assertFalse(quest_log(User.query.one().progress)['claimed'])

    def test_dex_type_and_champion(self):
        self.single()
        page=self.client.get('/collection?filter=all&element=water&q=pikachu')
        self.assertIn(b'No species match',page.data)
        self.assertIn(b'Pikachu',self.client.get('/collection?element=electric').data)
        with self.app.app_context():
            from app.circuit import honor
            u=User.query.one()
            honor({'event_mode':'Crown'},u,True)
            db.session.commit()
            self.assertEqual(u.progress['title'],'Champion')
        self.assertIn(b'Champion',self.client.get('/circuit').data)

    def test_team_move_preview(self):
        from app.arena import roster, moves
        self.single()
        page=self.client.get('/team')
        with self.app.app_context():
            actor=roster(User.query.one())[0]
            for move in moves(actor,dict(defense=60,types=[])).values():
                self.assertIn(move['label'],page.text)
        self.post('/practice')
        with self.app.app_context():
            game=Duel.query.one().state
            a,b=[team[0] for team in game['teams']]
            expected=max(0,b['hp']-moves(a,b)['strike']['damage'])
        self.assertIn(f'data-after="{expected}"',self.client.get('/battle').text)

    def trail_step(self, action, **kwargs):
        with self.app.app_context():
            kwargs.setdefault('revision', User.query.one().revision)
        return self.post('/adventure', action=action, **kwargs)

    def wild_info(self):
        return dict(pokemon_name='oddish', attack_stat=10, defense_stat=30, hp_stat=32,
                    front_shiny_url=None, ability_name='demo', base_experience=40)

    def test_trail_access(self):
        self.signup('Moe')
        self.assertIn('Recruit your first',self.client.get('/adventure').text)
        self.assertEqual(400,self.trail_step('start',stop=0).status_code)
        self.assertEqual(400,self.client.post('/adventure').status_code)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_trail_storage_and_stale_turns(self,*_):
        self.single()
        with self.app.app_context():
            for n in ['muk','ditto','snorlax','gengar']:
                User.query.one().catch_pokemon(Catch(pokemon_name=n,hp_stat=35,attack_stat=55,defense_stat=40))
        self.assertEqual(400,self.trail_step('start',stop=1).status_code)
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()):
            self.assertIn('Oddish',self.trail_step('start',stop=0).text)
        self.assertEqual(400,self.trail_step('catch').status_code)
        self.trail_step('strike')
        with self.app.app_context():
            rev=User.query.one().revision
        with patch('app.trail.randbelow',return_value=0):
            self.assertIn('Dex storage',self.trail_step('catch').text)
        self.assertIn('trail has changed',self.trail_step('catch',revision=rev).text)
        with self.app.app_context():
            u=User.query.one()
            self.assertEqual(u.caught_pokemon.count(),5)
            self.assertEqual(u.progress['box'],['oddish'])
            self.assertIn('oddish',u.progress['owned'])
            self.assertEqual(u.progress['coins'],60)
            self.assertEqual(u.progress['trail_clears'],1)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_trail_revisit(self,*_):
        self.single()
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()):
            self.trail_step('start',stop=0)
            self.assertIn('Oddish',self.client.get('/adventure').text)
            self.assertIn('Back at camp',self.trail_step('leave').text)
            for i in (0,0,1,2,3):
                self.trail_step('start',stop=i)
                for j in range(5):
                    page=self.trail_step('strike')
                    if 'knocked out' in page.text:
                        break
                self.assertIn('knocked out',page.text)
        with self.app.app_context():
            u=User.query.one()
            self.assertEqual(u.progress['coins'],90)
            self.assertEqual(u.progress['trail_clears'],4)
            self.assertEqual(Duel.query.count(),0)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_failed_throw_and_faint(self,*_):
        self.single()
        info=dict(self.wild_info(),attack_stat=350,hp_stat=105)
        with patch('app.blueprints.main.routes.lookup',return_value=info):
            self.trail_step('start',stop=0)
        self.trail_step('strike')
        with patch('app.trail.randbelow',return_value=99):
            self.assertIn('catch failed',self.trail_step('catch').text)
        self.assertIn('lead fainted',self.trail_step('strike').text)
        with self.app.app_context():
            u=User.query.one()
            self.assertNotIn('trail',u.progress)
            self.assertEqual(u.progress.get('trail_clears',0),0)
            self.assertEqual(u.caught_pokemon.count(),1)
            self.assertEqual(u.progress['coins'],50)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_guardian_access_and_rewards(self,*_):
        self.single()
        self.assertEqual(self.trail_step('start',boss=3).status_code,400)
        self.assertEqual(self.trail_step('start',stop=4).status_code,400)
        with self.app.app_context():
            from app.training import account
            user=User.query.one()
            user.progress=dict(account(user),trail_clears=4)
            db.session.commit()
        self.assertIn('Mist Shore',self.client.get('/adventure').text)
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()):
            for attempt in range(2):
                page=self.trail_step('start',boss=3)
                self.assertIn('Cinder Guardian',page.text)
                self.assertNotIn('value="catch"',page.text)
                self.trail_step('strike')
                self.assertEqual(400,self.trail_step('catch').status_code)
                for j in range(4):
                    if 'knocked out' in self.trail_step('strike').text:
                        break
        with self.app.app_context():
            self.assertEqual(User.query.one().progress['coins'],80)
            self.assertEqual(User.query.one().progress['guardians'],[0])

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_trail_gear_and_rare(self,*_):
        self.single()
        self.post('/shop',buy='snare')
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()), patch('app.blueprints.main.routes.secrets.randbelow',return_value=0):
            self.trail_step('start',stop=0)
        self.assertEqual(self.trail_step('catch',gear='snare').status_code,400)
        self.trail_step('strike')
        self.assertEqual(self.trail_step('catch',gear='net').status_code,400)
        with patch('app.trail.randbelow',return_value=99):
            self.assertIn('Caught Oddish',self.trail_step('catch',gear='snare').text)
        with self.app.app_context():
            progress=User.query.one().progress
            self.assertEqual(progress['snare'],0)
            self.assertEqual(progress['variants']['oddish'],'Rare')
            self.assertEqual(progress['coins'],35)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_trail_switch_and_resume(self,*_):
        self.single()
        with self.app.app_context():
            User.query.one().catch_pokemon(Catch(pokemon_name='muk',hp_stat=100,attack_stat=90,defense_stat=55))
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()):
            self.assertIn('Switch teammate',self.trail_step('start',stop=0).text)
        for bad in ['swap-0','swap-2','swap--1','swap-x']:
            self.assertEqual(400,self.trail_step(bad).status_code)
        self.trail_step('swap-1')
        with self.app.app_context():
            u=User.query.one()
            game=u.progress['trail']
            self.assertEqual(game['teams'][0][0]['name'],'Muk')
            self.assertEqual(game['round'],3)
            hp=game['teams'][0][0]['hp']
            self.assertLess(hp,100)
        self.assertIn('Muk leads',self.client.get('/adventure').text)
        self.trail_step('swap-1')
        with self.app.app_context():
            self.assertEqual(User.query.one().progress['trail']['teams'][0][1]['hp'],hp)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_trail_legacy_party_and_faint(self,*_):
        self.single()
        with patch('app.blueprints.main.routes.lookup',return_value=self.wild_info()):
            self.trail_step('start',stop=0)
        with self.app.app_context():
            u=User.query.one()
            data=deepcopy(u.progress)
            data['trail'].pop('party')
            data['trail']['teams'][0][0]['hp']=1
            u.progress=data
            u.catch_pokemon(Catch(pokemon_name='muk',hp_stat=100,attack_stat=90,defense_stat=55))
        self.assertIn('Switch teammate',self.client.get('/adventure').text)
        page=self.trail_step('strike')
        self.assertIn('Muk entered the fight',page.text)
        self.assertEqual(400,self.trail_step('swap-1').status_code)

    @patch('app.arena.randbelow',return_value=40)
    @patch('app.trail.choice',return_value='strike')
    def test_backpack_salve(self,*_):
        self.assertIn('/auth/login',self.client.get('/backpack').location)
        self.single()
        self.assertIn('Field salve',self.client.get('/backpack').text)
        self.post('/shop',buy='salve')
        with patch('app.blueprints.main.routes.lookup',return_value=dict(self.wild_info(),hp_stat=110)):
            self.trail_step('start',stop=0)
        self.assertEqual(400,self.trail_step('salve').status_code)
        self.trail_step('strike')
        with self.app.app_context():
            u=User.query.one()
            version=u.revision
            self.assertEqual(u.progress['salve'],1)
            self.assertEqual(u.progress['coins'],38)
        self.assertIn('recovered',self.trail_step('salve').text)
        self.assertIn('trail has changed',self.trail_step('salve',revision=version).text)
        self.assertEqual(400,self.trail_step('salve').status_code)
        with self.app.app_context():
            u=User.query.one()
            self.assertEqual(u.progress['salve'],0)
            self.assertEqual(u.progress['trail']['round'],5)

    def test_signout_needs_post_and_token(self):
        self.single()
        self.assertEqual(self.client.get('/auth/logout').status_code,405)
        self.assertEqual(self.client.post('/auth/logout').status_code,400)
        self.assertEqual(self.client.get('/team').status_code,200)
        self.post('/auth/logout')
        self.assertEqual(self.client.get('/team').status_code,302)

    def test_guide_and_headers(self):
        page=self.client.get('/guide')
        self.assertIn('From first catch',page.text)
        self.assertIn('v1.0.0',page.text)
        self.assertEqual(page.headers['X-Frame-Options'],'DENY')
        self.assertIn('no-store',page.headers['Cache-Control'])
        self.assertEqual(404,self.client.post('/demo').status_code)

    @patch('app.blueprints.main.routes.requests.get',side_effect=requests.ConnectionError('offline'))
    def test_disposable_demo(self,_):
        from demo import demo_app
        client=demo_app().test_client()
        page=client.get('/auth/login')
        token=re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',page.data)[1].decode()
        self.assertEqual(client.post('/demo',data=dict(player=1)).status_code,400)
        self.assertEqual(client.post('/demo',data=dict(player=3,csrf_token=token)).status_code,400)
        home=client.post('/demo',data=dict(player=1,csrf_token=token),follow_redirects=True)
        self.assertIn('Welcome, River',home.text)
        self.assertIn('Using type emblems',home.text)
        self.assertIn('image/svg',client.get('/emblem/electric.svg').content_type)
        rev=re.search(r'name="revision" value="(\d+)"',client.get('/adventure').text)[1]
        encounter=client.post('/adventure',data=dict(revision=rev,action='start',stop=0,csrf_token=token),follow_redirects=True)
        self.assertIn('Switch teammate',encounter.text)
        with self.app.app_context():
            self.assertEqual(User.query.count(),0)

    @patch('app.blueprints.main.routes.requests.get')
    def test_demo_uses_regular_species_data(self, get):
        from demo import demo_app
        def species(url, timeout):
            name = url.rstrip('/').split('/')[-1]
            if name == '25':
                name = 'pikachu'
            response = requests.Response()
            response.status_code = 200
            response.json = lambda: dict(name=name, base_experience=112,
                abilities=[dict(ability=dict(name='static'))],
                sprites=dict(front_default=f'https://images.example/{name}.png'),
                stats=[dict(stat=dict(name=k), base_stat=v)
                       for k,v in [('attack',55),('defense',40),('hp',35)]])
            return response
        get.side_effect = species
        demo = demo_app()
        client = demo.test_client()
        page = client.get('/auth/login')
        token = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',page.data)[1].decode()
        home = client.post('/demo',data=dict(player=1,csrf_token=token),follow_redirects=True)
        self.assertIn('https://images.example/pikachu.png', home.text)
        self.assertNotIn('/emblem/', home.text)
        with demo.app_context():
            self.assertEqual(Catch.query.count(), 10)
            lead = Catch.query.filter_by(pokemon_name='pikachu').one()
            self.assertEqual((lead.hp_stat,lead.attack_stat,lead.defense_stat),(35,55,40))
        recruit = client.post('/pokemon',data=dict(name='25',csrf_token=token))
        self.assertIn('https://images.example/pikachu.png',recruit.text)
        rev = re.search(r'name="revision" value="(\d+)"',client.get('/adventure').text)[1]
        encounter = client.post('/adventure',data=dict(revision=rev,action='start',stop=0,
                                 csrf_token=token),follow_redirects=True)
        self.assertIn('Switch teammate', encounter.text)
        self.assertIn('https://images.example/'+get.call_args.args[0].split('/')[-2]+'.png',encounter.text)
        self.assertNotIn('/emblem/', encounter.text)
        self.assertEqual(self.client.post('/demo').status_code,404)

    def test_collection_portraits(self):
        self.signup('One')
        details=dict(first_name='One',last_name='Trainer',email='one@example.com')
        with self.app.app_context():
            member=Catch(pokemon_name='long-species-name',front_shiny_url='https://example.org/test.png')
            User.query.one().caught_pokemon.append(member)
            db.session.commit()
            key=f'c{member.id}'
            member_id=member.id
        page=self.client.get('/auth/edit_profile')
        self.assertIn('Long Species Name',page.text)
        self.post('/auth/edit_profile',avatar=key,**details)
        self.post('/team',remove_pokemon=member_id)
        self.assertIn('data-icon="long-species-name"',self.client.get('/').text)
        self.assertIn('Long Species Name',self.client.get('/auth/edit_profile').text)
        self.post('/auth/logout')
        self.signup('Two')
        self.assertNotIn('Long Species Name',self.client.get('/auth/edit_profile').text)
        self.post('/auth/edit_profile',avatar=key,**dict(details,email='two@example.com'))
        with self.app.app_context():
            self.assertNotEqual(User.query.filter_by(email='two@example.com').one().avatar,key)
