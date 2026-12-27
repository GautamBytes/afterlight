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
lines = json.loads((root / "voice/cut3/lines.json").read_text())
dest = root / "proof"
headings = [
    "The promise",
    "The quiet failure",
    "Local inspection",
    "The match",
    "The refusal",
    "Fly / condensed",
    "Box / condensed",
    "Your album",
    "Afterlight",
]
cue = []


def timing(seconds):
    ms = round(seconds * 1000)
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"
    )


def sound(tmp):
    with wave.open(str(tmp / "story.wav"), "wb") as out:
        out.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        out.writeframes(bytes(48000))
        for i in range(9):
            with wave.open(str(root / f"voice/cut3/{i + 1:02}.wav"), "rb") as part:
                assert part.getparams()[:3] == (1, 2, 48000)
                cue.append((out.tell() / 48000, part.getnframes() / 48000))
                out.writeframes(part.readframes(part.getnframes()))
                out.writeframes(bytes(48000))
        total = out.tell() / 48000
    return total


def capture(tmp, browser, total):
    size = {"width": 1440, "height": 810}
    context = browser.new_context(
        viewport=size, record_video_dir=tmp, record_video_size=size
    )
    page = context.new_page()
    video = page.video
    q = page.locator
    start = time.monotonic()

    def at(i, offset=0):
        t = cue[i][0] + offset
        time.sleep(max(0, t - (time.monotonic() - start)))

    def jump(y):
        page.evaluate("y=>window.scrollTo({top:y,behavior:'smooth'})", y)

    page.goto(URL)
    expect(q("#strip button")).to_have_count(6)
    q("#zoom").click()
    at(0, 3.6)
    q("#close").click()
    at(1, 1.4)
    q("#togglePreview").click()
    at(1, 3.5)
    q("#strip button").nth(1).click()
    at(1, 4.7)
    q("#strip button").first.click()
    at(2)
    jump(136)
    q("#note").fill("Please check the dessert photo first.")
    at(2, 1.5)
    q("#run").click()
    expect(q("#outcome")).to_have_text("Album restored", timeout=18000)
    at(2, 4.0)
    jump(900)
    at(2, 6)
    jump(0)
    at(3, 1)
    q("#compareMode").click()
    page.evaluate("""()=>{const r=document.getElementById('reveal');const t=performance.now();
    function step(n){const f=Math.min(1,(n-t)/2000);r.value=100*f;r.dispatchEvent(new Event('input'));if(f<1)requestAnimationFrame(step)}requestAnimationFrame(step)}""")
    at(3, 3.7)
    q("#compareMode").click()
    at(4, -0.3)
    q("#retry").click()
    q("#faults label").filter(has_text="All copies lost").click()
    at(4, 1.1)
    q("#run").click()
    expect(q("#outcome")).to_have_text("Delivery blocked", timeout=15000)
    at(4, 3.8)
    jump(164)
    at(5)
    page.goto(URL+'/personal.html')
    images=[root/'sample'/f'{i}.jpg' for i in range(1,5)]
    q('#photos').set_input_files(images)
    q('#approve').click()
    expect(q('#reference a')).to_be_visible()
    q('#working').set_input_files(images[:2])
    q('#archive').set_input_files(images[1:])
    at(7,1.15)
    q('#audit').click()
    expect(q('#auditTotal')).to_contain_text('3 of 4')
    at(7,3.25)
    q('#blackout').click()
    expect(q('#message')).to_have_text('Delivery blocked',timeout=12000)
    at(8)
    page.goto(URL)
    q("#zoom").click()
    at(8, 2)
    q("#close").click()
    time.sleep(max(0, total + 0.45 - (time.monotonic() - start)))
    context.close()
    return video.path()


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
    (dest / "Afterlight-live.vtt").write_text("\n".join(text))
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
    clip = capture(tmp, browser, total)
    browser.close()
    t=json.loads((dest/'live-studio/timing.json').read_text())
    def segment(stream,begin,end,dur,name):
        return f'[{stream}:v]trim=start={begin}:end={end},setpts=(PTS-STARTPTS)*{dur/(end-begin)},fps=25,setsar=1,format=yuv420p[{name}];'
    edit=segment(0,0,cue[5][0],cue[5][0],'local')+segment(3,t['start']-1,t['visible']+1,cue[6][0]-cue[5][0],'live')+segment(3,t['poll']-1,t['end'],cue[7][0]-cue[6][0],'sent')+segment(0,cue[7][0],total,total-cue[7][0],'finish')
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
            "-i",str(dest/'live-studio/recording.webm'),
            "-filter_complex",
            edit+"[local][live][sent][finish]concat=n=4:v=1:a=0,fps=25,pad=1600:810:80:0:color=0x241d24,tpad=stop_mode=clone:stop_duration=2[top];[1:v]fps=25,tpad=stop_mode=clone:stop_duration=2[sub];[top][sub]vstack=inputs=2:shortest=1,scale=1920:1080:flags=lanczos,format=yuv420p[v]",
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
            str(dest / "Afterlight-live.mp4"),
        ],
        check=True,
    )
    print(f"Created narrated studio walkthrough, {total:.2f} s")
