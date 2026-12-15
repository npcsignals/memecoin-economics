"""Build the publication PNG figures with Pillow and DejaVu Sans."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math
import random

OUT = Path(__file__).resolve().parents[1]/'visualizations'
BG, PANEL, LINE = '#101512', '#1a241c', '#42513f'
INK, SOFT, LIME, GOLD = '#f5f5eb', '#ccdac6', '#c7ff73', '#ffd08c'

def font(size, weight=''):
    return ImageFont.truetype('DejaVuSans'+('-Bold' if weight else '')+'.ttf', size)

def label(draw, xy, value, size=26, fill=INK, bold=False, anchor='la'):
    draw.text(xy, value, font=font(size,bold), fill=fill, anchor=anchor)

def frame(title, line, footer, filename):
    image = Image.new('RGB',(1440,790),BG)
    d=ImageDraw.Draw(image)
    label(d,(70,54),'NPCSIGNALS  /  THE COMMUNITY IS THE PRODUCT',22,LIME,True)
    label(d,(70,107),title,52,INK,True)
    label(d,(72,181),line,24,SOFT)
    d.line((70,706,1370,706), fill=LINE,width=2)
    label(d,(72,729),footer,20,SOFT)
    return image,d,OUT/filename

def card(d, bounds, title, lines):
    x,y,w,h=bounds
    d.rounded_rectangle((x,y,x+w,y+h),23,fill=PANEL,outline=LINE,width=2)
    label(d,(x+24,y+24),title,30,LIME,True)
    for i,line in enumerate(lines):
        label(d,(x+24,y+76+i*37),line,23,INK)

def arrow(d,x1,y,x2):
    d.line((x1,y,x2-6,y),fill=LIME,width=3)
    d.polygon([(x2,y),(x2-13,y-8),(x2-13,y+8)],fill=LIME)

def hero():
    im=Image.new('RGB',(1440,810),'#101711')
    d=ImageDraw.Draw(im,'RGBA')
    rng=random.Random(15)
    for j in range(28,0,-1):
        p=j/28
        d.ellipse((720-760*p,340-520*p,720+760*p,340+520*p),fill=(119,239,90,6))
    for i in range(20000):
        x,y=rng.randrange(1440),rng.randrange(810)
        d.point((x,y),fill=(148,231,117,rng.randrange(8,55)))
    for depth in range(8):
        y=800-depth*36
        for k in range(40-depth*2):
            x=20+k*(1400/(39-depth*2))+rng.randint(-13,13)
            size=24-depth*1.8
            col=(8+depth*3,19+depth*6,12+depth*3,255)
            d.ellipse((x-size*.38,y-size*2,x+size*.38,y-size*1.24),fill=col,outline=(116,182,85,100))
            d.ellipse((x-size*.85,y-size*1.29,x+size*.85,y+size*.7),fill=col)
    d.rounded_rectangle((452,130,988,496),radius=28,fill=(11,23,13),outline=(172,249,101),width=4)
    for x in range(486,970,51):
        d.line((x,163,x,463),fill=(137,220,79,48),width=1)
    for y in range(163,464,49):
        d.line((485,y,954,y),fill=(137,220,79,55),width=1)
    for k in range(13):
        x=503+k*35
        trend=392-(k%4)*20-k*11+rng.randint(-35,35)
        d.line((x,trend-22,x,trend+34),fill=(189,255,117),width=2)
        d.rounded_rectangle((x-7,trend-10,x+7,trend+19),3,fill=(189,255,117))
    d.line((1002,165,1090,129,1307,129),fill=(147,220,88,180),width=2)
    d.line((440,456,344,503,133,503),fill=(147,220,88,150),width=2)
    d.line((137,512,343,512),fill=(147,220,88,150),width=1)
    for y in range(48,809,8):
        d.line((0,y,1440,y),fill=(159,219,138,13),width=1)
    d.text((68,63),'NPCSIGNALS',font=font(30,True),fill=LIME)
    im.save(OUT/'01-hero.png')

def run():
    hero()
    i,d,p=frame('From meme to launchpad','Four milestones in culture and market infrastructure','Sources: F01–F02 · selected milestones, not a measure of market size','02-history.png')
    for n,(a,b,c) in enumerate([('2013','DOGE','Tipping and fundraising'),('2020','SHIB','Ethereum token'),('2023','PEPE','A familiar image trades'),('2024','Pump.fun','Repeatable launches')]):
        x=70+n*327
        card(d,(x,283,310,196),a,[b,c])
        if n<3: arrow(d,x+310,380,x+327)
    i.save(p)
    i,d,p=frame('How attention becomes revenue','Examples under service terms and advertised offers','Sources: F03–F05, F11 · model of possible cash flows, not an observed network','03-incentives.png')
    for n,(t,lines) in enumerate([('Subscription',['Member pays for access','Cash at subscription']),('Promotion',['Sponsor pays for a placement','Contract-dependent payment']),('Trade fees',['Trader pays eligible fees','Platform, creator, LP or referrer']),('Callout Rewards',['Operator may pay in USDC','Activity can inform rankings']),('Own position',['Holder can sell inventory','Net result depends on basis']),('Cost to trader',['Fees, execution and inventory','Realized return needs an exit'])]):
        card(d,(70+(n%3)*439,245+(n//3)*211,420,185),t,lines)
    i.save(p)
    i,d,p=frame('MELANIA and LIBRA','One Avalanche address appears on both sets of bridge records','Sources: F06–F07 · gross transfers, not net profit · distinct periods and purposes','04-melania-libra.png')
    card(d,(70,264,396,163),'January · $40,000',['Avalanche → MELANIA wallet','40,000 USDC to fund entry'])
    card(d,(522,264,396,163),'January · $2.4m',['MELANIA wallet → Avalanche','Four return transfers'])
    card(d,(974,264,396,163),'February · $3,903,673',['Avalanche → six Solana wallets','Seven transfers in all'])
    card(d,(974,487,396,163),'$1.6m in LIBRA buys',['Three funded wallets','Same promotion minute'])
    d.line((1172,427,1172,479),fill=LIME,width=3)
    d.polygon([(1164,478),(1180,478),(1172,487)],fill=LIME)
    label(d,(72,520),'Shared endpoint: 0xcEAe…06e2',32,INK,True)
    label(d,(72,575),'The address links the flows. Available balances can mix funds.',24,SOFT)
    i.save(p)
    i,d,p=frame('WOLF financing','Ethereum block 21,999,408 · five matched deBridge orders','Source: F08 · verified destinations · no line to MELANIA–LIBRA','05-wolf-funding.png')
    card(d,(70,348,345,160),'Ethereum maker',['0xaa69…a507','One order-creating address'])
    arrow(d,415,427,520)
    card(d,(522,348,373,160),'deBridge',['Exact order IDs match','Ethereum and Solana'])
    d.line((895,427,930,427),fill=LIME,width=3)
    d.line((930,341,930,520),fill=LIME,width=3)
    for y in (341,520):arrow(d,930,y,974)
    card(d,(974,264,396,156),'Issuer wallet',['25 SOL delivered','0 opening SOL balance'])
    card(d,(974,444,396,156),'Four buyer wallets',['0.33444 SOL delivered','Four separate fulfillments'])
    i.save(p)
    i,d,p=frame('Seventeen seconds at WOLF’s open','8 March 2025 · pool opening at 03:42:05 UTC','Sources: F08–F09 · four verified transactions · all times from finalized block records','06-wolf-chronology.png')
    # Linear time axis, with alternating callouts for closely spaced buys.
    x0, scale, y = 145,66,455
    d.line((x0,y,x0+18*scale,y),fill=LINE,width=3)
    for sec,n,s in [(0,'Pool open','03:42:05'),(11,'Buy 1','03:42:16'),(14,'Buy 2','03:42:19'),(15,'Buy 3','03:42:20'),(17,'Buy 4','03:42:22')]:
        x=x0+sec*scale
        up=sec in (0,11,15)
        top=y-100 if up else y+65
        d.line((x,y,x,top+(28 if up else -8)),fill=LIME,width=2)
        d.ellipse((x-7,y-7,x+7,y+7),fill=LIME)
        label(d,(x,top-30 if up else top),n,24,LIME,True,'ma')
        label(d,(x,top if up else top+30),s,21,INK,False,'ma')
    i.save(p)
    i,d,p=frame('Callout Rewards account','USDC movements into and out of the reported distributor','Source: F10 · neither a complete payout ledger nor an incidence estimate','07-rewards.png')
    for n,(a,b,c) in enumerate([('5 December','5,000,000 USDC','First funding deposit'),('10 December','1,150.018248 USDC','19 sampled outgoing transfers'),('10 December','3,000,000 USDC','Second funding deposit')]):
        card(d,(70+439*n,287,420,180),a,[b,c])
        if n<2:arrow(d,490+439*n,377,509+439*n)
    label(d,(72,540),'Sample window: 21:16:30–21:16:32 UTC',31,INK,True)
    label(d,(72,586),'Second deposit: 22:30:06 UTC. Triggering callouts remain unknown.',25,SOFT)
    i.save(p)
    i,d,p=frame('The payment came first','JASON · 25 June 2024 · UTC','Source: F12 · recipient identity and promotion payment remain unresolved','08-jason.png')
    card(d,(70,295,445,176),'14:37:41',['377.43 SOL','Onward payment'])
    card(d,(925,295,445,176),'14:43:55',['168.35 SOL','Later credit'])
    arrow(d,515,382,925)
    label(d,(720,327),'6 minutes, 14 seconds',27,GOLD,True,'ma')
    label(d,(720,542),'The credit arrived after the payment it was alleged to fund.',31,INK,True,'ma')
    i.save(p)

if __name__=='__main__':
    run()
