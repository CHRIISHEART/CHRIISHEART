"""
Transforme le dessin préparé (photo/photo-prep.png) en grille de pixels « écran LED »
pour la carte cards/led.svg.

À lancer sur ton ordinateur quand le dessin change :
    .venv\\Scripts\\python.exe scripts/make_led_grid.py

Sortie : data/led-portrait.json  ->  {"n": N, "rows": ["0123...", ...]}
chaque chiffre = luminosité de la case (0 = éteinte, 9 = à fond).
Aperçu : photo/led-apercu.png
"""
import json
import os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
INP = os.path.join(ROOT, "photo", "photo-prep.png")
OUT = os.path.join(ROOT, "data", "led-portrait.json")
APERCU = os.path.join(ROOT, "photo", "led-apercu.png")

N = 52            # nombre de cases par côté
LINES = 0.9       # force des traits noirs (yeux, sourcils, bouche)
MIN_ON = 1        # une case de la silhouette n'est jamais complètement éteinte

# dessin déjà préparé par prep_photo.py : gris sur fond blanc, carré
gray = np.array(Image.open(INP).convert("L"))
# fond = blanc relié au bord de l'image (la peau blanche est entourée de traits noirs)
h, w = gray.shape
flood = (gray > 235).astype(np.uint8)
mask = np.zeros((h + 2, w + 2), np.uint8)
for sx, sy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
    if flood[sy, sx]:
        cv2.floodFill(flood, mask, (sx, sy), 2)
alpha = (flood != 2).astype(np.float32)
alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))

smooth = cv2.bilateralFilter(gray, 9, 40, 9)
tone = smooth.astype(np.float32) / 255
fine = cv2.GaussianBlur(smooth, (0, 0), 2).astype(np.float32)
coarse = cv2.GaussianBlur(smooth, (0, 0), 8).astype(np.float32)
lines = np.clip((coarse - fine) / 35.0, 0, 1)
lum = np.clip(tone - LINES * lines, 0, 1)

# recadrage carré : tête et épaules
ys, xs = np.where(alpha > .5)
side = int((ys.max() - ys.min()) * 1.02)
cx = (xs.min() + xs.max()) // 2
y0 = max(ys.min() - side // 50, 0)
x0 = max(cx - side // 2, 0)
lum = lum[y0:y0 + side, x0:x0 + side]
alpha = alpha[y0:y0 + side, x0:x0 + side]
small = cv2.resize(lum, (N, N), interpolation=cv2.INTER_AREA)
amask = cv2.resize(alpha, (N, N), interpolation=cv2.INTER_AREA)

rows = []
for y in range(N):
    row = ""
    for x in range(N):
        if amask[y, x] < .45:
            row += "0"
        else:
            v = small[y, x] ** 1.6          # plus de contraste dans les clairs
            row += str(max(MIN_ON, min(9, round(v * 9))))
    rows.append(row)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"n": N, "rows": rows}, f, indent=0)
print("wrote", OUT, "cases allumées :", sum(c != "0" for r in rows for c in r))

# aperçu rapide en rouge
cell = 10
img = np.zeros((N * cell, N * cell, 3), np.uint8)
for y, r in enumerate(rows):
    for x, c in enumerate(r):
        v = int(c) / 9
        col = (int(30 + 225 * v), int(20 + 60 * v * v), int(25 + 40 * v * v)) if c != "0" else (18, 10, 12)
        img[y * cell + 1:(y + 1) * cell - 1, x * cell + 1:(x + 1) * cell - 1] = col
Image.fromarray(img).save(APERCU)
print("aperçu :", APERCU)
