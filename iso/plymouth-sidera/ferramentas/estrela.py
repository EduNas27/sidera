#!/usr/bin/env python3
"""Refaz o tema da estrela (../tema-estrela) a partir do da Vésper: as quatro imagens e o roteiro.   estrela.py <cópia da pasta tema>
Trabalha numa cópia: o que mudar nela é o que vai para tema-estrela."""
import sys, numpy as np
from PIL import Image
T=sys.argv[1]+"/"
def estrela(w,h,cx,cy,r,luz):
    k=3; y,x=np.mgrid[0:h*k,0:w*k].astype(np.float32); x=np.abs((x+.5)/k-cx)/r; y=np.abs((y+.5)/k-cy)/r
    d=np.where(True,x**.5+y**.5,0); f=np.clip((1-d)*r*.55+.5,0,1)
    f=f.reshape(h,k,w,k).mean((1,3))
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32); q=np.hypot(xx-cx,yy-cy)/r
    brilho=(.62*np.exp(-(q/.42)**2)+.34*np.exp(-(q/.95)**2)+.12*np.exp(-(q/1.7)**2))*np.clip((min(cx,w-cx,cy,h-cy)/r-q)/.5,0,1)
    azul=np.array([88,140,255.]); nucleo=np.array([236,243,255.]); borda=np.array([176,204,255.])
    m=np.clip(q/.75,0,1)[...,None]; cor=nucleo*(1-m)+borda*m
    if luz: a=azul*brilho[...,None]; return (a*(1-f[...,None])+cor*f[...,None]).clip(0,255)
    a=np.array([20,26,48.])*brilho[...,None]*.5; return (a*(1-f[...,None])+np.array([40,48,82.])*f[...,None]).clip(0,255)
ac=estrela(780,840,420,430,150,1); ap=estrela(780,840,420,430,150,0)
Image.fromarray(ac.astype("uint8")).save(T+"aberta.png"); Image.fromarray(ap.astype("uint8")).save(T+"fechada.png")
s=estrela(700,700,350,350,150,1); al=s.max(2)
Image.fromarray(np.dstack([np.where(al[...,None]>0,s/np.maximum(al,1)[...,None]*255,0),al]).clip(0,255).astype("uint8"),"RGBA").save(T+"estrela-so.png")
Image.new("RGBA",(2,2),(0,0,0,0)).save(T+"olhos.png")
p=T+"sidera.script"; t=open(p).read()
for a,b in (('Math.Cos(a) * 225 * o.r;  y = Math.Sin(a) * 58 * o.r','Math.Cos(a) * 330 * o.r;  y = Math.Sin(a) * 92 * o.r'),("if (d < 90) op = 0.45 * d / 90","if (d < 120) op = 0.45 * d / 120"),("(632 + y - x * 0.17)","(470 + y - x * 0.17)"),
  ('Math.Cos(a) * 225 * raio;  y = Math.Sin(a) * 58 * raio','Math.Cos(a) * 330 * raio;  y = Math.Sin(a) * 92 * raio'),("(618 + 14 * (1 - p) + y - x * 0.17)","(470 + y - x * 0.17)"),('imagem("estrela-so"), 705, 363','imagem("estrela-so"), 610, 120'),
  ('imagem("estrela-apagada"), 599, 341','imagem("fechada"), 540, 40'),("(620 + y * 106)","(470 + y * 150)"),("Math.Cos(a) * 348","Math.Cos(a) * 370")):
    assert t.count(a)==1,a; t=t.replace(a,b)
open(p,"w").write(t)
