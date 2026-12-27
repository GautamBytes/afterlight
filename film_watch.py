"""Record the working studio, then mux the eight offline narration takes. No external calls."""

import json
import os
import subprocess
import tempfile
import time
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parent
URL = os.environ.get("AFTERLIGHT_URL", "http://127.0.0.1:48637")
dest=root/'proof'
parts=[('cut3',1),('cut4',1),('cut4',2),('cut4',3),('cut4',4),('cut4',5),('cut3',9)]
lines=[json.loads((root/'voice'/folder/'lines.json').read_text())[idx-1] for folder,idx in parts]
headings=['The promise','Private Fly run','The missing frame','Watch log','Recovery','Box · first save','Afterlight']
cue=[]
def timing(seconds):
    ms = round(seconds * 1000)
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"
    )


def sound(tmp):
    with wave.open(str(tmp / "story.wav"), "wb") as out:
        out.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        out.writeframes(bytes(48000))
        for folder, idx in parts:
            with wave.open(str(root / f"voice/{folder}/{idx:02}.wav"), "rb") as part:
                assert part.getparams()[:3] == (1, 2, 48000)
                cue.append((out.tell() / 48000, part.getnframes() / 48000))
                out.writeframes(part.readframes(part.getnframes()))
                out.writeframes(bytes(48000))
        total = out.tell() / 48000
    return total


def captions(tmp, browser, total):
    page = browser.new_page(viewport={"width": 1600, "height": 90})
    page.set_content(
        """<style>*{box-sizing:border-box}body{display:flex;align-items:center;margin:0;height:90px;background:#241d24;color:#fff8ec;font:600 32px Arial}b{font:700 15px monospace;text-transform:uppercase;letter-spacing:1px;color:#ff936c;margin:0 32px;min-width:256px}span{font:600 31px Arial}i{position:absolute;bottom:0;left:0;height:4px;background:#ff6438}</style><b></b><span></span><i></i>"""
    )
    frames = []
    text = ["WEBVTT\n"]
    for i, line in enumerate(lines):
        a, duration = cue[i]
        words = line.split()
        phrases = []
        while words:
            n = min(8, len(words))
            for j in range(min(n, len(words)), 2, -1):
                if words[j - 1].endswith((".", ",", "!", "?")) and len(words) - j != 1:
                    n = j
                    break
            if len(words) - n <= 2:
                n = len(words)
            phrases.append(" ".join(words[:n]))
            words = words[n:]
        length = sum(len(p) + 1 for p in phrases)
        for j, p in enumerate(phrases):
            end = a + duration * (len(p) + 1) / length
            text.append(f"{timing(a)} --> {timing(end)}\n{p}\n")
            page.evaluate(
                """([label,line,w])=>{document.querySelector('b').textContent=label;const s=document.querySelector('span');s.textContent=line;s.style.fontSize='31px';if(s.offsetWidth>1200)s.style.fontSize='26px';document.querySelector('i').style.width=w+'%'}""",
                [f"0{i + 1}  /  " + headings[i], p, 100 * end / total],
            )
            frame = tmp / f"line{len(frames)}.png"
            page.screenshot(path=frame)
            frames.append((frame, a))
            a = end
    (dest / "Afterlight-watch.vtt").write_text("\n".join(text))
    frames.append((frames[-1][0], total))
    (tmp / "captions.txt").write_text(
        "".join(
            f"file '{f}'\nduration {frames[i + 1][1] - (a if i else 0):.4f}\n"
            for i, (f, a) in enumerate(frames[:-1])
        )
        + f"file '{frames[-1][0]}'\n"
    )
    page.close()


with tempfile.TemporaryDirectory() as work, sync_playwright() as pw:
    tmp = Path(work)
    total = sound(tmp)
    browser = pw.chromium.launch(channel="chrome", headless=True)
    captions(tmp, browser, total)
    # A visual interlude explicitly labeled as a reconstruction from the logged events.
    page=browser.new_page(viewport={'width':1440,'height':810})
    page.set_content("""<style>body{margin:0;background:#271e27;color:#fff7ee;font:28px Arial;padding:105px 140px}small{letter-spacing:4px;font:bold 20px monospace;color:#ff9067}h1{font:75px Georgia;margin:45px 0 60px}p{font:30px monospace;padding:20px 0;border-bottom:1px solid #63535b}em{font:italic 70px Georgia;color:#ff9067}</style><small>AFTERLIGHT  /  RECORDED EVENTS</small><h1>The studio page is <em>closed.</em></h1><div></div>""")
    events=json.loads((dest/'watch/session/away.json').read_text())['events']
    page.evaluate("es=>es.forEach(t=>{let e=document.createElement('p');e.textContent=t;document.querySelector('div').append(e)})",[events[3],events[4],events[5]])
    page.screenshot(path=tmp/'log.png')
    browser.close()
    clip=dest/'Afterlight-live.mp4'
    def scene(stream,start,stop,dur,k):
        fmt='crop=1728:972:96:0,scale=1440:810,' if stream==0 else ''
        return f'[{stream}:v]trim=start={start}:end={stop},setpts=(PTS-STARTPTS)*{dur/(stop-start)},{fmt}fps=25,setsar=1,format=yuv420p[{k}];'
    a=[0]+[p[0] for p in cue[1:]]+[total]
    edit=scene(0,0,7.54,a[1],'hero')+scene(3,3,15,a[2]-a[1],'intro')+scene(3,16,22,a[3]-a[2],'fault')+scene(4,0,6.8,a[4]-a[3],'log')+scene(3,50.9,58.3,a[5]-a[4],'recover')+scene(3,58.3,66.2,a[6]-a[5],'save')+scene(0,55.78,60.9,total-a[6],'close')
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(clip),
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(tmp / "captions.txt"),
            "-i",
            str(tmp / "story.wav"),
            "-i",str(dest/'watch/session/recording.webm'),
            "-loop","1","-t","7","-i",str(tmp/'log.png'),"-filter_complex",
            edit+"[hero][intro][fault][log][recover][save][close]concat=n=7:v=1:a=0,fps=25,pad=1600:810:80:0:color=0x241d24,tpad=stop_mode=clone:stop_duration=2[top];[1:v]fps=25,tpad=stop_mode=clone:stop_duration=2[sub];[top][sub]vstack=inputs=2:shortest=1,scale=1920:1080:flags=lanczos,format=yuv420p[v]",
            "-map",
            "[v]",
            "-map",
            "2:a",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "-t",
            str(total),
            str(dest / "Afterlight-watch.mp4"),
        ],
        check=True,
    )
    print(f"Created narrated studio walkthrough, {total:.2f} s")
