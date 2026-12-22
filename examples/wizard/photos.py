# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Give each part of the wizard its own photos: hair only, sleeves without hands, robe without sleeves."""
import os
from pathlib import Path
os.chdir(Path(__file__).parent)
# Per-part photos: each keeps only its own material and fills the rest from the nearest matching pixel.
import numpy as np; from PIL import Image; from scipy import ndimage as nd
def fill(a,keep):
    i=nd.distance_transform_edt(~keep,return_distances=False,return_indices=True); return a[i[0],i[1]]
for n in ("front","back","right","left"):
    src=np.asarray(Image.open(f"cut/{n}_fill.png")).astype(np.float32); mask=np.asarray(Image.open(f"cut/{n}_mask.png"))>0
    raw=np.asarray(Image.open(f"cut/{n}.png")).astype(np.float32)
    H,W,_=src.shape; v,x=np.mgrid[0:H,0:W]; r,g,b=(nd.gaussian_filter(raw[...,k],1.2) for k in range(3)); lum=(r+g+b)/3
    inner=nd.binary_erosion(mask,iterations=3)
    # hair: neutral, bright, inside the figure
    hair=inner&(lum>104)&(b<r-1)&(r-b<48)&(v>165)&(v<405)
    if n=="front": hair&=~((abs(x-513)<44)&(v<232))
    hair&=(v<345)|((abs(x-513)<50) if n=='front' else (x>565) if n=='right' else (x<440) if n=='left' else False)
    hair=nd.binary_opening(hair,iterations=1)
    if n=="front":  # clean beard patch, mirrored into an endless hair texture
        pt=raw[285:350,478:545]; pt=np.concatenate([pt,pt[:,::-1]],1); pt=np.concatenate([pt,pt[::-1]],0); pt=np.tile(pt,(9,9,1))[:H,:W]
    k=nd.gaussian_filter(nd.binary_erosion(hair).astype(np.float32),1.5)[...,None]
    Image.fromarray((src*k+pt*.93*(1-k)).astype(np.uint8)).save(f"cut/{n}_hair.png")
    # sleeves: no skin, no backdrop
    skin=(v>585)&(v<680)&(r-b>28)&(r>95); skin=nd.binary_dilation(skin,iterations=5)&(v>596)
    Image.fromarray(fill(src,inner&~skin).astype(np.uint8)).save(f"cut/{n}_sleeve.png")
    # robe: continue the folds upward under sleeves and hands, plain cloth where the trim goes
    a=fill(raw,nd.binary_erosion(mask,iterations=7)&~skin); base=a[676:700].mean(0); base=nd.gaussian_filter1d(base,2,axis=0)
    weave=raw[690:860,480:540]-nd.gaussian_filter(raw[690:860,480:540],(6,6,0)); weave=np.tile(weave,(7,18,1))[:H,:W]
    side=n in("right","left")
    zone=(v>=280)&(v<690)&((x<414)|(x>610)|side); a[zone]=(base[None]+weave)[zone]
    if side:
        belt=(v>482)&(v<520); a[belt]=np.repeat(src[:, 565 if n=="right" else 440][:,None],W,1)[belt]
    low=a[835:855].mean(0); z2=(v>855); a[z2]=(nd.gaussian_filter1d(low,2,axis=0)[None]+weave)[z2]
    Image.fromarray(a.clip(0,255).astype(np.uint8)).save(f"cut/{n}_robe.png")
f=np.asarray(Image.open("cut/front.png"))
Image.fromarray(f[885:932,515:625]).resize((880,376),3).crop((485,64,692,304)).save("cut/strip.png")
