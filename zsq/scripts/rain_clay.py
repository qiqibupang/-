"""Relight continuous video with relative depth, retaining the original performance.
Requires OpenCV, NumPy, ffmpeg, and either ONNX Runtime or matching cached depths.
Use a CFR input. Cuts are zero-based relative indices of the new shots.
"""
import argparse
import subprocess as sp
from pathlib import Path
from fractions import Fraction
import numpy as np
import cv2 as cv

def session(model):
    import onnxruntime as ort
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=6
    opt.enable_mem_pattern=False
    providers=[p for p in ("DmlExecutionProvider","CUDAExecutionProvider","CPUExecutionProvider") if p in ort.get_available_providers()]
    net=ort.InferenceSession(str(model),opt,providers=providers)
    print("Depth Anything V2 Small",net.get_providers(),flush=True)
    return net

def predict(net,frame):
    h,w=frame.shape[:2]
    size=tuple(max(14,round(x*58/max(w,h))*14) for x in (w,h))
    rgb=cv.resize(frame,size,interpolation=cv.INTER_AREA)[:,:,::-1]
    x=(rgb.astype('f')-np.float32([123.675,116.28,103.53]))/np.float32([58.395,57.12,57.375])
    z=net.run(None,{net.get_inputs()[0].name:np.ascontiguousarray(x.transpose(2,0,1)[None])})[0].squeeze()
    if z.ndim!=2 or not np.isfinite(z).all(): raise ValueError("Invalid relative depth")
    return z.astype('float16')

def blur(x,s):
    if s<=2.5:return cv.GaussianBlur(x,(0,0),s)
    k=max(2,int(s/1.65))
    a=cv.resize(x,(max(1,x.shape[1]//k),max(1,x.shape[0]//k)),interpolation=cv.INTER_AREA)
    return cv.resize(cv.GaussianBlur(a,(0,0),s/k),(x.shape[1],x.shape[0]),interpolation=cv.INTER_CUBIC)
def normalize(a):
    lo,hi=np.percentile(a[::6,::6],[1.5,98.5])
    return ((a-lo)/(hi-lo+.0001)).clip(.001,1.06)

def relight(fr,z,limits=None):

    if limits is None:
        t=normalize(z.astype('f')).astype('f')
    else:
        lo,hi=limits
        t=((z.astype('f')-lo)/max(hi-lo,1e-7)).clip(.001,1.06)
    Z=cv.resize(t,fr.shape[1::-1],interpolation=cv.INTER_CUBIC).clip(0,1)
    g=cv.cvtColor(fr,cv.COLOR_BGR2GRAY)
    Z=np.sqrt(Z+.035)
    # normals estimated in perspective
    A=blur(Z,2.25)
    def slope(x,y):
        a=cv.Sobel(x,cv.CV_32F,1,0,scale=1/8)*y
        b=cv.Sobel(x,cv.CV_32F,0,1,scale=1/8)*y
        return a,b
    ax,ay=slope(A,325/(.3+Z))
    nx,ny=slope(blur(Z,9),135)
    ax=ax/(1+np.abs(ax)*.76)+nx/(1+np.abs(nx)*1.05)
    ay=ay/(1+np.abs(ay)*.76)+ny/(1+np.abs(ny)*1.05)
    t=np.log(g.astype('f')+31.)
    u=blur(t,1.15)
    med=blur(u,5);coarse=blur(u,21)
    fine=blur(t,.48)-u
    cavity=(u-med)*.48+(med-coarse)*.28+fine*.34
    gx,gy=slope(blur(u,1.8),1.15)
    ax+=gx;ay+=gy
    nz=1/np.sqrt(1+ax*ax+ay*ay)
    key=(.53*ax+.7*ay+.54)*nz
    spec=(.32*ax+.38*ay+.865)*nz
    rim=(-.97*ax+.24*ay)*nz
    ao=(Z-blur(Z,15)).clip(-.12,.02)
    out=.475+.305*key+.057*spec.clip(0,1)**14+.16*rim.clip(0,1)**4+cavity+.77*ao+.085*Z
    w=((Z-.18)*2.45).clip(.0,1)
    out=out*w+(.34+.20*Z+cavity*.25+key*.03)*(1-w)
    out=np.where(out>.86,.86+.131*np.tanh((out-.86)*7.6),out)
    return (out.clip(.09,.991)*255).astype('uint8'),((Z-.187)*278).clip(0,255).astype('uint8'),g

def stabilize(prev,b,dep,g,xx,yy):
    if prev is not None:
        p,pd,pg=prev
        flow=cv.calcOpticalFlowFarneback(g,pg,None,.5,3,17,2,5,1.2,0)
        flow=cv.resize(flow,b.shape[1::-1],interpolation=1)*np.float32([b.shape[1]/g.shape[1],b.shape[0]/g.shape[0]])
        x=xx+flow[:,:,0];y=yy+flow[:,:,1]
        def warp(v):return cv.remap(v,x,y,1,borderMode=1)
        def mix(cur,pr,threshold,frac):
            diff=warp(pr).astype('f')-cur
            return (cur+diff*(frac/(1+(diff/threshold)**2))+.5).clip(0,255).astype('uint8')
        b=mix(b,p,14,.5)
        dep=mix(dep,pd,17,.62)
    return b,dep,g

# Reproduce the plaster grade from the original sequence with FFmpeg curves.
GRADE=("curves=master='0/0 0.18/0.135 0.83/0.845 1/1':"
       "r='0/0 0.34/0.282 0.72/0.724 0.96/0.982 1/1':"
       "g='0/0 0.34/0.312 0.72/0.735 0.96/0.976 1/1':"
       "b='0/0 0.34/0.344 0.72/0.737 0.96/0.961 1/1'")

def writer(path,w,h,fps,clay):
    filt="format=gbrp,"+GRADE+",format=yuv420p" if clay else "format=yuv420p"
    return sp.Popen(["ffmpeg","-v","error","-n","-f","rawvideo","-s",f"{w}x{h}",
                     "-pix_fmt","gray","-framerate",str(fps),"-i","-","-an","-vf",filt,
                     "-c:v","libx264","-preset","fast","-crf","15","-movflags","+faststart",str(path)],stdin=sp.PIPE)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--depth-output",type=Path)
    ap.add_argument("--model",type=Path,help="Depth Anything V2 Small dynamic ONNX")
    ap.add_argument("--cache",type=Path,help="Same-source depth maps named by absolute frame, e.g. 0000.npy")
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--frames",type=int)
    ap.add_argument("--cuts",type=int,nargs="*",required=True,help="First frames after cuts, relative to start. Empty for one shot.")
    ap.add_argument("--long-side",type=int,default=1280)
    a=ap.parse_args()
    if not a.model and not a.cache: ap.error("Provide --model or --cache")
    if a.start<0 or a.long_side<64: ap.error("Invalid start/size")
    outputs=[a.output]+([a.depth_output] if a.depth_output else [])
    if len(set(p.resolve() for p in outputs))!=len(outputs): ap.error("Outputs must be distinct")
    for path in outputs:
        if path.exists(): raise FileExistsError(path)
        path.parent.mkdir(parents=True,exist_ok=True)
    if a.cache: a.cache.mkdir(parents=True,exist_ok=True)
    limits=None
    if a.cache and (a.cache/"da3.pending").exists():
        ap.error("Incomplete DA3 cache")
    if a.cache and (a.cache/"manifest.json").exists():
        import json
        from vision_pass import digest
        manifest=json.loads((a.cache/"manifest.json").read_text(encoding="utf-8"))
        if (manifest.get("kind")!="da3" or manifest.get("format")!="inverse_depth"
                or a.model or manifest.get("sha256")!=digest(a.input)):
            ap.error("Use the same source for DA3, without a V2 model")
        if any(a.cuts): ap.error("Use one DA3 cache per shot")
        limits=manifest["limits"]
        if len(limits)!=2 or not np.isfinite(limits).all() or limits[0]>limits[1]:
            ap.error("Invalid DA3 depth limits")
    cv.setNumThreads(4)
    cap=cv.VideoCapture(str(a.input))
    if not cap.isOpened(): raise IOError(a.input)
    fps=Fraction(cap.get(cv.CAP_PROP_FPS)).limit_denominator(100100)
    count=a.frames if a.frames is not None else int(cap.get(cv.CAP_PROP_FRAME_COUNT))-a.start
    if count<1 or any(k<0 or k>=count for k in a.cuts): ap.error("Invalid range or cuts")
    if a.start and not cap.set(cv.CAP_PROP_POS_FRAMES,a.start): raise IOError("Seek failed")
    net=prev=None
    outputs_open=[]
    cuts={0,*a.cuts}
    try:
        for i in range(count):
            idx=a.start+i
            ok,fr=cap.read()
            if not ok: raise IOError(f"Cannot read frame {idx}")
            if i==0:
                dims=fr.shape[1::-1]
                w,h=(max(2,round(t*a.long_side/max(dims)/2)*2) for t in dims)
                xx,yy=np.meshgrid(np.arange(w,dtype='f'),np.arange(h,dtype='f'))
                for j,path in enumerate(outputs): outputs_open.append(writer(path,w,h,fps,j==0))
            cache=a.cache/f"{idx:04}.npy" if a.cache else None
            if cache and cache.exists():
                z=np.load(cache,allow_pickle=False)
                if z.ndim!=2 or abs(z.shape[1]/z.shape[0]*h/w-1)>.05 or not np.isfinite(z).all():
                    raise ValueError(f"Check depth cache for frame {idx}")
            else:
                if not a.model: raise FileNotFoundError(cache)
                if net is None: net=session(a.model)
                z=predict(net,fr)
                if cache: np.save(cache,z)
            b,dep,g=relight(cv.resize(fr,(w,h),interpolation=cv.INTER_AREA),z,limits)
            small=cv.resize(g,(round(.3*w),round(.3*h)),interpolation=cv.INTER_AREA)
            prev=stabilize(None if i in cuts else prev,b,dep,small,xx,yy)
            for p,im in zip(outputs_open,prev): p.stdin.write(im.tobytes())
            if (i+1)%30==0: print(i+1,"/",count,flush=True)
    finally:
        cap.release()
        for p in outputs_open:
            try: p.stdin.close()
            except BrokenPipeError: pass
        failed=[p for p in outputs_open if p.wait()!=0]
        if failed: raise RuntimeError("FFmpeg encoding failed")
    print(count,"frames",fps,"fps",w,h,sorted(cuts))

if __name__=="__main__":
    main()

