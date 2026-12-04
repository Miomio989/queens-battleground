"""Regression coverage for roster isolation, mechanics, rigging and CPU play.
Run: python -m unittest discover -s tests -p test_characters.py -v
"""
import math
import unittest
from pathlib import Path
from engine.roster import ROSTER, CHARACTER_IDS, NEW_CHARACTER_IDS, build_moves
from engine.combat import Fighter, CombatEngine, FighterInput, ProjectileWave, MOVES
from engine.character_motion import CharacterAnimator
from engine.mesh import load_character_asset as load_character_models
from engine.ai import FighterAI
from engine.math3d import Camera3D

ROOT=Path(__file__).resolve().parents[1]

class CharacterTests(unittest.TestCase):
    def test_complete_unique_roster(self):
        self.assertEqual(len(ROSTER),10)
        self.assertEqual({ROSTER[c]['concept'] for c in NEW_CHARACTER_IDS},set(range(1,10)))
        fingerprints=set()
        for identifier in CHARACTER_IDS:
            f=Fighter(0,character_id=identifier)
            self.assertEqual(set(f.moves),set(MOVES))
            fingerprints.add(tuple((m['startup'],m['damage'],m['range']) for m in f.moves.values()))
            for move in f.moves.values():
                self.assertGreater(move['startup'],0)
                self.assertGreater(move['active'],0)
                self.assertGreater(move['recovery'],0)
                for tick in move.get('multi_hits',()):
                    self.assertTrue(move['startup']<=tick<move['startup']+move['active'])
        self.assertEqual(len(fingerprints),len(CHARACTER_IDS))

    def test_moves_are_not_shared(self):
        a=Fighter(0,character_id='isolde');b=Fighter(1,character_id='isolde')
        a.moves['light_1']['damage']=1
        self.assertNotEqual(a.moves,b.moves)
        self.assertEqual(MOVES['light_1']['damage'],75)

    def test_invalid_selection_falls_back(self):
        self.assertEqual(Fighter(0,character_id='missing').character_id,'mireille')

    def test_selection_persists_round_and_rematch(self):
        engine=CombatEngine();engine.start_match(True,0,1,'nyx','akane')
        engine.start_round()
        self.assertEqual((engine.p1.character_id,engine.p2.character_id),('nyx','akane'))
        self.assertEqual(engine.p1.name,ROSTER['nyx']['name'])

    def test_resource_costs_and_cooldowns(self):
        for identifier in CHARACTER_IDS:
            f=Fighter(0,character_id=identifier);f.rage=0
            self.assertFalse(f.start_move('super_rites'))
            f.rage=100;self.assertTrue(f.start_move('special_wave'))
            self.assertFalse(f.start_move('special_wave'))
            self.assertGreaterEqual(f.rage,0)

    def test_projectile_keeps_owner_data(self):
        f=Fighter(0,character_id='nyx');md=f.moves['special_wave']
        p=ProjectileWave(0,0,1,0,0,(255,255,255),(128,0,255),speed=md['wave_speed'],life=md['wave_life'],radius=md['wave_radius'],style='nyx',move_data=md)
        self.assertEqual(p.speed,6.2)
        self.assertEqual(p.life,1.9)
        md['damage']=0
        self.assertEqual(p.move_data['damage'],135)

    def test_frost_chill_resets_and_expires(self):
        e=CombatEngine();e.start_match(False,0,1,'isolde','vesper');cam=Camera3D()
        e._deliver_hit(e.p1,e.p2,e.p1.moves['special_wave'],(0,1,0),0,cam)
        self.assertEqual(e.p2.chill_frames,45)
        for _ in range(46):e._step_fighter_logic(e.p2,e.p1,FighterInput(),1/60,cam)
        self.assertEqual(e.p2.chill_frames,0)
        e.p2.chill_frames=10;e.start_round();self.assertEqual(e.p2.chill_frames,0)

    def test_oni_armor_has_bounded_window(self):
        e=CombatEngine();e.start_match(False,0,1,'lisette','akane');cam=Camera3D()
        e.p2.start_move('heavy_cleave');e.p2.state_frames=3;hp=e.p2.hp
        e._deliver_hit(e.p1,e.p2,e.p1.moves['light_1'],(0,1,0),0,cam)
        self.assertEqual(e.p2.state,'heavy_cleave')
        self.assertLess(hp-e.p2.hp,e.p1.moves['light_1']['damage'])
        e.p2.state_frames=e.p2.moves['heavy_cleave']['startup']+e.p2.moves['heavy_cleave']['active']
        e._deliver_hit(e.p1,e.p2,e.p1.moves['light_1'],(0,1,0),0,cam)
        self.assertNotEqual(e.p2.state,'heavy_cleave')

    def test_lifesteal_is_capped(self):
        e=CombatEngine();e.start_match(False,0,1,'vesper','nyx');e.p1.hp=999
        e._deliver_hit(e.p1,e.p2,e.p1.moves['special_wave'],(0,1,0),0,Camera3D())
        self.assertEqual(e.p1.hp,1000)

    def test_projectile_does_not_inherit_owners_later_super(self):
        e=CombatEngine();e.start_match(False,0,1,'vesper','akane')
        e.p2.start_move('heavy_cleave');e.p2.state_frames=3
        original_wave=dict(e.p1.moves['special_wave'])
        e.p1.state='super_rites'
        e._deliver_hit(e.p1,e.p2,original_wave,(0,1,0),0,Camera3D())
        self.assertEqual(e.p2.state,'heavy_cleave')

    def test_gl_elemental_effect_constants_exist(self):
        import ast
        source=(ROOT/'engine/renderer_gl.py').read_text()
        tree=ast.parse(source)
        assigned={n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}
        used={n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load) and n.id.startswith('GL_')}
        self.assertFalse(used-assigned, 'Undefined OpenGL constants: '+str(used-assigned))

    def test_all_assets_and_bind_pose(self):
        for identifier in NEW_CHARACTER_IDS:
            lod0,lod1,weapon=load_character_models(identifier)
            self.assertGreater(len(weapon.tris),20)
            self.assertLess(sum(p.n_tris for p in lod1.parts),6500)
            for model in (lod0,lod1):
                _,matrices=model.compute_skin_matrices((0,0,0),0,{})
                for p in model.parts:
                    self.assertTrue((ROOT/'data/textures'/p.texture).exists())
                    self.assertEqual(len(p.tris),len(p.tri_rgb))
                    vertices,_=model.skin_submesh_py(p,matrices)
                    for a,b in zip(vertices,p.pos):
                        self.assertTrue(all(math.isfinite(v) for v in a))
                        self.assertLess(max(abs(a[i]-b[i]) for i in range(3)),1e-5)
            self.assertTrue((ROOT/'data/audio/sfx'/(identifier+'_swing.ogg')).exists())

    def test_all_motions_are_finite(self):
        signatures=set()
        for identifier in NEW_CHARACTER_IDS:
            f=Fighter(0,character_id=identifier)
            for state in f.moves:
                for t in (0,.2,.5,.8,1):
                    pose,off=f.animator.evaluate(1/60,2,state,t,0,0,0,0)
                    self.assertTrue(all(math.isfinite(v) for values in pose.values() for v in values))
                    if state=='light_1' and t==.5:signatures.add(pose['R_UpperArm'])
        self.assertEqual(len(signatures),len(NEW_CHARACTER_IDS))

    def test_seeded_cpu_matchups(self):
        for n,identifier in enumerate(NEW_CHARACTER_IDS):
            e=CombatEngine();e.start_match(True,0,1,identifier,NEW_CHARACTER_IDS[(n+1)%len(NEW_CHARACTER_IDS)])
            cam=Camera3D();a=FighterAI(seed=400+n);b=FighterAI(seed=500+n)
            for _ in range(2100):
                i1=a.think(1/60,e.p1,e.p2,e.projectiles) if e.phase=='FIGHT' else FighterInput()
                i2=b.think(1/60,e.p2,e.p1,e.projectiles) if e.phase=='FIGHT' else FighterInput()
                e.step(1/60,i1,i2,cam)
                self.assertTrue(math.isfinite(e.p1.x+e.p2.x))
                self.assertGreaterEqual(e.p1.hp,0)
                self.assertGreaterEqual(e.p2.hp,0)

if __name__=='__main__':unittest.main()
