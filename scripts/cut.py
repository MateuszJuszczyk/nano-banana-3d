# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Cut a standing figure out of a 2 x 2 photo sheet whose backdrop is not perfectly flat.

uv run cut.py <folder with grid.png or grid.jpg> [other sheet in it] [output folder name]
Writes cut/<view>.png, _mask.png, _fill.png (colour bled past the edge) and _grid.png (ruled, outline in red).
"""
import sys, json, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage as nd
folder=Path(sys.argv[1]); sheet=folder/sys.argv[2] if len(sys.argv)>2 else next(p for p in (folder/"grid.png",folder/"grid.jpg") if p.exists())
im=np.asarray(Image.open(sheet).convert("RGB")).astype(np.float32); out=folder/(sys.argv[3] if len(sys.argv)>3 else "cut"); out.mkdir(exist_ok=True)
H,W,_=im.shape; m=8; half=H//2; info={}
for n,(r,c) in {"front":(0,0),"right":(0,1),"back":(1,0),"left":(1,1)}.items():
    t=im[r*half+(m if r else 0):r*half+half-(0 if r else m), c*half+(m if c else 0):c*half+half-(0 if c else m)]
    h,w,_=t.shape
    yy,xx=np.mgrid[0:h,0:w]; X=xx/w-.5; Y=yy/h-.5
    A=np.stack([X**i*Y**j for i in range(5) for j in range(5-i)],-1); B=A.reshape(-1,A.shape[-1])
    ok=(t.min(-1)>165)&(np.ptp(t,axis=-1)<14)
    for _ in range(4):
        idx=np.flatnonzero(ok)[::23]
        bg=np.stack([(B@np.linalg.lstsq(B[idx],t[...,k].ravel()[idx],rcond=None)[0]).reshape(h,w) for k in range(3)],-1)
        d=np.abs(t-bg).max(-1); ok=d<9
    # Low down, only dark or colourful pixels count, so the floor shadow stays out.
    fg=nd.binary_opening((d>17)&((yy<h*.80)|(t.mean(-1)<120)|(np.ptp(t,axis=-1)>28))); lab,k=nd.label(nd.binary_closing(fg,iterations=2))
    fg=nd.binary_fill_holes(lab==np.argmax(nd.sum(fg,lab,range(1,k+1)))+1)
    solid=nd.binary_erosion(fg,iterations=2)
    ix=nd.distance_transform_edt(~solid,return_distances=False,return_indices=True); filled=t[ix[0],ix[1]]
    Image.fromarray(filled.astype(np.uint8)).save(out/f"{n}_fill.png"); Image.fromarray(t.astype(np.uint8)).save(out/f"{n}.png")
    Image.fromarray((fg*255).astype(np.uint8)).save(out/f"{n}_mask.png")
    ys,xs=np.where(fg); info[n]=dict(size=[w,h],box=[int(v) for v in (xs.min(),ys.min(),xs.max(),ys.max())])
    a=np.asarray(Image.fromarray(t.astype(np.uint8)).resize((w*2,h*2))).copy()
    e=nd.binary_dilation(fg)^fg; a[np.repeat(np.repeat(e,2,0),2,1)]=(255,0,80); g=Image.fromarray(a); dr=ImageDraw.Draw(g)
    for q in range(0,max(w,h),50):
        col=(0,150,255) if q%100==0 else (150,205,240)
        dr.line([(q*2,0),(q*2,h*2)],fill=col); dr.line([(0,q*2),(w*2,q*2)],fill=col)
        if q%100==0: dr.text((q*2+3,2),str(q),fill=(200,0,0)); dr.text((2,q*2+2),str(q),fill=(200,0,0))
    g.save(out/f"{n}_grid.png")
print(json.dumps(info)); (out/"info.json").write_text(json.dumps(info))
