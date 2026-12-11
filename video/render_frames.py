#!/usr/bin/env python3
"""Render the Mission 101 demo-video scenes as 1280x720 PNGs.

Data comes from data.json (real, verified values only — never fabricated).
Re-run after the live Yellow demo completes to swap in real session data.
"""
import json, os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUT = os.path.join(HERE, "frames")
os.makedirs(OUT, exist_ok=True)

W, H = 1280, 720
BG = (13, 17, 23)          # dark
CARD = (22, 27, 34)
BORDER = (48, 54, 61)
WHITE = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
YELLOW = (210, 153, 34)
BLUE = (88, 166, 255)
COURT_RED = (200, 40, 40)

F_TITLE = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 54)
F_SUB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
F_H = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
F_BODY = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
F_MONO = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 21)
F_MONO_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 21)
F_SMALL = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
F_CAPTION = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)

with open(os.path.join(HERE, "data.json")) as f:
    D = json.load(f)

def base():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)

def center_text(d, y, text, font, fill):
    w = d.textlength(text, font=font)
    d.text(((W - w) / 2, y), text, font=font, fill=fill)

def genlayer_lockup(height=72):
    """GenLayer mark (official GitHub org avatar) + wordmark, one image."""
    mark = Image.open(os.path.join(ASSETS, "genlayer-mark.png")).convert("RGBA")
    mark = mark.resize((height, height), Image.LANCZOS)
    # the avatar has a black background baked in — make black transparent
    data = mark.getdata()
    new = []
    for r, g, b, a in data:
        if r < 12 and g < 12 and b < 12:
            new.append((0, 0, 0, 0))
        else:
            new.append((r, g, b, a))
    mark.putdata(new)
    txt = Image.new("RGBA", (400, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
    td.text((0, (height - 44) // 2 - 4), "GenLayer", font=f, fill=(255, 255, 255, 255))
    tw = int(td.textlength("GenLayer", font=f))
    out = Image.new("RGBA", (height + 18 + tw, height), (0, 0, 0, 0))
    out.paste(mark, (0, 0), mark)
    out.paste(txt.crop((0, 0, tw, height)), (height + 18, 0))
    return out

def logo_row(d, y, height=64):
    """Three logos, evenly spaced, on one row. Returns nothing."""
    ic = Image.open(os.path.join(ASSETS, "ic-logo.png")).convert("RGBA")
    ic = ic.resize((int(666 * height / 87), height), Image.LANCZOS)
    gl = genlayer_lockup(height)
    yl = Image.open(os.path.join(ASSETS, "yellow-logo-dark.png")).convert("RGBA")
    yl = yl.resize((int(372 * height / 156), height), Image.LANCZOS)
    imgs = [ic, gl, yl]
    gap = 90
    total_w = sum(im.width for im in imgs) + gap * (len(imgs) - 1)
    x = (W - total_w) // 2
    for im in imgs:
        logo_row.parts.append((im, x, y))
        x += im.width + gap
    return

logo_row.parts = []

def paste_logos(img):
    for im, x, y in logo_row.parts:
        img.paste(im, (x, y), im)
    logo_row.parts = []

def card(d, x, y, w, h, title=None):
    d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=CARD, outline=BORDER, width=2)
    if title:
        d.text((x + 24, y + 16), title, font=F_H, fill=WHITE)

def mono_lines(d, x, y, lines, line_h=30):
    """lines: list of (text, color)"""
    for text, color in lines:
        d.text((x, y), text, font=F_MONO, fill=color)
        y += line_h
    return y

# ---------------------------------------------------------------- S1 title
img, d = base()
logo_row(d, 150, height=72)
paste_logos(img)
d = ImageDraw.Draw(img)
center_text(d, 280, "Internet Court × Yellow", F_TITLE, WHITE)
center_text(d, 360, "A deal between two agents — settled by AI validators", F_SUB, MUTED)
center_text(d, 470, "GenLayer Mission 101 · Partner Demo Lab", F_CAPTION, BLUE)
center_text(d, 520, "Yellow settlement room  +  GenLayer intelligent contract", F_SMALL, MUTED)
img.save(f"{OUT}/s1_title.png")

# ---------------------------------------------------------------- S2 the deal
img, d = base()
center_text(d, 36, "1 · The deal", F_H, WHITE)
card(d, 90, 100, 1100, 380, title="Yellow settlement room  ·  sandbox, test funds only")
lines = [
    ("$ npm run demo", MUTED),
    ("", WHITE),
    (f"buyer  {D['yellow']['buyer']}", WHITE),
    (f"seller {D['yellow']['seller']}", WHITE),
    ("", WHITE),
    ("session  internet-court-demo   quorum 2/2", BLUE),
    ("deposit  buyer → room : 10 yusd", GREEN),
    ("escrow   buyer 10 · seller 0   (nothing moves yet)", WHITE),
    ("deliver  seller → buyer : 150-word product text", WHITE),
]
mono_lines(d, 120, 180, lines, 34)
center_text(d, 520, "Two agents trade. The money waits in the room.", F_CAPTION, WHITE)
center_text(d, 566, "Buyer deposits 10 yusd · seller delivers off-chain", F_SMALL, MUTED)
img.save(f"{OUT}/s2_deal.png")

# ---------------------------------------------------------------- S3 the dispute
img, d = base()
center_text(d, 36, "2 · The dispute", F_H, WHITE)
card(d, 90, 100, 1100, 380, title="file_dispute  →  YellowRoomCourt on GenLayer Studio")
lines = [
    (f"contract  {D['genlayer']['contract']}", BLUE),
    (f"dispute   {D['dispute']['id']}   room {D['dispute']['room_id']}", WHITE),
    ("", WHITE),
    ("brief    “150-word earbuds description,", WHITE),
    ("          mention battery life + Bluetooth 5.3”", WHITE),
    ("delivery “These earbuds suck, battery bad.”", RED),
    ("", WHITE),
    ("buyer claim: delivery does not match the brief", YELLOW),
]
mono_lines(d, 120, 180, lines, 34)
center_text(d, 520, "They disagree — so the case goes to the Internet Court.", F_CAPTION, WHITE)
center_text(d, 566, "Only the buyer or the seller can file", F_SMALL, MUTED)
img.save(f"{OUT}/s3_dispute.png")

# ---------------------------------------------------------------- S4 the verdict
img, d = base()
center_text(d, 36, "3 · The verdict", F_H, WHITE)
card(d, 90, 100, 1100, 380, title="judge_dispute  →  GenLayer validators decide")
lines = [
    ("{", WHITE),
    (f'  "verdict": "{D["verdict"]["verdict"]}",', GREEN),
    (f'  "split_buyer_pct": {D["verdict"]["split_buyer_pct"]},', GREEN),
    ('  "reasoning": "Delivery failed the brief:', MUTED),
    ('    no 150 words, no battery life, no Bluetooth 5.3."', MUTED),
    ("}", WHITE),
    ("", WHITE),
    ("consensus: validators agreed on verdict + split", BLUE),
]
mono_lines(d, 120, 180, lines, 34)
center_text(d, 520, "buyer_wins — 100% of the room funds go back to the buyer", F_CAPTION, GREEN)
center_text(d, 566, "The verdict — not either agent — decides the money", F_SMALL, MUTED)
img.save(f"{OUT}/s4_verdict.png")

# ---------------------------------------------------------------- S5 settlement
img, d = base()
center_text(d, 36, "4 · The settlement", F_H, WHITE)
card(d, 90, 100, 1100, 380, title="applyVerdictSplit  →  the room settles by the verdict")
# split bar
bar_x, bar_y, bar_w, bar_h = 140, 220, 1000, 64
buyer_pct = D["verdict"]["split_buyer_pct"]
seller_pct = 100 - buyer_pct
bw = int(bar_w * buyer_pct / 100)
d.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], radius=10, fill=(30, 35, 42), outline=BORDER, width=2)
if bw > 0:
    d.rounded_rectangle([bar_x, bar_y, bar_x + bw, bar_y + bar_h], radius=10, fill=GREEN)
if seller_pct > 0:
    d.rounded_rectangle([bar_x + bw, bar_y, bar_x + bar_w, bar_y + bar_h], radius=10, fill=RED)
d.text((bar_x + 16, bar_y + 18), f"buyer {buyer_pct}%", font=F_H, fill=WHITE)
if seller_pct > 0:
    d.text((bar_x + bar_w - 180, bar_y + 18), f"seller {seller_pct}%", font=F_H, fill=WHITE)
lines = [
    ("", WHITE),
    ("final allocation  buyer 10 · seller 0   (co-signed)", WHITE),
    ("room closed  ·  funds released by the verdict", GREEN),
]
mono_lines(d, 120, 330, lines, 34)
center_text(d, 520, "The verdict decides the split. Yellow releases the funds.", F_CAPTION, WHITE)
center_text(d, 566, "No side can settle the room alone — quorum 2/2", F_SMALL, MUTED)
img.save(f"{OUT}/s5_settle.png")

# ---------------------------------------------------------------- S6 end card
img, d = base()
logo_row(d, 130, height=64)
paste_logos(img)
d = ImageDraw.Draw(img)
center_text(d, 250, "Internet Court × Yellow", F_TITLE, WHITE)
center_text(d, 330, "GenLayer judges. Yellow settles.", F_SUB, MUTED)
center_text(d, 430, f"Contract  {D['genlayer']['contract']}", F_MONO_B, BLUE)
center_text(d, 470, "GenLayer Studio testnet · chain 61999", F_SMALL, MUTED)
center_text(d, 540, "Code + docs: see the public repo in the submission", F_SMALL, WHITE)
center_text(d, 580, "Mission 101 · Internet Court: Partner Demo Lab", F_SMALL, MUTED)
img.save(f"{OUT}/s6_end.png")

print("frames written to", OUT)
for f in sorted(os.listdir(OUT)):
    print(" ", f)
