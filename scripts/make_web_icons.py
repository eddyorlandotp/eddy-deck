"""Genera los iconos PNG del acceso web a partir del diseño de ui/icon.svg.

iOS no acepta SVG como icono de pantalla de inicio. Se dibuja sin esquinas
transparentes porque el sistema aplica su propio redondeo.

Uso:  .build\\venv\\Scripts\\python.exe scripts\\make_web_icons.py
"""
from pathlib import Path
from PIL import Image, ImageDraw

BLUE=(0x33,0x77,0xf3,255);WHITE=(255,255,255,255)
UI=Path(__file__).resolve().parents[1]/'ui'

def draw(size):
    scale=8;side=128*scale
    image=Image.new('RGBA',(side,side),BLUE);pen=ImageDraw.Draw(image)
    s=lambda value:round(value*scale)
    for x,y in ((27,27),(70,27),(27,70)):
        pen.rounded_rectangle((s(x),s(y),s(x+31),s(y+31)),radius=s(9),fill=WHITE)
    # Triángulo de "abrir" con esquinas redondeadas: relleno más un trazo del mismo color.
    points=[(s(76),s(76)),(s(76),s(96)),(s(97),s(85))]
    pen.polygon(points,fill=WHITE)
    pen.line(points+points[:2],fill=WHITE,width=s(12),joint='curve')
    for x,y in points:pen.ellipse((x-s(6),y-s(6),x+s(6),y+s(6)),fill=WHITE)
    return image.resize((size,size),Image.LANCZOS).convert('RGB')

if __name__=='__main__':
    for name,size in (('apple-touch-icon.png',180),('icon-192.png',192),('icon-512.png',512)):
        draw(size).save(UI/name,optimize=True);print(name,size)
