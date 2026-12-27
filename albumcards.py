from functools import lru_cache
from math import sin, pi
from PIL import Image, ImageDraw, ImageOps
from film_competition import ROOT, BG, PAPER, EMBER, label, ease, face

@lru_cache(None)
def photo(number):
    with Image.open(ROOT / 'sample' / f'{number}.jpg') as im:
        return ImageOps.fit(im.convert('RGB'), (370, 221), centering=(.5, .52))

def cards(t):
    im = Image.new('RGB', (1440, 810), BG)
    d = ImageDraw.Draw(im)
    gold = '#ffde73'
    for i in range(26):
        for y in (17, 776):
            x = 7 + 56*i
            d.rounded_rectangle((x,y,x+26,y+15),4,fill='#493846')
    reveal = t >= 5.3
    lost = t >= 8.1
    headline = 'Where’s the couple?' if lost else 'Two pages. Same rings.' if reveal else 'Spot the mistake'
    label(d, (105, 98), headline, 'Georgia Bold', 64, PAPER)
    label(d, (1329, 89), 'MIRA & JULES', 'Courier New Bold', 25, gold, 'rm')
    label(d, (1329, 122), 'WEDDING ALBUM   /   06', 'Courier New Bold', 18, PAPER, 'rm')
    d.line((106,155,1332,155),'#614c59',3)
    d.line((106,155,106+1226*min(1,t/5.3),155),EMBER,4)
    for i, number in enumerate((2,2,3,4,5,6)):
        x = 108 + 418*(i%3)
        y = 187 + 294*(i//3)
        p = ease((t-.065*i+.18)/.52)
        y += round((1-p)*640)
        hot = reveal and i<2 and not lost
        blank = lost and i==0
        if hot or blank:
            age = t-(8.1 if blank else 5.3)
            y -= round(12*sin(pi*min(1,age/.45)))
            d.rounded_rectangle((x-7,y-7,x+397,y+274),11,gold if hot else EMBER)
        d.rounded_rectangle((x,y,x+390,y+267),5, PAPER)
        if blank:
            d.rectangle((x+10,y+10,x+379,y+230),'#432836')
            label(d,(x+195,y+87),'?', 'Georgia Bold', 102, EMBER,'mm')
            label(d,(x+195,y+178),'Portrait missing', 'Georgia Italic', 33, PAPER,'mm')
        else:
            im.paste(photo(number),(x+10,y+10))
        label(d,(x+15,y+248), f'FRAME   0{i+1}', 'Courier New Bold', 18, BG)
        if hot or blank:
            label(d,(x+375,y+248),'MISSING' if blank else 'DUPLICATE', 'Courier New Bold', 19,'#ad340e','rm')
    return im
