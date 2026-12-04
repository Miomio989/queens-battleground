"""Build a compact portable demo without modifying full-resolution source assets.

Run: python tools/package_demo.py
Requires Pillow at build time. The archive runs with the same pygame-only runtime.
Full-resolution contributor textures/portraits stay intact in data/; only exported
copies are resized and palette-optimized. Concepts, previews, build tools, caches,
user settings, credentials and development dependencies are never packaged.
"""
import io
import sys
import zipfile
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.roster import NEW_CHARACTER_IDS


def compact_image(content,limit,colors=128):
    image=Image.open(io.BytesIO(content)).convert('RGBA')
    image.thumbnail((limit,limit),Image.Resampling.LANCZOS)
    image=image.quantize(colors=colors,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE)
    output=io.BytesIO();image.save(output,format='PNG',optimize=True)
    return output.getvalue()


def main():
    files=[ROOT/'qb.py',ROOT/'LICENSE']
    files+=sorted((ROOT/'engine').glob('*.py'))
    files+=sorted(p for p in (ROOT/'data').rglob('*') if p.is_file() and p.name!='qb_config.json' and '__pycache__' not in p.parts)
    exported={}
    for path in files:
        name=path.relative_to(ROOT).as_posix();content=path.read_bytes()
        if name.startswith('data/textures/') and path.suffix=='.png' and any(path.name.startswith(cid+'_') for cid in NEW_CHARACTER_IDS):
            # Faces retain extra texel density; other details remain readable at 480p.
            limit=256 if path.name.endswith('_head.png') else 128
            content=compact_image(content,limit,128)
        elif name.startswith('data/ui/portrait_') and any(cid in path.name for cid in NEW_CHARACTER_IDS):
            content=compact_image(content,128,128)
        exported[name]=content
    instructions='''QUEEN'S BATTLEGROUND — PORTABLE CHARACTER EXPANSION

Run qb.py with Python 3.10+ and pygame installed. On Windows, double-click qb.py.
Menu: Left/Right chooses P1; Q/E chooses CPU; C / Tab changes livery.
Up/Down chooses Player vs CPU or CPU vs CPU. Enter begins.
WASD move; J light chain; K heavy; L guard break; U special; I guard;
O Sovereign Art; Space jump; Shift dash. Esc pauses/returns.
F2: 480p/720p. F3: OpenGL/software. M: mute.

This compact export uses the same models, moves, animations and audio as the
source game, with resized runtime texture copies. Full-resolution artwork,
concepts, rebuild tools, tests and renderer captures remain in the source repo.
All settings stay inside this game's data subfolder. No account is required.
Source: https://github.com/Miomio989/queens-battleground
'''
    exported['START-HERE.txt']=instructions.encode()
    unpacked=sum(len(content) for content in exported.values())
    if unpacked>=10_000_000:
        raise RuntimeError('Portable runtime exceeds 10 MB budget: '+str(unpacked))
    out=ROOT/'dist';out.mkdir(exist_ok=True)
    target=out/'queens-battleground-portable.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,content in sorted(exported.items()):
            info=zipfile.ZipInfo('queens-battleground/'+name,date_time=(2026,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16
            archive.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    print('Portable archive:',target.name,target.stat().st_size,'bytes')
    print('Unpacked runtime:',unpacked,'bytes; hard budget: 10,000,000')
    return target

if __name__=='__main__':main()
