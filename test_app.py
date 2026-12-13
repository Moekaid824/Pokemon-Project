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
        credentials = dict(email=name+'@example.com', password='test123')
        details = dict(first_name=name, last_name='Trainer', confirm_password='test123', **credentials)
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
        self.client.get('/auth/logout')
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
        page=self.post('/auth/edit_profile',first_name='One',last_name='Trainer',
                       email='one@example.com',avatar='🐼')
        self.assertIn('🐼',page.text)
        with self.app.app_context():
            self.assertEqual(User.query.one().avatar,'🐼')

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
