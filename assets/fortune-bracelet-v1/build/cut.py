"""1단계: fortune-pop-v1 키링 PNG를 시드 기반 워터셰드로 참·비즈 단위로 자른다. 결과는 build/.work/ 에 쓴다."""
import sys, os, json, numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from seeds import SEEDS
HERE=os.path.dirname(os.path.abspath(__file__))
SRC=os.path.join(HERE,'..','..','fortune-pop-v1')
OUT=os.path.join(HERE,'.work','parts'); os.makedirs(OUT,exist_ok=True)
DBG=os.path.join(HERE,'.work','dbg'); os.makedirs(DBG,exist_ok=True)
only=sys.argv[1:] 
for el,parts in SEEDS.items():
    if only and el not in only: continue
    im=np.array(Image.open(f'{SRC}/{el}.png').convert('RGBA'))
    rgb=im[...,:3].copy(); a=im[...,3]
    fg=a>60
    markers=np.zeros(a.shape,np.int32)
    markers[~cv2.dilate(fg.astype(np.uint8),np.ones((5,5),np.uint8)).astype(bool)]=1
    names=list(parts)
    for i,n in enumerate(names):
        for (x,y,r) in parts[n]:
            cv2.circle(markers,(x,y),r,i+2,-1)
    markers[(markers>1)&(~fg)]=0
    bgr=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR); bgr[~fg]=0
    bgr=cv2.bilateralFilter(bgr,9,40,9)
    ws=cv2.watershed(bgr,markers.copy())
    dbg=cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR); dbg[~fg]=(90,90,90)
    rng=np.random.RandomState(3)
    for i,n in enumerate(names):
        m=(ws==i+2)
        if n.startswith('_'):
            dbg[m]=(dbg[m]*0.35+26).astype(np.uint8)
        cnt,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
        col=(0,0,255) if not n.startswith('b') else (255,0,0)
        if n.startswith('_'): col=(0,0,0)
        cv2.drawContours(dbg,cnt,-1,col,3)
        for (x,y,r) in parts[n]: cv2.circle(dbg,(x,y),4,(255,255,255),-1)
        ys,xs=np.nonzero(m)
        if len(xs)==0: print('EMPTY',el,n); continue
        if not n.startswith('_'):
            cv2.putText(dbg,n,(int(xs.mean())-20,int(ys.mean())),cv2.FONT_HERSHEY_SIMPLEX,0.9,(255,255,255),3)
            # widen slightly into halo, then feather
            mm=cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8))
            mm=cv2.GaussianBlur(mm.astype(np.float32),(0,0),1.2)
            out=im.copy(); out[...,3]=(a*np.clip(mm*1.3,0,1)).astype(np.uint8)
            x0,x1,y0,y1=xs.min()-6,xs.max()+7,ys.min()-6,ys.max()+7
            x0=max(x0,0);y0=max(y0,0)
            Image.fromarray(out[y0:y1,x0:x1]).save(f'{OUT}/{el}-{n}.png')
    cv2.imwrite(f'{DBG}/{el}.jpg',cv2.resize(dbg.astype(np.uint8),None,fx=0.75,fy=0.75),[cv2.IMWRITE_JPEG_QUALITY,85])
