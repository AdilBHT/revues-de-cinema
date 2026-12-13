"""Dessine l'icône du site des Cahiers : une page de revue avec une bande de film,
et une loupe jaune par-dessus (couleurs du site). Produit cahiers.ico et cahiers.png."""
import os
from PIL import Image, ImageDraw

ICI = os.path.dirname(os.path.abspath(__file__))
S = 1024  # dessin en grand, réduit ensuite (bords lisses)
NOIR, PAPIER, JAUNE, GRIS, GRIS_FONCE = "#161512", "#f6f3ec", "#f2c200", "#b9b4a8", "#3a3833"

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# fond
d.rounded_rectangle((40, 40, 984, 984), radius=200, fill=NOIR)

# page de revue
d.rounded_rectangle((190, 150, 690, 830), radius=28, fill=PAPIER)
# bande de film (image de l'article)
d.rectangle((240, 205, 640, 430), fill=GRIS_FONCE)
for x in range(258, 640, 64):
    d.rectangle((x, 218, x + 30, 240), fill=PAPIER)
    d.rectangle((x, 395, x + 30, 417), fill=PAPIER)
d.rectangle((262, 258, 450, 378), fill="#57534b")
d.rectangle((462, 258, 618, 378), fill="#57534b")
# lignes de texte
for y, fin in ((480, 640), (540, 610), (600, 640), (660, 560), (720, 620)):
    d.rounded_rectangle((240, y, fin, y + 26), radius=13, fill=GRIS)

# loupe : manche puis anneau
cx, cy, r = 640, 640, 205
fx = 850  # bout du manche, arrondi
d.line((cx + 120, cy + 120, fx, fx), fill=NOIR, width=150)
d.ellipse((fx - 75, fx - 75, fx + 75, fx + 75), fill=NOIR)
d.line((cx + 120, cy + 120, fx, fx), fill=JAUNE, width=104)
d.ellipse((fx - 52, fx - 52, fx + 52, fx + 52), fill=JAUNE)
d.ellipse((cx - r - 22, cy - r - 22, cx + r + 22, cy + r + 22), fill=NOIR)
d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=JAUNE)

# verre : texte grossi, découpé en rond
verre = Image.new("RGBA", (S, S), (0, 0, 0, 0))
v = ImageDraw.Draw(verre)
ri = r - 62
v.rectangle((cx - ri, cy - ri, cx + ri, cy + ri), fill="#fffbef")
v.rounded_rectangle((cx - 120, cy - 70, cx + 150, cy - 26), radius=22, fill=GRIS_FONCE)
v.rounded_rectangle((cx - 120, cy + 22, cx + 70, cy + 66), radius=22, fill=GRIS_FONCE)
masque = Image.new("L", (S, S), 0)
ImageDraw.Draw(masque).ellipse((cx - ri, cy - ri, cx + ri, cy + ri), fill=255)
img.paste(verre, (0, 0), masque)

grande = img.resize((256, 256), Image.LANCZOS)
grande.save(os.path.join(ICI, "cahiers.png"))
grande.save(os.path.join(ICI, "cahiers.ico"),
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

# planche d'aperçu (différentes tailles) pour vérifier la lisibilité
planche = Image.new("RGB", (620, 280), "#e9e6df")
x = 10
for t in (256, 128, 64, 48, 32, 16):
    planche.paste(img.resize((t, t), Image.LANCZOS), (x, 10), img.resize((t, t), Image.LANCZOS))
    x += t + 10
planche.save(os.path.join(os.environ.get("APERCU_DIR", ICI), "apercu_icone.png"))
print("ok")
