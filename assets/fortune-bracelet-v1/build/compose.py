"""2단계: 자른 파츠를 다듬어 ../parts/ 에 저장하고, 원형 비즈 줄에 엮어 ../bracelet.png 를 만든다."""
import os, json, math, numpy as np, cv2
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(HERE,'.work','parts'); OUT=os.path.join(HERE,'..'); os.makedirs(OUT+'/parts',exist_ok=True)
EL=['wood','fire','earth','metal','water']
MAIN={'wood':'leaf','fire':'flame','earth':'cube','metal':'star','water':'drop'}
SUBS={'wood':['sprout','crystal'],'fire':['dice','sun'],'earth':['bean','coin'],'metal':['diamond','heart'],'water':['gem','cloud']}
BEADS={'wood':['b3','b4'],'fire':['b2','b5'],'earth':['b5','b4'],'metal':['b2','b3'],'water':['b7','b3']}
OPEN={'sun':10,'dice':12,'heart':10,'cloud':8,'bean':8,'coin':8,'crystal':8,'sprout':6,'clasp':7,'diamond':0,'gem':0}
def load(n): return np.array(Image.open(f'{P}/{n}.png').convert('RGBA'))
def largest(m):
    n,l,st,_=cv2.connectedComponentsWithStats(m.astype(np.uint8))
    if n<=1: return m
    return l==1+np.argmax(st[1:,cv2.CC_STAT_AREA])
def clean_charm(name):
    im=load(name); part=name.split('-')[1]; r=OPEN.get(part,0)
    a=im[...,3]; m=a>100
    if r:
        k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1))
        o=largest(cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,k)>0)
        keep=cv2.GaussianBlur(cv2.dilate(o.astype(np.uint8),np.ones((5,5),np.uint8)).astype(np.float32),(0,0),1.5)
        im[...,3]=(a*np.clip(keep*1.2,0,1)).astype(np.uint8)
    else:
        keep=cv2.dilate(largest(m).astype(np.uint8),np.ones((9,9),np.uint8))
        im[...,3]=a*keep
    ys,xs=np.nonzero(im[...,3]>100)
    im=im[max(ys.min()-4,0):ys.max()+5,max(xs.min()-4,0):xs.max()+5]
    return im
def clean_bead(name):
    im=load(name); a=im[...,3]; m=(a>128).astype(np.uint8)
    k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(13,13))
    m=largest(cv2.morphologyEx(m,cv2.MORPH_OPEN,k)>0).astype(np.uint8)
    c,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    hull=cv2.convexHull(max(c,key=cv2.contourArea))[:,0,:].astype(np.float64)
    # dense hull perimeter samples, drop long straight chords (bites), LSQ circle fit
    pts=[]
    for i in range(len(hull)):
        p,q=hull[i],hull[(i+1)%len(hull)]
        if np.linalg.norm(q-p)<25: pts.append(p)
    pts=np.array(pts); A=np.c_[2*pts,np.ones(len(pts))]; b=(pts**2).sum(1)
    cx,cy,c0=np.linalg.lstsq(A,b,rcond=None)[0]; r=math.sqrt(c0+cx*cx+cy*cy)*0.97
    R=int(math.ceil(r))+2; size=2*R
    M=np.float32([[1,0,R-cx],[0,1,R-cy]])
    pm=im.astype(np.float32); pm[...,:3]*=pm[...,3:]/255
    w=cv2.warpAffine(pm,M,(size,size),flags=cv2.INTER_LINEAR)
    w[...,3]*=cv2.warpAffine(m.astype(np.float32),M,(size,size))>0.5
    w[...,:3]*= (w[...,3:]>0)
    rot=w[::-1,::-1]
    out=w+rot*(1-w[...,3:]/255)           # fill bites with 180deg copy
    yy,xx=np.mgrid[:size,:size]; d=np.hypot(xx-R+0.5,yy-R+0.5)
    circ=np.clip(r-d+0.5,0,1)[...,None]
    # fill any remaining holes inside circle with mean colour
    mean=out[...,:3][out[...,3]>200].mean(0)
    full=np.concatenate([np.broadcast_to(mean,(size,size,3)),np.full((size,size,1),255.)],2)
    out=out+full*(1-out[...,3:]/255)
    out*=circ
    res=out.copy(); al=np.maximum(res[...,3:],1e-3); res[...,:3]=res[...,:3]/al*255
    return np.clip(res,0,255).astype(np.uint8)
def save(n,im): Image.fromarray(im).save(f'{OUT}/parts/{n}.png')
def top_anchor(im,frac=0.04):
    a=im[...,3]>100; ys,xs=np.nonzero(a); y0=ys.min(); band=ys<=y0+max(3,int(frac*(ys.max()-y0)))
    return float(xs[band].mean()), float(y0), float(xs.mean()), float(ys.mean())
ANCH={'sprout':(0.72,0.93),'heart':(0.52,0.2),'coin':(0.36,0.06),'cloud':(0.38,0.1)}   # fraction overrides (x,y) of bbox
W=1800; C=W/2
canvas=None
def over(layer):
    global canvas
    canvas=layer+canvas*(1-layer[...,3:]/255)
def place(im,anchor,target,rot_deg,scale):
    """anchor (px in part) -> target (canvas); rotation clockwise degrees."""
    pm=im.astype(np.float32); pm[...,:3]*=pm[...,3:]/255
    t=math.radians(rot_deg); c,s=math.cos(t)*scale,math.sin(t)*scale
    M=np.float32([[c,-s,target[0]-(c*anchor[0]-s*anchor[1])],[s,c,target[1]-(s*anchor[0]+c*anchor[1])]])
    over(cv2.warpAffine(pm,M,(W,W),flags=cv2.INTER_AREA if scale<0.6 else cv2.INTER_LINEAR))
def polar(r,th): return (C+r*math.sin(math.radians(th)),C-r*math.cos(math.radians(th)))
def hang(im,part,theta,length,r_anchor):
    ax,ay,cx,cy=top_anchor(im)
    if part in ANCH: ax,ay=ANCH[part][0]*im.shape[1],ANCH[part][1]*im.shape[0]
    cur=math.degrees(math.atan2(cx-ax,cy-ay))      # anchor->centroid, measured from part "down"
    place(im,(ax,ay),polar(r_anchor,theta),theta-180+cur,length/im.shape[0])
charms={}; beads={}
for e in EL:
    for p in [MAIN[e]]+SUBS[e]:
        charms[p]=clean_charm(f'{e}-{p}'); save(f'{e}-{p}',charms[p])
    for i,b in enumerate(BEADS[e]):
        beads[(e,i)]=clean_bead(f'{e}-{b}'); save(f'{e}-bead{i+1}',beads[(e,i)])
clasp=clean_charm('wood-clasp'); save('clasp',clasp)
chrome=beads[('metal',0)]
def build(sections,path,RAD,size=W):
    """sections: 위쪽 잠금 고리에서 시계 방향 순서. 각 항목은
    dict(el=오행, per=비즈 수, main=큰 참 길이, sub=작은 참 길이, off=작은 참이 중앙에서 떨어진 비즈 수).
    비즈 수가 곧 비중이다."""
    global canvas
    canvas=np.zeros((W,W,4),np.float32)
    NB=sum(s['per'] for s in sections); step=360/NB; bd=2*math.pi*RAD/NB; br=bd/2
    starts=[]; a=0
    for s in sections: starts.append(a); a+=s['per']*step
    conn=[]
    for s,base in zip(sections,starts):              # 1) 참 (비즈 아래)
        e=s['el']; mid=base+s['per']*step/2
        hang(charms[MAIN[e]],MAIN[e],mid,s['main'],RAD-br*0.3)
        for p,off in zip(SUBS[e],(-step*s['off'],step*s['off'])):
            hang(charms[p],p,mid+off,s['sub'],RAD+br+30); conn.append(mid+off)
    for th in conn:                                  # 2) 작은 참 연결 비즈
        place(chrome,(chrome.shape[1]/2,chrome.shape[0]/2),polar(RAD+br+14,th),th,30/chrome.shape[0])
    for s,base in zip(sections,starts):              # 3) 줄 비즈
        for i in range(s['per']):
            th=base+step*(i+0.5)
            if i in (0,s['per']-1): b=chrome; sc=bd*0.9/b.shape[0]
            else: b=beads[(s['el'],i%2)]; sc=bd*1.04/b.shape[0]
            place(b,(b.shape[1]/2,b.shape[0]/2),polar(RAD,th),th,sc)
    ch,cw=clasp.shape[:2]                            # 4) 잠금 고리
    place(clasp,(cw/2,ch/2),(C,C-RAD-6),90,150/ch)
    res=canvas.copy(); al=np.maximum(res[...,3:],1e-3); res[...,:3]=res[...,:3]/al*255
    res=np.clip(res,0,255).astype(np.uint8)
    ys,xs=np.nonzero(res[...,3]>8); print(os.path.basename(path),'bbox',xs.min(),xs.max(),ys.min(),ys.max())
    im=Image.fromarray(res)
    if size!=W: im=im.resize((size,size),Image.LANCZOS)
    im.save(path,optimize=True)
build([dict(el=e,per=10,main=330,sub=150,off=3) for e in EL],f'{OUT}/bracelet.png',RAD=440)
# 두 오행 조합 20종: 파일명은 {주}-{보조}. 비즈 26:14 (65:35)
import shutil; shutil.rmtree(f'{OUT}/pairs',ignore_errors=True); os.makedirs(f'{OUT}/pairs')
for a in EL:
    for b in EL:
        if a==b: continue
        build([dict(el=a,per=26,main=400,sub=190,off=7),dict(el=b,per=14,main=250,sub=130,off=4)],
              f'{OUT}/pairs/{a}-{b}.png',RAD=380,size=1200)
