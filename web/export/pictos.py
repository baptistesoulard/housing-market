"""Les pictogrammes (cinq marchés, puis cinq pages), en perspective isométrique (charte d'illustration
validée le 2026-12-14, journal 05) : arêtes fines à l'encre, faces dans les neutres chauds
du papier, AUCUNE couleur de donnée.

Ils sont dessinés ici, en coordonnées 3D projetées, et écrits dans
`web/observable/src/components/pictos.js` (GÉNÉRÉ : ne pas l'éditer, relancer
`python web/export/pictos.py`). Un test vérifie que le fichier commité est à jour.
"""
from __future__ import annotations

import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
PICTOS_JS_PATH = os.path.join(_HERE, "..", "observable", "src", "components", "pictos.js")

INK = "#1F2A3C"; TOP = "#FBF8F2"; GAUCHE = "#EDE6D8"; DROITE = "#DCD2BF"
S = 5.2; OX = 40; OY = 50


def P(x, y, z): return (OX + (x - y) * 0.866 * S, OY + (x + y) * 0.5 * S - z * S)
def pts(*l): return " ".join(f"{a:.2f},{b:.2f}" for a, b in (P(*p) for p in l))
def poly(l, fill, sw=1.1): return f'<polygon points="{pts(*l)}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round"/>'
def line(a, b, sw=0.8, dash=""):
    (x1, y1), (x2, y2) = P(*a), P(*b)
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{INK}" stroke-width="{sw}" stroke-linecap="round"{dash}/>'
def boite(x, y, z, w, d, h):
    """Un pavé : faces visibles dessus, gauche (y = y + d), droite (x = x + w)."""
    return (poly([(x, y + d, z), (x + w, y + d, z), (x + w, y + d, z + h), (x, y + d, z + h)], GAUCHE)
            + poly([(x + w, y, z), (x + w, y + d, z), (x + w, y + d, z + h), (x + w, y, z + h)], DROITE)
            + poly([(x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)], TOP))
def fenetres_gauche(x, y, z, w, d, h, nx, nz, m=0.35):
    out = ""; cw = w / nx; ch = h / nz
    for i in range(nx):
        for j in range(nz):
            a = x + i * cw + m * cw; b = x + (i + 1) * cw - m * cw; c = z + j * ch + 0.3 * ch; e = z + (j + 1) * ch - 0.25 * ch
            out += poly([(a, y + d, c), (b, y + d, c), (b, y + d, e), (a, y + d, e)], "#F7F3EA", 0.6)
    return out
def fenetres_droite(x, y, z, w, d, h, ny, nz, m=0.35):
    out = ""; cw = d / ny; ch = h / nz
    for i in range(ny):
        for j in range(nz):
            a = y + i * cw + m * cw; b = y + (i + 1) * cw - m * cw; c = z + j * ch + 0.3 * ch; e = z + (j + 1) * ch - 0.25 * ch
            out += poly([(x + w, a, c), (x + w, b, c), (x + w, b, e), (x + w, a, e)], "#EFE8DA", 0.6)
    return out


def ancien():
    # immeuble à toit mansardé : corps, puis brisis en retrait, lucarnes
    x,y,w,d,h=-3,-2,6,4,6
    s=boite(x,y,0,w,d,h)+fenetres_gauche(x,y,0,w,d,h,3,3)+fenetres_droite(x,y,0,w,d,h,2,3)
    # bandeau d'étage noble
    s+=line((x,y+d,2),(x+w,y+d,2),0.9)+line((x+w,y,2),(x+w,y+d,2),0.9)
    # toit mansardé : brisis incliné
    t=h; r=0.7
    s+=poly([(x,y+d,t),(x+w,y+d,t),(x+w-r,y+d-r,t+1.6),(x+r,y+d-r,t+1.6)],GAUCHE)
    s+=poly([(x+w,y,t),(x+w,y+d,t),(x+w-r,y+d-r,t+1.6),(x+w-r,y+r,t+1.6)],DROITE)
    s+=poly([(x+r,y+r,t+1.6),(x+w-r,y+r,t+1.6),(x+w-r,y+d-r,t+1.6),(x+r,y+d-r,t+1.6)],TOP)
    # cheminée
    s+=boite(x+1.2,y+1,t+1.6,0.7,0.7,1.1)
    return s
def neuf():
    s=""
    x,y,w,d=-3,-1,5,4
    s+=boite(x,y,0,w,d,3)+fenetres_gauche(x,y,0,w,d,3,3,2)+fenetres_droite(x,y,0,w,d,3,2,2)
    # étages en structure : poteaux et dalles
    for z in (3,5):
        for (a,b) in [((x,y+d),(x+w,y+d)),((x+w,y),(x+w,y+d)),((x,y),(x+w,y)),((x,y),(x,y+d))]:
            s+=line((a[0],a[1],z+2 if z==5 else z),(b[0],b[1],z+2 if z==5 else z),0.8)
    for (a,b) in [(x,y+d),(x+w,y+d),(x+w,y),(x+w/2,y+d)]:
        s+=line((a,b,3),(a,b,7),0.8)
    s+=line((x,y+d,5),(x+w,y+d,5),0.6)+line((x+w,y,5),(x+w,y+d,5),0.6)
    # grue : mât, flèche, contre-flèche, câble
    m=(x+w+1.2,y-0.3)
    s+=line((m[0],m[1],0),(m[0],m[1],8.6),1.1)
    s+=line((m[0],m[1]+5.5,8.1),(m[0],m[1]-1.6,8.1),1.0)
    s+=line((m[0],m[1],8.6),(m[0],m[1]+5.5,8.1),0.5)+line((m[0],m[1],8.6),(m[0],m[1]-1.6,8.1),0.5)
    s+=line((m[0],m[1]+4.2,8.1),(m[0],m[1]+4.2,6.4),0.5)
    s+=boite(m[0]-0.4,m[1]-1.9,7.3,0.8,0.9,0.8)
    return s
def locaux():
    x,y,w,d,h=-4.5,-2,9,5,2.2
    s=boite(x,y,0,w,d,h)
    # portes de quai sur la face gauche
    for i in range(3):
        a=x+1+i*2.6; s+=poly([(a,y+d,0),(a+1.6,y+d,0),(a+1.6,y+d,1.5),(a,y+d,1.5)],"#E4DCCB",0.7)
        for k in (0.5,1.0): s+=line((a,y+d,k),(a+1.6,y+d,k),0.4)
    # toiture en sheds, dents perpendiculaires à x
    n=4; pas=w/n
    for i in range(n):
        a=x+i*pas
        s+=poly([(a,y,h),(a,y+d,h),(a+pas*0.35,y+d,h+1.4),(a+pas*0.35,y,h+1.4)],"#F5EFE3",0.9)
        s+=poly([(a+pas*0.35,y,h+1.4),(a+pas*0.35,y+d,h+1.4),(a+pas,y+d,h),(a+pas,y,h)],TOP,0.9)
        s+=poly([(a,y+d,h),(a+pas,y+d,h),(a+pas*0.35,y+d,h+1.4)],GAUCHE,0.9)
    return s
def credit():
    # pile de pièces (cylindres) et une pièce debout : ellipses isométriques
    import math
    def piece(cx,cy,z,r=2.6,e=0.55):
        top=[(cx+r*math.cos(t),cy+r*math.sin(t),z+e) for t in [i*math.pi/18 for i in range(36)]]
        bas=[(cx+r*math.cos(t),cy+r*math.sin(t),z) for t in [i*math.pi/18 for i in range(36)]]
        # contour latéral : moitié avant (vue de face = côté x+y positif)
        av=[i for i in range(36) if math.cos(i*math.pi/18-math.pi/4)>-0.05]
        cote=[bas[i] for i in sorted(av,key=lambda i:((i*10-45)%360))]
        s=""
        side=[top[i] for i in range(36) if math.cos(i*math.pi/18-math.pi/4)>=-0.05]
        # face latérale approximée : polygone haut+bas
        arc=[i for i in range(36) if math.cos(i*math.pi/18-math.pi/4)>=0]
        arc=sorted(arc,key=lambda i:(i*10-315)%360)
        s+=poly([top[i] for i in arc]+[bas[i] for i in reversed(arc)],DROITE,0.9)
        s+=poly(top,TOP,0.9)
        return s
    s=""
    for k in range(4): s+=piece(-1.2,1.2,k*0.62)
    for k in range(2): s+=piece(2.8,-2.4,k*0.62)
    # signe pour cent gravé sur la pièce du haut
    z=4*0.62-0.62+0.55
    import math as _m
    s+=f'<polygon points="{pts(*[(-1.2+1.7*_m.cos(t*_m.pi/18),1.2+1.7*_m.sin(t*_m.pi/18),z) for t in range(36)])}" fill="none" stroke="{INK}" stroke-width="0.5"/>'
    return s

def renovation():
    # maison à deux pans, derrière un échafaudage : le second œuvre se fait sur l'existant
    s = ""
    x, y, w, d, h = -3.6, -3, 6, 4.6, 3.6
    s += boite(x, y, 0, w, d, h) + fenetres_gauche(x, y, 0, w, d, h, 3, 1, 0.28)
    # porte et pignon sur la face droite, faîtage parallèle à x
    c, t = y + d / 2, h + 2.6
    s += poly([(x + w, y, h), (x + w, y + d, h), (x + w, c, t)], DROITE)
    s += poly([(x + w, c - 0.6, 0), (x + w, c + 0.6, 0), (x + w, c + 0.6, 2.1), (x + w, c - 0.6, 2.1)], "#EFE8DA", 0.7)
    s += poly([(x - 0.3, y + d + 0.35, h - 0.35), (x + w + 0.3, y + d + 0.35, h - 0.35), (x + w + 0.3, c, t), (x - 0.3, c, t)], TOP)
    s += boite(x + 1, c - 0.5, t - 0.7, 0.8, 0.8, 1.6)
    # échafaudage devant la façade : deux planchers, quatre montants, une diagonale, un garde-corps
    a, b = y + d + 0.9, y + d + 2.1
    for z in (1.9, 4.1):
        s += poly([(x, a, z), (x + w, a, z), (x + w, b, z), (x, b, z)], "#F7F3EA", 0.8)
    for i in range(4):
        k = x + i * w / 3
        s += line((k, b, 0), (k, b, 5.4), 1.0)
    s += line((x, b, 5.2), (x + w, b, 5.2), 0.7) + line((x, b, 0), (x + w / 3, b, 1.9), 0.6)
    s += line((x + 2 * w / 3, b, 1.9), (x + w, b, 4.1), 0.6)
    return s

# Pictogrammes des autres pages (2026-12-15) : la brique n'y sert qu'au PRÉVU, en pointillé.
BRIQUE = "#B5472F"
DASH = ' stroke-dasharray="2.2 1.6"'
def fil(l, sw=0.9):
    return f'<polygon points="{pts(*l)}" fill="none" stroke="{BRIQUE}" stroke-width="{sw}" stroke-linejoin="round"{DASH}/>'
def fantome(x, y, z, w, d, h):
    return (fil([(x, y + d, z), (x + w, y + d, z), (x + w, y + d, z + h), (x, y + d, z + h)])
            + fil([(x + w, y, z), (x + w, y + d, z), (x + w, y + d, z + h), (x + w, y, z + h)])
            + fil([(x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)]))
def synthese():
    s = boite(-5, -5, -0.6, 10, 10, 0.6)
    for (x, y, h) in [(-4, -4, 2.2), (0.6, -4, 4.4), (-4, 0.6, 3.2), (0.6, 0.6, 1.6)]:
        s += boite(x, y, 0, 3.4, 3.4, h)
    return s
def previsions():
    s = ""
    hs = [2.0, 3.2, 4.4]; fut = [4.0, 3.0]
    for i in range(5):
        k = (i - 2) * 1.75
        if i < 3: s += boite(k - 0.75, -k - 0.75, 0, 1.5, 1.5, hs[i])
        else: s += fantome(k - 0.75, -k - 0.75, 0, 1.5, 1.5, fut[i - 3])
    return s
def passees():
    s = ""
    for i, (h, g) in enumerate([(2.4, 3.1), (3.6, 2.9), (3.0, 3.5)]):
        k = (i - 1) * 2.7
        s += boite(k - 1, -k - 1, 0, 2, 2, h) + fantome(k - 1, -k - 1, 0, 2, 2, g)
    return s
def carte():
    s = boite(-5, -5, -0.5, 10, 10, 0.5)
    hs = [[0.4, 0.8, 1.4], [0.9, 0.3, 1.0], [1.5, 0.6, 0.35]]
    for i in range(3):
        for j in range(3):
            s += boite(-4.5 + i * 3.05, -4.5 + j * 3.05, 0, 2.8, 2.8, hs[j][i])
    return s
def telecharger():
    s = boite(-5, -3.5, 0, 10, 7, 1.3)
    s += poly([(-4, -2.5, 1.3), (4, -2.5, 1.3), (4, 2.5, 1.3), (-4, 2.5, 1.3)], GAUCHE, 0.8)
    s += boite(-2.5, -2, 3.2, 5, 4, 0.25)
    s += line((0, 0, 8.5), (0, 0, 5.2), 1.1) + line((0, 0, 5.2), (-1.3, 1.3, 6.5), 1.1) + line((0, 0, 5.2), (1.3, -1.3, 6.5), 1.1)
    return s

def confronter():
    # deux volumes pesés sur une balance : vos ventes face au marché
    s = boite(-2, -2, 0, 4, 4, 0.5)
    s += line((0, 0, 0.5), (0, 0, 7), 1.2) + line((-4.5, 4.5, 7), (4.5, -4.5, 7), 1.2)
    for k, h in ((-4.5, 1.4), (4.5, 2.6)):
        s += line((k, -k, 7), (k, -k, 4.6), 0.6) + boite(k - 1.6, -k - 1.6, 4.2, 3.2, 3.2, 0.4)
        s += boite(k - 0.9, -k - 0.9, 4.6, 1.8, 1.8, h)
    return s
def fiche():
    # une page debout : un titre et trois petites colonnes
    s = boite(-3.5, -0.4, 0, 7, 0.8, 9)
    for z, x2 in ((7.6, 2.4), (6.5, 0.8)):
        s += line((-2.4, 0.4, z), (x2, 0.4, z), 1.0)
    for x, h in ((-2.4, 2.0), (-0.5, 3.2), (1.4, 2.6)):
        s += poly([(x, 0.4, 1.2), (x + 1.2, 0.4, 1.2), (x + 1.2, 0.4, 1.2 + h), (x, 0.4, 1.2 + h)], DROITE, 0.8)
    return s
def apropos():
    # trois volumes empilés : les sources
    s = ""
    for x, y, z, w, d in ((-4.5, -3.5, 0, 9, 7), (-3.5, -3, 1.8, 7.5, 6), (-4, -2.5, 3.6, 7, 5.5)):
        s += boite(x, y, z, w, d, 1.8) + line((x, y + d, z + 0.9), (x + w, y + d, z + 0.9), 0.5)
    return s
def contact():
    # une enveloppe posée à plat, rabat fermé
    s = boite(-5, -3.5, 0, 10, 7, 1)
    s += line((-5, -3.5, 1), (0, 0.6, 1), 0.9) + line((0, 0.6, 1), (5, -3.5, 1), 0.9)
    s += line((-5, 3.5, 1), (-1.4, -0.55, 1), 0.6) + line((5, 3.5, 1), (1.4, -0.55, 1), 0.6)
    return s

PICTOS = {"ancien": ancien, "neuf": neuf, "locaux": locaux, "credit": credit, "renovation": renovation,
          "synthese": synthese, "previsions": previsions, "passees": passees, "carte": carte,
          "telecharger": telecharger, "confronter": confronter, "fiche": fiche,
          "apropos": apropos, "contact": contact}
LIBELLES = {"ancien": "Logement ancien", "neuf": "Logement neuf",
            "locaux": "Construction non résidentielle", "credit": "Crédit",
            "renovation": "Rénovation",
            "synthese": "Synthèse", "previsions": "Prévision", "passees": "Le modèle face au réel",
            "carte": "Carte des départements", "telecharger": "Télécharger les données",
            "confronter": "Confronter vos ventes", "fiche": "Fiche du mois", "apropos": "À propos",
            "contact": "Me contacter"}


def contenu_js() -> str:
    lignes = ["// GÉNÉRÉ par web/export/pictos.py : ne pas éditer à la main.",
              "// Les pictogrammes de marché de la charte d'illustration (journal 05, 2026-12-14).",
              "const PICTOS = {"]
    for cle, f in PICTOS.items():
        lignes.append(f'  {cle}: `{f()}`,')
    lignes += ["};", "",
               "/** Un pictogramme de marché en SVG décoratif (aria-hidden), ou null si la clé est inconnue. */",
               "export function picto(cle, {taille = 56, classe = \"hm-picto\"} = {}) {",
               "  if (!PICTOS[cle]) return null;",
               "  const t = document.createElement(\"template\");",
               "  t.innerHTML = `<svg class=\"${classe}\" viewBox=\"0 0 80 80\" width=\"${taille}\" height=\"${taille}\" aria-hidden=\"true\" focusable=\"false\">${PICTOS[cle]}</svg>`;",
               "  return t.content.firstChild;",
               "}", ""]
    return "\n".join(lignes)


def write_pictos_js(path: str = PICTOS_JS_PATH) -> str:
    txt = contenu_js()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    return txt


if __name__ == "__main__":
    write_pictos_js()
    print("pictos.js écrit")
