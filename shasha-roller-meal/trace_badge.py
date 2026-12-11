#!/usr/bin/env python3
"""One-colour (white) Proudly Zimbabwean badge from the supplied colour logo.

The source is tiny (100 px), so: the ring is rebuilt as a clean circle, the ring
lettering is re-set (angles / sizes measured per letter from the source), and only
the star + bird are traced (8x upsampled, smoothed). Colours map to one ink:
green ring, yellow band, red star, yellow bird -> white; black disc / outlines and
the white letters -> knocked out (the bag's navy shows through).
Writes trace/pz_inner.svg and trace/pz.json.
"""
import json, os, subprocess, sys
import cv2
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace")
src = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED)
U = 8
big = cv2.resize(src, None, fx=U, fy=U, interpolation=cv2.INTER_CUBIC)
alpha = big[..., 3] if big.shape[2] == 4 else np.full(big.shape[:2], 255, np.uint8)
bgr = big[..., :3]
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
H, Sa, V = [cv2.GaussianBlur(hsv[..., i].astype(np.float32), (0, 0), 2.5) for i in range(3)]
inside = alpha > 128

# circle geometry
cnts, _ = cv2.findContours(inside.astype(np.uint8) * 255, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
(cx, cy), R = cv2.minEnclosingCircle(max(cnts, key=cv2.contourArea))
yy, xx = np.mgrid[:big.shape[0], :big.shape[1]]
rr = np.hypot(xx - cx, yy - cy)

black = inside & (V < 85)
white = inside & (Sa < 60) & (V > 190)
ink = inside & ~black & ~white            # green, yellow, red -> one white ink

# black disc radius: median radius where black begins, scanning outward-in along rays
radii = []
for ang in np.linspace(0, 2 * np.pi, 360, endpoint=False):
    for r in np.arange(R * 0.95, R * 0.3, -1):
        x, y = int(cx + r * np.cos(ang)), int(cy + r * np.sin(ang))
        if black[y, x]:
            radii.append(r); break
r_disc = float(np.percentile(radii, 50))
# ring lettering: white blobs in the outer band
band = (rr > r_disc * 1.08) & (rr < R * 0.97)
n, lab, st, cen = cv2.connectedComponentsWithStats((white & band).astype(np.uint8))
letters = []
for i in range(1, n):
    if st[i, 4] < 60:
        continue
    pts = np.column_stack(np.nonzero(lab == i))
    r_ = np.hypot(pts[:, 1] - cx, pts[:, 0] - cy)
    ang = (np.degrees(np.arctan2(cen[i][0] - cx, -(cen[i][1] - cy))) + 360) % 360  # clockwise from top
    letters.append({"angle": float(ang), "r_in": float(r_.min()), "r_out": float(r_.max()),
                    "area": int(st[i, 4])})
letters.sort(key=lambda d: d["angle"])

# inner artwork: star + bird inside the disc
# bird (yellow) and star (red) are one ink here: keep a navy gap between them
yellow = inside & (H > 15) & (H < 40) & (Sa > 90) & (V > 120)
red = inside & ((H < 10) | (H > 165)) & (Sa > 90) & (V > 80)
disc = rr < r_disc + 0.5 * U
bird = cv2.morphologyEx((yellow & disc).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
gap = cv2.dilate(bird, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2.2 * U), int(2.2 * U)))) > 0
inner = (bird > 0) | (ink & disc & ~yellow & ~gap) | (red & disc & ~gap)
inner = cv2.morphologyEx(inner.astype(np.uint8) * 255, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
cv2.imwrite(os.path.join(OUT, "pz_inner.png"), inner)
pbm = os.path.join(OUT, "pz_inner.pbm")
cv2.imwrite(pbm, cv2.bitwise_not(inner))
subprocess.run(["potrace", pbm, "-s", "-o", os.path.join(OUT, "pz_inner.svg"),
                "-t", "120", "-a", "1.2", "-O", "0.4", "--flat"], check=True)
json.dump({"cx": cx, "cy": cy, "R": R, "r_disc": r_disc, "letters": letters,
           "size": [big.shape[1], big.shape[0]]}, open(os.path.join(OUT, "pz.json"), "w"), indent=1)
print("R", R, "r_disc", r_disc, "letters", len(letters))
for l in letters:
    print(round(l["angle"], 1), round(l["r_in"]), round(l["r_out"]), l["area"])

# ---- line-art centre (star with inset line, bird outlines, plinth star) as printed on
# the bag: taken from the bag-photo trace (trace_logo.py -> trace/badge_art.png), which
# has far more detail than the 100 px colour logo. Ring is drawn crisp in build_svg.py.
RING_IN = 0.70                     # navy disc edge, measured from the bag photo trace
bm = cv2.imread(os.path.join(OUT, "badge_art.png"), 0)
Bb = json.load(open(os.path.join(OUT, "badge.json")))
bcx, bcy, bR = Bb["cx"], Bb["cy"], Bb["r"] - 10
yy, xx = np.mgrid[:bm.shape[0], :bm.shape[1]]
centre = ((bm > 0) & (np.hypot(xx - bcx, yy - bcy) < (RING_IN + 0.012) * bR)).astype(np.uint8) * 255
cv2.imwrite(os.path.join(OUT, "pz_centre.png"), centre)
pbm = os.path.join(OUT, "pz_centre.pbm")
cv2.imwrite(pbm, cv2.bitwise_not(centre))
subprocess.run(["potrace", pbm, "-s", "-o", os.path.join(OUT, "pz_centre.svg"),
                "-t", "40", "-a", "1.1", "-O", "0.3", "--flat"], check=True)
d = json.load(open(os.path.join(OUT, "pz.json")))
d["centre_src"] = {"cx": bcx, "cy": bcy, "R": bR}
d["ring_in"] = RING_IN
json.dump(d, open(os.path.join(OUT, "pz.json"), "w"), indent=1)
print("centre traced")
