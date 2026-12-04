"""Capture one actual textured in-game T-pose for each new fighter.

Run from repository root: xvfb-run -a python tools/render_new_characters.py
Uses the production OpenGL renderer, with no generative images or retouching.
Existing character/stage renders are deliberately left untouched.
"""
import ctypes
import math
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import pygame
from PIL import Image
from engine.roster import NEW_CHARACTER_IDS
from engine.mesh import load_character_models
from engine.combat import Fighter
from engine.arena import Arena3D
from engine.math3d import Camera3D, mat4_to_gl_colmajor
from engine.renderer_gl import OpenGLRenderer, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_PROJECTION, GL_MODELVIEW, GL_LIGHT0, GL_LIGHT1, GL_POSITION, GL_FOG, GL_RGBA, GL_UNSIGNED_BYTE

class BindPose:
    def evaluate(self,*args,**kwargs):return {},(0,0,0)

def main():
    pygame.init()
    model,_,weapon=load_character_models()
    renderer=OpenGLRenderer(720,720,model,weapon,Arena3D())
    gl=renderer.gl
    gl.glFinish.argtypes=[];gl.glFinish.restype=None
    gl.glReadPixels.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint,ctypes.c_uint,ctypes.c_void_p]
    gl.glReadPixels.restype=None
    out=ROOT/'visuals-preview';out.mkdir(exist_ok=True)
    for identifier in NEW_CHARACTER_IDS:
        fighter=Fighter(0,character_id=identifier)
        fighter.animator=BindPose();fighter.x=fighter.y=fighter.z=fighter.yaw=fighter.prev_yaw=0
        current_model,current_weapon=renderer._get_char_asset(identifier)
        vertices=[v for p in current_model.parts for v in p.pos]
        ymax=max(v[1] for v in vertices);ymin=min(v[1] for v in vertices)
        span=max(ymax-ymin,max(v[0] for v in vertices)-min(v[0] for v in vertices))
        camera=Camera3D();camera.fov=31;center=(ymax+ymin)/2
        camera.eye=[0,center,span/(2*math.tan(math.radians(15.5)))*1.10]
        camera.target=[0,center,0];camera.update_matrices(720,720)
        gl.glClearColor(.075,.085,.105,1)
        gl.glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT)
        gl.glMatrixMode(GL_PROJECTION);gl.glLoadMatrixf((ctypes.c_float*16)(*mat4_to_gl_colmajor(camera.proj_mat)))
        gl.glMatrixMode(GL_MODELVIEW);gl.glLoadMatrixf((ctypes.c_float*16)(*mat4_to_gl_colmajor(camera.view_mat)))
        gl.glLightfv(GL_LIGHT0,GL_POSITION,(ctypes.c_float*4)(4.5,9.5,6.2,0))
        gl.glLightfv(GL_LIGHT1,GL_POSITION,(ctypes.c_float*4)(-4,3.8,-7.5,0))
        gl.glDisable(GL_FOG)
        triangles=current_weapon.tris;current_weapon.tris=[]
        renderer._draw_fighter_3d(fighter,False,0,0)
        current_weapon.tris=triangles
        gl.glFinish()
        pixels=(ctypes.c_ubyte*(720*720*4))()
        gl.glReadPixels(0,0,720,720,GL_RGBA,GL_UNSIGNED_BYTE,pixels)
        image=Image.frombytes('RGBA',(720,720),bytes(pixels)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB')
        image.save(out/(identifier+'_tpose.png'),optimize=True)
        # Portrait is a crop of the same renderer capture, used by the native HUD.
        head=camera.project((0,1.54,.03),720,720)
        top=camera.project((0,1.89,.03),720,720)
        size=max(80,int((head[1]-top[1])*1.9))
        cx,cy=int(head[0]),int(head[1])
        crop=image.crop((cx-size//2,cy-size//2,cx+size//2,cy+size//2)).resize((128,128),Image.Resampling.LANCZOS)
        crop.save(ROOT/'data/ui'/('portrait_'+identifier+'.png'),optimize=True)
        print('Rendered',identifier,'from actual game assets')
    pygame.quit()

if __name__=='__main__':main()
