"""Render the competition edit locally on macOS using the existing recordings and Marius takes.
Run from the project root with .venv/bin/python film_competition.py. Needs ffmpeg on PATH.
The timeline is defined in whole frames. The approval sequence remains uncut at recorded speed.
"""
import hashlib
import json
import math
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'proof'
WATCH=OUT/'watch/session'
FPS=25
BG='#211922'
PAPER='#fff8ed'
EMBER='#ff794b'
SOFT='#d8caca'
NAME='Afterlight-competition'
# Chapter, take, source timeline, word count and start of each caption.
CUT=[
 ('The promise',3,1,('local',0.25,7.76),[(0,4),(2.2,4),(4.25,3),(5.55,4)]),
 ('The fault',3,2,('local',8.2,14.68),[(0,5),(1.8,5),(3.7,4),(5.6,4)]),
 ('Six-page rehearsal',5,3,('local',15,24),[(0,5),(1.4,4),(2.7,5),(4.3,5)]),
 ('Delivery gate',5,4,('local',25,34.95),[(0,5),(1.95,5),(3.25,4),(4.65,3)]),
 ('Your own album',3,8,('local',49.35,55.75),[(0,4),(1.25,5),(2.96,6)]),
 ('Fly / 3 new frames',5,1,('fly',3.30,12.84),[(0,5),(1.3,3),(2.1,7),(3.96,6)]),
 ('Box / 2 of 3',4,2,('fly',16.8,22.38),[(0,7),(2.33,4),(3.93,5)]),
 ('Recorded events',4,3,('log',),[(0,7),(2.0,4),(3.25,6),(4.84,4)]),
 ('Review queue',4,4,('fly',50.9,58.00),[(0,4),(1.65,3),(2.64,5),(4.35,7)]),
 ('First save / 1×',4,5,('fly',58,66.80),[(0,3),(1.09,5),(2.65,3),(3.61,5),(4.96,4)]),
 ('Box / readback',5,2,('check',),[(0,5),(1.92,3),(3.00,6)]),
 ('Afterlight',3,9,('close',),[(0,6),(1.85,2),(2.85,5)]),
]
def read(path):
    return json.loads(path.read_text())
def stamp(frame):
    ms=40*frame
    return f'00:{ms//60000:02}:{ms//1000%60:02}.{ms%1000:03}'
@lru_cache(None)
def face(name,size):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+name+'.ttf',size)
def ease(f):
    x=max(0,min(1,f))
    return 1-(1-x)**3
def label(d,xy,content,font,size,color=PAPER,anchor='lm'):
    d.text(xy,content,font=face(font,size),anchor=anchor,fill=color)
def plate(t,log,summary):
    im=Image.new('RGB',(1440,810),BG)
    d=ImageDraw.Draw(im)
    for i in range(25):
        for y in (25,763):
            d.rounded_rectangle((17+i*58,y,43+i*58,y+18),4,fill='#453840')
    label(d,(106,120),'AFTERLIGHT    /    '+('ARCHIVE EVENTS' if log else 'INDEPENDENT READBACK'),'Courier New Bold',26,EMBER)
    label(d,(106,240+16*(1-ease(t/.4))),'While the studio was closed' if log else 'What came back from Box','Georgia',80)
    for i,(name,line) in enumerate(summary):
        p=ease((t-.35-i*1.25)/.5)
        if p<=0:continue
        y=388+112*i
        d.line((110,y-54,110+1214*p,y-54),'#624e58',2)
        label(d,(111,y),name,'Courier New Bold',23,EMBER)
        label(d,(392+25*(1-p),y),line,'Arial',33)
    return im

def closing(t):
    im=Image.new('RGB',(1440,810),PAPER)
    d=ImageDraw.Draw(im)
    for j in range(8):
        a=j*math.pi/4+.6*(1-ease(t/.9))
        r=100+45*(1-ease(t/.55))
        pts=[(720+math.cos(a+b)*rr,214+math.sin(a+b)*rr) for b,rr in [(0,r),(.71,r),(.3,r*.37),(-.45,r*.37)]]
        d.polygon(pts,fill='#f75226')
    label(d,(720,420+24*(1-ease(t/.8))),'Afterlight','Georgia',134,BG,'mm')
    if t>.65:
        label(d,(720,553+12*(1-ease((t-.65)/.5))),'Try the recovery drill.','Georgia Italic',50,'#81361f','mm')
    label(d,(720,723),'FLY SPRITES    /    BOX    /    HACK-MAS 2026','Courier New Bold',24,BG,'mm')
    return im

def subtitle(chap,idx,frame,total,start,end,words):
    im=Image.new('RGB',(1600,90),BG)
    d=ImageDraw.Draw(im)
    label(d,(26,42),f'{idx+1:02}  /  {chap.upper()}','Courier New Bold',18,EMBER)
    t=frame-start
    font=face('Arial Bold',37)
    running=words.split()
    # Word highlights follow estimated durations from manually timed phrase starts.
    weights=[max(3,len(s.strip('.,!')))**.70 for s in running]
    pos=sum(weights)*max(0,t-2)/max(1,end-start-6)
    active=0
    while active<len(weights)-1 and pos>=weights[active]:
        pos-=weights[active]
        active+=1
    x=815-d.textlength(words,font=font)/2
    assert x>300,words
    y=43+round(7*(1-ease(t/4)))
    for i,word in enumerate(running):
        w=d.textlength(word,font=font)
        if i==active:
            d.rounded_rectangle((x-5,y-24,x+w+5,y+23),8,EMBER)
        label(d,(x,y),word,'Arial Bold',37,BG if i==active else PAPER)
        x+=w+d.textlength(' ',font=font)
    label(d,(1568,43),'AFTERLIGHT','Georgia Bold',21,SOFT,'rm')
    d.rectangle((0,86,1600*(frame+1)/total,90),EMBER)
    return im

def pipe(path,width,height):
    return subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r','25','-i','-','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','12',str(path)],stdin=subprocess.PIPE)

def finish(proc):
    proc.stdin.close()
    assert proc.wait()==0

def render(tmp):
    saved=read(WATCH/'saved.json')
    activity=read(WATCH/'away.json')
    checks=read(WATCH/'readback.json')
    assert activity['receipt'] is None and activity['matched']==3
    assert checks['renders']==[True]*3
    assert hashlib.sha256((WATCH/'album.pdf').read_bytes()).hexdigest()==checks['pdf']['sha256']
    for f,kind in zip(saved['receipt']['files'],['pdf','json'],strict=True):
        assert not f['reused'] and checks[kind]['sha256']==f['sha256']
    assert activity['events'][5].startswith('Fetched 1 original')
    log=[('01   WAITING',activity['events'][3]),('02   CHANGE','A renamed original arrived in Box.'),('03   RECOVERY','1 new download. All 3 pages checked again.')]
    report=[('01   PDF',f"{checks['pdf']['size']:,} bytes   /   exact file match"),('02   REPORT',f"{checks['json']['size']:,} bytes   /   exact file match"),('03   RENDER','All three approved pages verified.')]
    frames=0
    chapters=[]
    subtitles=[]
    vtt=['WEBVTT\n']
    with wave.open(str(tmp/'narration.wav'),'wb') as track:
        track.setparams((1,2,48000,0,'NONE',''))
        for idx,(title,cut,take,source,phrases) in enumerate(CUT):
            path=ROOT/'voice'/f'cut{cut}'
            sentence=read(path/'lines.json')[take-1]
            with wave.open(str(path/f'{take:02}.wav'),'rb') as clip:
                assert clip.getparams()[:3]==(1,2,48000)
                pad=0.40 if idx!=9 else 0.12
                count=math.ceil((clip.getnframes()/48000+pad+.22)*FPS) if idx!=9 else 220
                track.writeframes(bytes(2*round(pad*48000)))
                track.writeframes(clip.readframes(clip.getnframes()))
                track.writeframes(bytes(2*((frames+count)*1920-track.tell())))
            chapters.append((source,count))
            words=sentence.split()
            for j,(second,amount) in enumerate(phrases):
                start=frames+(round((pad+second)*FPS) if j else 0)
                end=frames+(round((pad+phrases[j+1][0])*FPS) if j+1<len(phrases) else count)
                if j==len(phrases)-1:amount=len(words)
                tokens=' '.join(words[:amount])
                words=words[amount:]
                assert tokens
                print(stamp(start),tokens,flush=True)
                subtitles.append((title,idx,start,end,tokens))
                vtt.append(f'{stamp(start)} --> {stamp(end)}\n{tokens}\n')
            frames+=count
    (OUT/f'{NAME}.vtt').write_text('\n'.join(vtt))
    cap=pipe(tmp/'sub.mp4',1600,90)
    for title,idx,start,end,tokens in subtitles:
        for frame in range(start,end):
            cap.stdin.write(subtitle(title,idx,frame,frames,start,end,tokens).tobytes())
    finish(cap)
    inputs=[]
    cmds=[]
    for i,(src,n) in enumerate(chapters):
        label=src[0]
        if label in ('log','check'):
            file=tmp/f'{label}.mp4'
            proc=pipe(file,1440,810)
            for k in range(n):
                proc.stdin.write(plate(k/25,label=='log',log if label=='log' else report).tobytes())
            finish(proc)
            inputs+=['-i',str(file)]
            filters=''
        elif label=='close':
            file=tmp/'closing.mp4'
            shots=59
            proc=pipe(file,1440,810)
            for k in range(n-shots):
                proc.stdin.write(closing(k/25).tobytes())
            finish(proc)
            inputs+=['-ss','56.14','-t','2.36','-i',str(OUT/'Afterlight-live.mp4'),'-i',str(file)]
            cmds.append(f'[{i}:v]crop=1728:972:96:0,scale=1440:810,setsar=1,format=yuv420p,setpts=PTS-STARTPTS[portrait]')
            cmds.append(f'[portrait][{i+1}:v]concat=n=2:v=1:a=0,setsar=1[c{i}]')
            continue
        else:
            _,start,end=src
            file=OUT/'Afterlight-live.mp4' if label=='local' else WATCH/'recording.webm'
            inputs+=['-ss',f'{start:.3f}','-t',f'{end-start:.3f}','-i',str(file)]
            filters='crop=1728:972:96:0,scale=1440:810,' if label=='local' else ''
            speed=1 if i==9 else (n/25)/(end-start)
            filters+=f'setpts=(PTS-STARTPTS)*{speed:.9f},'
        cmds.append(f'[{i}:v]{filters}fps=25,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{i}]')
    m=len(chapters)
    cmds.append(''.join(f'[c{i}]' for i in range(m))+f'concat=n={m}:v=1:a=0,pad=1600:810:80:0:color=0x211922[top]')
    cmds.append(f'[top][{m+1}:v]vstack=inputs=2:shortest=1,scale=1920:1080:flags=lanczos,format=yuv420p[v]')
    subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-i',str(tmp/'sub.mp4'),'-i',str(tmp/'narration.wav'),'-filter_complex',';'.join(cmds),'-map','[v]','-map',f'{m+2}:a','-c:v','libx264','-preset','veryfast','-crf','15','-c:a','aac','-b:a','160k','-movflags','+faststart','-t',str(frames/25),str(OUT/f'{NAME}.mp4')],check=True)
    print('Seconds',frames/25)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        render(Path(work))

