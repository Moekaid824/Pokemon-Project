"""Reproducible AI scrimmages. No network, database or account writes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from unittest.mock import patch
from app import arena

SEED = 824
POOL = [('electric',35,55,40), ('poison',105,105,75), ('normal',160,110,65),
        ('psychic',106,110,90), ('water',85,92,103), ('grass',80,82,83),
        ('fire',78,84,78), ('ice',90,85,70), ('ground',76,95,80), ('ghost',60,65,60)]


def team(rng):
    return [dict(name=t.title(),types=[t],hp=h,maximum=h,attack=a,defense=d)
            for t,h,a,d in rng.sample(POOL,5)]


def run(pairs=250):
    print('Seed',SEED,'rules',sha256(Path(arena.__file__).read_bytes()).hexdigest()[:12])
    for policy in ['Hard','Guard']:
        results=Counter()
        trace=sha256()
        for i in range(pairs):
            for first in [0,1]:
                rng=Random(SEED+i)
                state=dict(teams=[team(rng),team(rng)],potions=[2,2],turn=first,
                           round=1,log=[],difficulty='Hard')
                with patch.object(arena,'randbelow',rng.randrange):
                    for turn in range(200):
                        side=state['turn']
                        action='guard' if policy=='Guard' and side==0 else arena.choose(state)
                        done=arena.resolve(state,action)
                        trace.update(state['log'][0].encode())
                        results['turns']+=1
                        if done:
                            results['first wins']+=int(first==side)
                            results['left wins']+=int(side==0)
                            break
                    else:
                        results['timeouts']+=1
        print(policy,'vs Hard',2*pairs,dict(results),trace.hexdigest()[:12])


if __name__=='__main__':
    run()
