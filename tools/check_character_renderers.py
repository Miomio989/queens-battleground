"""Exercise every new fighter in both production renderers.
Run on a display or: xvfb-run -a python tools/check_character_renderers.py
No screenshots or user settings are written by this check.
"""
import os
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import pygame
from engine.game import QueensBattlegroundApp
from engine.roster import NEW_CHARACTER_IDS
from engine.config import FIXED_DT


def main():
    for backend in ('sw','gl'):
        app=QueensBattlegroundApp(force_res='480p',force_backend=backend,force_mute=True)
        if app.renderer.NAME.lower()!=backend:
            raise RuntimeError('Requested renderer unavailable: '+backend)
        for i,identifier in enumerate(NEW_CHARACTER_IDS):
            app.ui_state['p1_char']=identifier
            app.ui_state['p2_char']=NEW_CHARACTER_IDS[(i+1)%6]
            app._start_selected_mode()
            app.combat.phase='FIGHT'
            for move in ('light_1','heavy_cleave','heavy_thrust','special_wave','special_launcher','super_rites'):
                app.combat.p1.reset_for_round(0)
                app.combat.p2.reset_for_round(1)
                app.combat.p1.rage=100
                app.combat.p1.start_move(move)
                md=app.combat.p1.moves[move]
                app.combat.p1.state_frames=md['startup']+md['active']//2
                app.step_once(FIXED_DT)
            app.ui_state['screen']='TITLE';app.combat.phase='TITLE'
            app.step_once(FIXED_DT)
            print(backend.upper(),identifier,'title, HUD, rig, weapons and six attack poses OK')
        app.renderer.resize(1280,720);app.hud.resize(1280,720)
        app.step_once(FIXED_DT)
        pygame.quit()
        print(backend.upper(),'resolution reset OK')

if __name__=='__main__':main()
