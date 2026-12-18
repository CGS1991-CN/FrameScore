"""Rank whole-bar music cuts using an explicitly confirmed beat grid. Offline only."""
import argparse, json, math, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode = True
from mix import ff, require, local
if local.get("packages"):sys.path.insert(0,local["packages"])
import numpy as np

def candidates(file, target, bpm, fps, first=0., meter=4, beats=1., protect=1):
    require(all(math.isfinite(x) and x>0 for x in (bpm,target,fps,meter,beats)) and first>=0 and protect>=0, 'Check tempo, meter, first downbeat, target and protected bars')
    path=Path(file).resolve(strict=True)
    rate=16000
    src=np.frombuffer(subprocess.check_output([ff('ffmpeg'),'-nostdin','-v','error','-xerror','-i',str(path),'-map','0:a:0','-vn','-ac','1','-ar',str(rate),'-f','f32le','-']),dtype='<f4')
    seconds=len(src)/rate
    beat=60/bpm
    bar=meter*beat
    frames=lambda t:round(t*fps)
    total=math.floor(seconds*fps+.00005)
    drop=round((seconds-target)/bar)
    cut=frames(bar*drop)
    fade=frames(beat*beats)
    require(1<=fps<=240 and 1<=bpm<=600 and 0<beats<=meter and seconds*rate>=64, 'Check fps, bpm and overlap')
    require(drop>=1 and fade>=2 and total-cut>fade,'Need at least one whole bar to remove and enough handles')
    def feature(s):
        x=src[round(rate*(s-fade)/fps):round(rate*s/fps)].astype('float64')
        amp=np.sqrt(np.mean(x*x))
        if amp<1.e-5:return None
        # Level, low-to-high spectral distribution and pitch classes in the overlapping beat(s).
        win=min(4096,len(x))
        spec=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x,win)[::max(1,win//4)]*np.hanning(win),8192,axis=-1)).mean(axis=0)
        hz=np.fft.rfftfreq(8192,1/rate)
        pick=(hz>=50)&(hz<=1600)
        pitch=np.rint(12*np.log2(hz[pick]/440)).astype(int)%12
        chroma=np.bincount(pitch,weights=spec[pick],minlength=12)
        color=np.histogram(hz,bins=[0,90,200,450,900,1800,3600,8001],weights=spec)[0]
        unit=lambda a:a/(np.linalg.norm(a)+1.e-10)
        return 20*math.log10(amp),unit(chroma),unit(color)
    choices=[]
    for bar_index in range(1,math.floor((seconds-first)/bar)+1):
        end=frames(first+bar*bar_index)
        start=end-fade
        if start<frames(first+protect*bar) or end+cut>total-frames(protect*bar):continue
        left,right=feature(end),feature(end+cut)
        if left is None or right is None:continue
        delta=abs(left[0]-right[0])
        score=.7*float(left[1]@right[1])+.3*float(left[2]@right[2])-.015*delta
        # Times are seconds. Place pieces on separate tracks with an overlap.
        choices.append(dict(rankScore=round(score,5),deltaDb=round(delta,2),overlap=[start/fps,end/fps],pieces=[
          dict(file=str(path),start=0,end=end/fps,sourceIn=0,sourceOut=end/fps),
          dict(file=str(path),start=start/fps,end=(total-cut)/fps,sourceIn=(start+cut)/fps,sourceOut=total/fps)]))
    require(choices,'No usable splice. Check the downbeat or reduce protected bars.')
    return dict(sourceSeconds=seconds,bpm=bpm,barSeconds=bar,removedBars=drop,targetSeconds=target,
                actualSeconds=(total-cut)/fps,offsetFrames=total-cut-frames(target),fps=fps,
                candidates=sorted(choices,key=lambda x:-x['rankScore'])[:5])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file')
    for name in ['target','bpm','fps']:p.add_argument('--'+name,type=float,required=True)
    p.add_argument('--first',type=float,default=0.)
    p.add_argument('--meter',type=int,default=4)
    p.add_argument('--beats',type=float,default=1.)
    p.add_argument('--protect',type=int,default=1)
    print(json.dumps(candidates(**vars(p.parse_args())),indent=2,ensure_ascii=False))
