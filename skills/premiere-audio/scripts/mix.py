"""Plan native PR audio keyframes or measure a rendered file. Never writes a project."""
import argparse,json,math,re,subprocess,shutil
from pathlib import Path

def require(condition,reason):
    if not condition: raise ValueError(reason)

settings=Path(__file__).with_name('paths.json')
local=json.loads(settings.read_text(encoding='utf8')) if settings.exists() else {}

def ff(bin):
    exe=local.get(bin) or shutil.which(bin) or str(Path.home()/'bin'/bin)
    require(Path(exe).exists(),bin+' missing')
    return exe

def measure(path,start=0,duration=None,threshold=-43,quiet=.26):
    path=str(Path(path).resolve(strict=True))
    threshold=float(threshold);quiet=float(quiet)
    require(-120<=threshold<0 and .01<=quiet<=60,'Invalid silence detection settings')
    stream=json.loads(subprocess.check_output([ff('ffprobe'),'-v','error','-select_streams','a:0','-show_entries','stream=sample_rate,channels,duration:format=duration','-of','json',path]))
    require(stream['streams'],'No audio in '+path)
    a=stream['streams'][0]
    length=float(a.get('duration') or stream['format']['duration'])
    if duration is None: duration=length-start
    require(start>=0 and duration>0 and start+duration<length+.001, 'Source range outside '+path)
    filt=f'asetpts=PTS-STARTPTS,atrim=start={start}:duration={duration},asetpts=PTS-STARTPTS,silencedetect=n={threshold}dB:d={quiet},loudnorm=print_format=json'
    proc=subprocess.run([ff('ffmpeg'),'-nostdin','-hide_banner','-nostats','-xerror','-i',path,'-map','0:a:0','-vn','-af',filt,'-f','null','-'],capture_output=True,encoding="utf8",errors="replace")
    require(proc.returncode==0,proc.stderr[-600:])
    data=json.JSONDecoder().raw_decode(proc.stderr[proc.stderr.rindex('{'):])[0]
    spans=[];lo=0.
    for kind,value in re.findall(r'silence_(start|end):\s*([\d.eE+-]+)',proc.stderr):
        sec=min(duration,max(0,float(value)))
        if kind=='start':lo=sec
        elif sec>lo:spans.append([lo,sec])
    active=[];prev=0.
    for left,right in spans+[[duration,duration]]:
        if left-prev>.045:active.append([round(prev,5),round(left,5)])
        prev=right
    def val(k):
        v=float(data[k])
        return v if math.isfinite(v) else None
    return dict(file=Path(path).name,channels=a['channels'],sampleRate=int(a['sample_rate']),duration=duration,
                LUFS=val('input_i'),truePeakDbTP=val('input_tp'),LRA=val('input_lra'),quiet=spans,active=active)

def plan(cfg):
    fps=float(cfg['fps'])
    require(1<=fps<=240,'fps')
    tick=lambda t:round(float(t)*fps)
    def bounds(x):
        require(x.get('speed',1)==1 and not x.get('reverse',False),'Only 1x forward clips')
        a,b=tick(x['start']),tick(x['end'])
        require(b>a>=0 and x.get('sourceIn',0)>=0,'Invalid range')
        return a,b
    # Attack before speech, hold after the last word, release into open space.
    lead,hold,down,up,gap=[tick(cfg.get(k,v)) for k,v in [('lead',.08),('hold',.24),('attack',.44),('release',.84),('gap',.45)]]
    require(min(lead,hold,gap)>=0 and min(down,up)>=1,'Invalid envelope')
    windows=list(cfg.get('speech',[]));voices=[]
    for v in cfg.get('voice',[]):
        a,b=bounds(v)
        stats=measure(v['file'],v.get('sourceIn',0),(b-a)/fps,cfg.get('threshold',-43),cfg.get('quiet',.26))
        require(stats['LUFS'] is not None and stats['active'],'No active voice detected')
        if v.get('detect',True):
            for left,right in stats['active']:windows.append([a/fps+left,a/fps+right])
        db=min(float(cfg.get('voiceLUFS',-18))-stats['LUFS'],float(cfg.get('voicePeak',-3))-stats['truePeakDbTP'],6)
        require(math.isfinite(db) and -90<=db<=6,'Voice correction out of range')
        voices.append(dict(clipId=v['clipId'],level=round(db,2),measurement=stats))
    merged=[]
    for start,end in sorted(windows):
        require(0<=start<end,'Invalid speech interval')
        a,b=tick(start)-lead,tick(end)+hold
        if merged and a-merged[-1][1]<=max(gap,down+up):merged[-1][1]=max(b,merged[-1][1])
        else:merged.append([a,b])
    beds=sorted(cfg.get('music',[]),key=lambda v:v['start'])
    ids=[c['clipId'] for c in beds+voices]
    require(ids and len(ids)==len(set(ids)) and all(ids),'Ambiguous clip IDs')
    ranges=[bounds(m) for m in beds]
    for i,(a,b) in enumerate(ranges):
        if i:require(a>ranges[i-1][0] and b>ranges[i-1][1],'Nested clips need a custom plan')
        if i>1:require(a>=ranges[i-2][1],'Three overlapping music clips need a custom plan')
    out=[]
    for i,(m,(a,b)) in enumerate(zip(beds,ranges)):
        base,depth=float(m['baseDb']),float(m['dropDb'])
        require(-80<=base<=12 and 0<=depth<=36,'Invalid dB')
        crossIn=max(0,ranges[i-1][1]-a) if i else 0
        crossOut=max(0,b-ranges[i+1][0]) if i+1<len(beds) else 0
        fi=crossIn or tick(m.get('fadeIn',.12))
        fo=crossOut or tick(m.get('fadeOut',.12))
        require(min(fi,fo)>=0 and fi+fo<=b-a,'Fade lengths exceed clip')
        spans=[(a,a+fi),(b-fo,b)]
        for l,r in merged: spans.extend([(l-down,l),(r,r+up)])
        points={a,b-1}
        for l,r in spans:
            if l>=b or r<a: continue
            count=max(1,min(16,r-l))
            for j in range(count+1):points.add(max(a,min(b-1,round(l+(r-l)*j/count))))
        keys=[]
        for n in sorted(points):
            amp=1.
            if fi and n<=a+fi:amp*=math.sin(math.pi*.5*(n-a)/fi)
            if fo and n>=b-fo:amp*=math.sin(math.pi*.5*(b-1-n)/max(1,fo-1))
            duck=0
            for l,r in merged:
                if l-down<=n<=r+up:
                    progress=min(1,(n-l+down)/down,(r+up-n)/up)
                    duck=max(duck,.5-.5*math.cos(math.pi*progress))
            level=max(-90.,base-depth*duck+20*math.log10(max(amp,1e-6)))
            keys.append(dict(time=round(m.get('sourceIn',0)+(n-a)/fps,8),level=round(level,4)))
        out.append(dict(clipId=m['clipId'],keyframes=keys))
    return dict(fps=fps,duckFrames=merged,voice=voices,music=out)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['measure','plan'])
    p.add_argument('file')
    args=p.parse_args()
    result=measure(args.file) if args.mode=='measure' else plan(json.loads(Path(args.file).read_text(encoding='utf-8-sig')))
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
