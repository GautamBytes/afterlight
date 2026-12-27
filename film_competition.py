"""Render the 73-second Afterlight film from the dry voice and recorded demo."""
import hashlib
import json
import math
import subprocess
import tempfile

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
CUT=[
 (0,'Photo hunt',('cards',)),
 (11,'Lost laptop',('local',7.8,14.8)),
 (17.6,'Rehearsal',('local',15,24.1)),
 (22.8,'Restored',('local',56.2,58.5)),
 (24.8,'Fly + Box',('fly',3.3,12.84)),
 (30.9,'Private run',('fly',16.8,22.4)),
 (36.6,'Studio closed',('log',)),
 (43.8,'Review',('fly',51,56.9)),
 (50.8,'Approval / 1x',('fly',56.9,65.7)),
 (59.6,'Readback',('check',)),
 (65.5,'The album',('local',55.85,58.45)),
 (68.9,'Afterlight',('close',)),
]
CAPTIONS=[
 (0,"Quick!"),(.8,"Spot the mistake in this wedding album."),(3.12,"I'll give you a second."),
 (5.3,"Yep!"),(6,"The rings made it in twice."),(7.96,"And the couple?"),(9,"They're missing from their own album!"),
 (11,"The photographer lost her laptop."),(13,"Delivery's tomorrow."),(14.35,"So I built Afterlight to catch exactly this."),
 (17.6,"It checks each page"),(18.95,"against the one they approved,"),(20.2,"finds the original in a backup, and..."),(22.8,"there they are!"),
 (24.8,"But what if that photo really is gone?"),(27.35,"Watch what happens on a Fly Sprite"),(29.36,"connected to Box."),
 (30.9,"Three photos, only two originals."),(33.3,"Afterlight stops the delivery."),(35,"Now I'll close the page."),
 (36.6,"Here's the fun part."),(38.25,"I drop the missing photo"),(40,"into Box"),(41.05,"with a completely different name."),
 (43.8,"It found it!"),(45.35,"The Sprite kept watching,"),(47,"pulled just that one file,"),(48.6,"and rebuilt all three pages."),
 (50.8,"Now it's my call."),(52.35,"I hit approve,"),(53.5,"and Afterlight saves the album"),(55.63,"and a recovery report"),(57.1,"to a private folder in Box."),
 (59.6,"I downloaded both files"),(61.1,"and checked them again."),(62.66,"Every byte matched."),(64.1,"Three for three!"),
 (65.5,"The rings get one page."),(67,"The couple gets their portrait."),(68.9,"Try breaking the album yourself,"),(71.05,"with Afterlight!")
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
        label(d,(720,553+12*(1-ease((t-.65)/.5))),'Can you break it?','Georgia Italic',50,'#81361f','mm')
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
    from albumcards import cards
    frames=73*FPS
    chapters=[]
    subtitles=[]
    vtt=['WEBVTT\n']
    subprocess.run(['ffmpeg','-v','error','-i',str(ROOT/'voice/joy/master.wav'),'-af','highpass=f=70,loudnorm=I=-15:TP=-1.6:LRA=8,aresample=48000','-ac','1',str(tmp/'narration.wav')],check=True)
    for i,(t,title,src) in enumerate(CUT):
        stop=CUT[i+1][0] if i+1<len(CUT) else 73
        chapters.append((src,round(stop*FPS)-round(t*FPS)))
    for j,(t,tokens) in enumerate(CAPTIONS):
        start=round(t*FPS)
        end=round(CAPTIONS[j+1][0]*FPS) if j+1<len(CAPTIONS) else frames
        idx=max(i for i,cut in enumerate(CUT) if cut[0]<=t)
        subtitles.append((CUT[idx][1],idx,start,end,tokens))
        vtt.append(f'{stamp(start)} --> {stamp(end)}\n{tokens}\n')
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
        elif label in ('cards','close'):
            file=tmp/f'{label}.mp4'
            proc=pipe(file,1440,810)
            scene=cards if label=='cards' else closing
            for k in range(n):
                proc.stdin.write(scene(k/25).tobytes())
            finish(proc)
            inputs+=['-i',str(file)]
            filters=''
        else:
            _,start,end=src
            file=OUT/'Afterlight-live.mp4' if label=='local' else WATCH/'recording.webm'
            inputs+=['-ss',f'{start:.3f}','-t',f'{end-start:.3f}','-i',str(file)]
            filters='crop=1728:972:96:0,scale=1440:810,' if label=='local' else ''
            speed=1 if i==8 else (n/25)/(end-start)
            filters+=f'setpts=(PTS-STARTPTS)*{speed:.9f},'
        cmds.append(f'[{i}:v]{filters}fps=25,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{i}]')
    m=len(chapters)
    cmds.append(''.join(f'[c{i}]' for i in range(m))+f'concat=n={m}:v=1:a=0,pad=1600:810:80:0:color=0x211922[top]')
    cmds.append(f'[top][{m}:v]vstack=inputs=2:shortest=1,scale=1920:1080:flags=lanczos,format=yuv420p[v]')
    subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-i',str(tmp/'sub.mp4'),'-i',str(tmp/'narration.wav'),'-filter_complex',';'.join(cmds),'-map','[v]','-map',f'{m+1}:a','-c:v','libx264','-preset','veryfast','-crf','15','-c:a','aac','-b:a','160k','-movflags','+faststart','-t',str(frames/25),str(OUT/f'{NAME}.mp4')],check=True)
    print('Seconds',frames/25)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        render(Path(work))

