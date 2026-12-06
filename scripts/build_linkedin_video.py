"""
Build a polished, LinkedIn-ready vertical (1080x1920, 30fps) product demo video
for PoultryGuard V1 (Team Ebenezer — BUILD NIGERIA 2026).

Combines:
1. Opening Hook: Steady overhead chicks clip (WhatsApp 11.12.36 PM)
2. The Challenge: Brooder pen establishing shot (WhatsApp 11.12.54 PM)
3. Edge Hardware Walkthrough: High-res 1080p clip (PoultryGuard #BNAgric 43s-57s)
4. Live Computer Vision & Telemetry Demo: Voiceover demo (PoultryGuard #BNAgric 5.2s-41.7s)
5. Mobile Web Dashboard: Newly added screen recording (screen-20261204-110311.mp4)
6. Branded Outro Card: Team Ebenezer & Tech Stack CTA
"""

import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "data" / "linkedin_edit_tmp"
OVERLAY_DIR = BUILD_DIR / "overlays"
SCENE_DIR = BUILD_DIR / "scenes"
OUTPUT_VIDEO = ROOT / "PoultryGuard_LinkedIn_Demo.mp4"

W, H = 1080, 1920
FPS = 30

FONT_DIR = Path(r"C:\Windows\Fonts")
FONT_BOLD = str(FONT_DIR / "segoeuib.ttf")
FONT_SEMI = str(FONT_DIR / "seguisb.ttf") if (FONT_DIR / "seguisb.ttf").exists() else str(FONT_DIR / "segoeuib.ttf")
FONT_REG = str(FONT_DIR / "segoeui.ttf")

# Palette matching PoultryGuard dark dashboard UI
BG_DARK = (11, 17, 23, 255)
CARD_BG = (15, 23, 32, 220)
PILL_BG = (16, 185, 129, 235)       # Emerald green
PILL_DARK = (15, 23, 32, 215)
AMBER = (245, 158, 11, 255)
EMERALD = (16, 185, 129, 255)
EMERALD_SOFT = (52, 211, 153, 255)
WHITE = (255, 255, 255, 255)
GRAY_LIGHT = (210, 220, 230, 255)
GRAY_MUTED = (148, 163, 184, 255)
BORDER_SUBTLE = (255, 255, 255, 45)


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_gradient_scrim(img: Image.Image, top_h: int = 340, bottom_h: int = 520, top_alpha: int = 195, bottom_alpha: int = 225):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = overlay.load()
    for y in range(min(top_h, H)):
        a = int(top_alpha * ((1 - y / top_h) ** 1.5))
        for x in range(W):
            px[x, y] = (8, 13, 19, a)
    start_b = max(0, H - bottom_h)
    for y in range(start_b, H):
        ratio = (y - start_b) / max(1, bottom_h)
        a = int(bottom_alpha * (ratio ** 1.4))
        for x in range(W):
            px[x, y] = (8, 13, 19, a)
    img.alpha_composite(overlay)


def draw_top_badge(draw: ImageDraw.ImageDraw, text: str, accent=EMERALD, y: int = 88):
    font = load_font(FONT_BOLD, 30)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 32, 16
    dot_r = 8
    total_w = tw + pad_x * 2 + 28
    x0 = (W - total_w) // 2
    y0 = y
    x1 = x0 + total_w
    y1 = y0 + th + pad_y * 2 + 6
    draw.rounded_rectangle([x0, y0, x1, y1], radius=34, fill=PILL_DARK, outline=accent, width=2)
    cy = (y0 + y1) // 2
    cx = x0 + pad_x + dot_r
    draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=accent)
    draw.text((cx + dot_r + 16, y0 + pad_y - 2), text, font=font, fill=WHITE)


def draw_bottom_card(draw: ImageDraw.ImageDraw, title: str | None, body: str, accent=EMERALD, y_bottom: int = 1790):
    margin_x = 56
    pad_x = 40
    pad_y = 30
    max_w = W - 2 * margin_x - 2 * pad_x

    f_title = load_font(FONT_BOLD, 38)
    f_body = load_font(FONT_SEMI, 34) if title else load_font(FONT_BOLD, 36)

    body_lines = wrap_text(draw, body, f_body, max_w)
    line_h = 46
    title_h = 54 if title else 0
    box_h = pad_y * 2 + title_h + len(body_lines) * line_h + (8 if title else 0)

    y1 = y_bottom
    y0 = y1 - box_h
    x0 = margin_x
    x1 = W - margin_x

    draw.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=CARD_BG, outline=BORDER_SUBTLE, width=2)
    # Left accent bar
    draw.rounded_rectangle([x0 + 14, y0 + 22, x0 + 24, y1 - 22], radius=5, fill=accent)

    cur_y = y0 + pad_y
    text_x = x0 + pad_x + 8
    if title:
        draw.text((text_x, cur_y), title, font=f_title, fill=accent)
        cur_y += title_h + 4
    for line in body_lines:
        draw.text((text_x, cur_y), line, font=f_body, fill=WHITE)
        cur_y += line_h


def draw_caption_pill(draw: ImageDraw.ImageDraw, text: str, y_bottom: int = 1790, accent=EMERALD):
    margin_x = 60
    pad_x = 36
    pad_y = 24
    max_w = W - 2 * margin_x - 2 * pad_x
    font = load_font(FONT_BOLD, 36)
    lines = wrap_text(draw, text, font, max_w)
    line_h = 48
    box_h = pad_y * 2 + len(lines) * line_h
    y1 = y_bottom
    y0 = y1 - box_h
    draw.rounded_rectangle([margin_x, y0, W - margin_x, y1], radius=24, fill=(10, 16, 24, 225), outline=accent, width=2)
    cur_y = y0 + pad_y - 2
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) // 2, cur_y), line, font=font, fill=WHITE)
        cur_y += line_h


def make_hook_overlay(path: Path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_gradient_scrim(img, top_h=450, bottom_h=720, top_alpha=215, bottom_alpha=240)
    draw = ImageDraw.Draw(img)

    draw_top_badge(draw, "BUILD NIGERIA 2026  ·  TEAM EBENEZER", accent=EMERALD, y=100)

    # Center-lower hero title
    f_hero = load_font(FONT_BOLD, 92)
    f_sub = load_font(FONT_SEMI, 42)
    f_tag = load_font(FONT_REG, 34)

    title = "PoultryGuard V1"
    tb = draw.textbbox((0, 0), title, font=f_hero)
    draw.text(((W - (tb[2] - tb[0])) // 2, 1285), title, font=f_hero, fill=WHITE)

    # Emerald underline bar
    draw.rounded_rectangle([(W - 240) // 2, 1405, (W + 240) // 2, 1415], radius=5, fill=EMERALD)

    sub = "Smart Brooder Monitoring"
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((W - (sb[2] - sb[0])) // 2, 1440), sub, font=f_sub, fill=EMERALD_SOFT)

    desc = "Preventing chick mortality from cold stress & overheating — with ESP32-S3 + OpenCV."
    lines = wrap_text(draw, desc, f_tag, W - 160)
    cy = 1525
    for line in lines:
        lb = draw.textbbox((0, 0), line, font=f_tag)
        draw.text(((W - (lb[2] - lb[0])) // 2, cy), line, font=f_tag, fill=GRAY_LIGHT)
        cy += 48

    img.save(path)


def make_challenge_overlay(path: Path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_gradient_scrim(img, top_h=300, bottom_h=520)
    draw = ImageDraw.Draw(img)
    draw_top_badge(draw, "01  ·  THE CHALLENGE", accent=AMBER, y=90)
    draw_bottom_card(
        draw,
        "Why Early Brooding Is Critical",
        "Even a 3°C drop causes huddling, stress & flock loss — and poultry farmers can't watch the pen 24/7.",
        accent=AMBER,
        y_bottom=1790,
    )
    img.save(path)


def make_chapter_frame(path: Path, badge_text: str, accent=EMERALD):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_gradient_scrim(img, top_h=280, bottom_h=440, top_alpha=185, bottom_alpha=210)
    draw = ImageDraw.Draw(img)
    draw_top_badge(draw, badge_text, accent=accent, y=88)
    img.save(path)


def make_card_only(path: Path, title: str | None, body: str, accent=EMERALD):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if title:
        draw_bottom_card(draw, title, body, accent=accent, y_bottom=1795)
    else:
        draw_caption_pill(draw, body, y_bottom=1795, accent=accent)
    img.save(path)


def add_soft_glow(img: Image.Image, cx: int, cy: int, rx: int, ry: int, color=(16, 185, 129), max_alpha: int = 42):
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(*color, max_alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=110))
    img.alpha_composite(glow)


def make_mobile_backdrop(path: Path):
    """Dark studio backdrop for the 720x1612 mobile screen recording."""
    img = Image.new("RGBA", (W, H), BG_DARK)
    add_soft_glow(img, W // 2, 220, 440, 220, max_alpha=45)
    draw = ImageDraw.Draw(img)

    draw_top_badge(draw, "04  ·  MOBILE WEB DASHBOARD", accent=EMERALD, y=72)

    f_url = load_font(FONT_BOLD, 34)
    url = "Live at  poultry.intitech.dev"
    ub = draw.textbbox((0, 0), url, font=f_url)
    draw.text(((W - (ub[2] - ub[0])) // 2, 168), url, font=f_url, fill=EMERALD_SOFT)

    # Phone bezel centered for 640x1432 video at x=220, y=240
    px0, py0, px1, py1 = 208, 228, 208 + 664, 228 + 1456
    draw.rounded_rectangle([px0, py0, px1, py1], radius=46, fill=(24, 34, 46, 255), outline=EMERALD, width=3)

    # Bottom feature pills
    pills = ["Live OpenCV Feed", "31.3°C Telemetry", "Auto Heat Relay"]
    f_pill = load_font(FONT_BOLD, 28)
    total_w = 0
    pill_dims = []
    for p in pills:
        b = draw.textbbox((0, 0), p, font=f_pill)
        pw = (b[2] - b[0]) + 42
        pill_dims.append((p, pw))
        total_w += pw
    gap = 18
    total_w += gap * (len(pills) - 1)
    cx = (W - total_w) // 2
    py = 1742
    for p, pw in pill_dims:
        draw.rounded_rectangle([cx, py, cx + pw, py + 62], radius=31, fill=CARD_BG, outline=EMERALD, width=2)
        b = draw.textbbox((0, 0), p, font=f_pill)
        draw.text((cx + (pw - (b[2] - b[0])) // 2, py + 12), p, font=f_pill, fill=WHITE)
        cx += pw + gap

    img.convert("RGB").save(path)


def make_outro_card(path: Path):
    img = Image.new("RGBA", (W, H), BG_DARK)
    add_soft_glow(img, W // 2, 740, 460, 380, max_alpha=48)
    draw = ImageDraw.Draw(img)

    draw_top_badge(draw, "BUILD NIGERIA 2026  ·  FINAL PROTOTYPE", accent=EMERALD, y=280)

    f_title = load_font(FONT_BOLD, 96)
    f_sub = load_font(FONT_SEMI, 42)
    f_team = load_font(FONT_BOLD, 38)
    f_body = load_font(FONT_REG, 34)
    f_pill = load_font(FONT_BOLD, 30)
    f_hash = load_font(FONT_SEMI, 32)

    title = "PoultryGuard V1"
    tb = draw.textbbox((0, 0), title, font=f_title)
    draw.text(((W - (tb[2] - tb[0])) // 2, 560), title, font=f_title, fill=WHITE)

    draw.rounded_rectangle([(W - 260) // 2, 690, (W + 260) // 2, 700], radius=5, fill=EMERALD)

    sub = "IoT + Computer Vision for Smarter Brooding"
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((W - (sb[2] - sb[0])) // 2, 740), sub, font=f_sub, fill=EMERALD_SOFT)

    # Tech stack pills (2x2)
    stack = ["ESP32-S3 CAM", "DS18B20 Sensor", "Python OpenCV", "Flask Web App"]
    grid_y = 890
    pill_w, pill_h, gap_x, gap_y = 390, 76, 36, 28
    start_x = (W - (pill_w * 2 + gap_x)) // 2
    for idx, label in enumerate(stack):
        col = idx % 2
        row = idx // 2
        x0 = start_x + col * (pill_w + gap_x)
        y0 = grid_y + row * (pill_h + gap_y)
        draw.rounded_rectangle([x0, y0, x0 + pill_w, y0 + pill_h], radius=38, fill=CARD_BG, outline=EMERALD, width=2)
        lb = draw.textbbox((0, 0), label, font=f_pill)
        draw.text((x0 + (pill_w - (lb[2] - lb[0])) // 2, y0 + 18), label, font=f_pill, fill=WHITE)

    # Team card
    card_y0, card_y1 = 1170, 1410
    draw.rounded_rectangle([96, card_y0, W - 96, card_y1], radius=30, fill=CARD_BG, outline=BORDER_SUBTLE, width=2)
    t1 = "Built by Team Ebenezer"
    b1 = draw.textbbox((0, 0), t1, font=f_team)
    draw.text(((W - (b1[2] - b1[0])) // 2, card_y0 + 38), t1, font=f_team, fill=WHITE)

    t2 = "Intisor  ·  Hardware, ESP32-S3 & OpenCV"
    b2 = draw.textbbox((0, 0), t2, font=f_body)
    draw.text(((W - (b2[2] - b2[0])) // 2, card_y0 + 104), t2, font=f_body, fill=GRAY_LIGHT)

    t3 = "Oluwatunmise  ·  Sensing, Flask & Alerts"
    b3 = draw.textbbox((0, 0), t3, font=f_body)
    draw.text(((W - (b3[2] - b3[0])) // 2, card_y0 + 158), t3, font=f_body, fill=GRAY_LIGHT)

    # URL & Hashtags
    url = "poultry.intitech.dev"
    bu = draw.textbbox((0, 0), url, font=f_team)
    draw.text(((W - (bu[2] - bu[0])) // 2, 1500), url, font=f_team, fill=EMERALD_SOFT)

    tags = "#BuildNigeria2026   #BNAgric   #AgriTech   #IoT"
    bt = draw.textbbox((0, 0), tags, font=f_hash)
    draw.text(((W - (bt[2] - bt[0])) // 2, 1585), tags, font=f_hash, fill=GRAY_MUTED)

    img.convert("RGB").save(path)


def run_ffmpeg(args: list[str], label: str):
    print(f"\n[FFmpeg] {label}...")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"ERROR in {label}:\n{res.stderr}", file=sys.stderr)
        sys.exit(res.returncode)
    if res.stderr.strip():
        print(res.stderr.strip())


def main():
    OVERLAY_DIR.mkdir(parents=True, exist_ok=True)
    SCENE_DIR.mkdir(parents=True, exist_ok=True)

    # Source files
    src_hook = str(ROOT / "WhatsApp Video 2026-12-06 at 11.12.36 PM.mp4")
    src_farm = str(ROOT / "WhatsApp Video 2026-12-06 at 11.12.54 PM.mp4")
    src_main = str(ROOT / "PoultryGuard by Ebenezer #BNAgric.mp4")
    src_mobile = str(ROOT / "screen-20261204-110311.mp4")

    # 1. Generate all PNG overlays
    print("Generating 1080x1920 overlays with Pillow...")
    ov_hook = OVERLAY_DIR / "01_hook.png"
    ov_challenge = OVERLAY_DIR / "02_challenge.png"
    ov_hw_header = OVERLAY_DIR / "03_hw_header.png"
    ov_hw_1 = OVERLAY_DIR / "03_hw_1.png"
    ov_hw_2 = OVERLAY_DIR / "03_hw_2.png"
    ov_hw_3 = OVERLAY_DIR / "03_hw_3.png"
    ov_hw_4 = OVERLAY_DIR / "03_hw_4.png"
    ov_hw_5 = OVERLAY_DIR / "03_hw_5.png"

    ov_demo_header = OVERLAY_DIR / "04_demo_header.png"
    ov_cap_1 = OVERLAY_DIR / "04_cap_1.png"
    ov_cap_2 = OVERLAY_DIR / "04_cap_2.png"
    ov_cap_3 = OVERLAY_DIR / "04_cap_3.png"
    ov_cap_4 = OVERLAY_DIR / "04_cap_4.png"
    ov_cap_5 = OVERLAY_DIR / "04_cap_5.png"
    ov_cap_6 = OVERLAY_DIR / "04_cap_6.png"

    ov_mobile_bg = OVERLAY_DIR / "05_mobile_bg.png"
    ov_outro = OVERLAY_DIR / "06_outro.png"

    make_hook_overlay(ov_hook)
    make_challenge_overlay(ov_challenge)

    make_chapter_frame(ov_hw_header, "02  ·  EDGE HARDWARE SETUP", accent=EMERALD)
    make_card_only(ov_hw_1, "IP65 Protective Enclosure", "Mounted overhead on the brooder pen frame.", accent=EMERALD)
    make_card_only(ov_hw_2, "ESP32-S3 Camera Module", "Streams live overhead MJPEG video over Wi-Fi.", accent=EMERALD)
    make_card_only(ov_hw_3, "Portable Power Bank", "Keeps monitoring online during farm power cuts.", accent=AMBER)
    make_card_only(ov_hw_4, "DS18B20 Waterproof Probe", "Measures real-time temperature at chick level.", accent=EMERALD)
    make_card_only(ov_hw_5, "Field-Tested in a Live Pen", "Built for real smallholder poultry environments.", accent=EMERALD)

    make_chapter_frame(ov_demo_header, "03  ·  LIVE TELEMETRY & OPENCV", accent=EMERALD)
    make_card_only(ov_cap_1, None, "Live field demo: PoultryGuard running at the brooder pen", accent=EMERALD)
    make_card_only(ov_cap_2, None, "DS18B20 reads 27.3°C (Too Cold) -> Heat Lamp Relay: ON", accent=AMBER)
    make_card_only(ov_cap_3, None, "OpenCV tracks flock motion across 3 spatial brooder zones", accent=EMERALD)
    make_card_only(ov_cap_4, None, "Detects 'Perimeter Avoidance' — chicks huddling from cold", accent=AMBER)
    make_card_only(ov_cap_5, None, "Real-time check: live chicks right beside the dashboard", accent=EMERALD)
    make_card_only(ov_cap_6, None, "Continuous 27.4°C telemetry + live overhead CV feed", accent=EMERALD)

    make_mobile_backdrop(ov_mobile_bg)
    make_outro_card(ov_outro)

    # Common encode settings for intermediate scenes
    enc_scene = [
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
    ]

    # Scene 1: Hook (4.5s) from WhatsApp 11.12.36 PM (7.5s -> 12.0s)
    s1 = str(SCENE_DIR / "scene1_hook.mp4")
    run_ffmpeg([
        "-ss", "7.5", "-t", "4.5", "-i", src_hook,
        "-loop", "1", "-t", "4.5", "-i", str(ov_hook),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920,unsharp=5:5:0.7:5:5:0.0,eq=contrast=1.06:saturation=1.08,fps=30[bg];"
        "[bg][1:v]overlay=0:0:shortest=1[v];"
        "[0:a]volume=0.22,afade=t=in:st=0:d=0.4,afade=t=out:st=4.0:d=0.5[a]",
        "-map", "[v]", "-map", "[a]", *enc_scene, s1
    ], "Scene 1 (Hook)")

    # Scene 2: The Challenge (4.0s) from WhatsApp 11.12.54 PM (0.0s -> 4.0s)
    s2 = str(SCENE_DIR / "scene2_challenge.mp4")
    run_ffmpeg([
        "-ss", "0.0", "-t", "4.0", "-i", src_farm,
        "-loop", "1", "-t", "4.0", "-i", str(ov_challenge),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920,unsharp=5:5:0.7:5:5:0.0,eq=contrast=1.05:saturation=1.08,fps=30[bg];"
        "[bg][1:v]overlay=0:0:shortest=1[v];"
        "[0:a]volume=0.15,afade=t=in:st=0:d=0.3,afade=t=out:st=3.5:d=0.5[a]",
        "-map", "[v]", "-map", "[a]", *enc_scene, s2
    ], "Scene 2 (The Challenge)")

    # Scene 3: Edge Hardware Walkthrough (14.0s) from PoultryGuard #BNAgric (43.0s -> 57.0s)
    s3 = str(SCENE_DIR / "scene3_hardware.mp4")
    run_ffmpeg([
        "-ss", "43.0", "-t", "14.0", "-i", src_main,
        "-i", str(ov_hw_header),
        "-i", str(ov_hw_1),
        "-i", str(ov_hw_2),
        "-i", str(ov_hw_3),
        "-i", str(ov_hw_4),
        "-i", str(ov_hw_5),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,fps=30[b0];"
        "[b0][1:v]overlay=0:0[b1];"
        "[b1][2:v]overlay=0:0:enable='between(t,0.0,3.8)'[b2];"
        "[b2][3:v]overlay=0:0:enable='between(t,3.8,5.8)'[b3];"
        "[b3][4:v]overlay=0:0:enable='between(t,5.8,7.4)'[b4];"
        "[b4][5:v]overlay=0:0:enable='between(t,7.4,11.6)'[b5];"
        "[b5][6:v]overlay=0:0:enable='between(t,11.6,14.0)'[v];"
        "[0:a]highpass=f=85,lowpass=f=8500,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
        "-map", "[v]", "-map", "[a]", *enc_scene, s3
    ], "Scene 3 (Edge Hardware Walkthrough)")

    # Scene 4: Live Telemetry & CV Demo (36.5s) from PoultryGuard #BNAgric (5.2s -> 41.7s)
    s4 = str(SCENE_DIR / "scene4_demo.mp4")
    run_ffmpeg([
        "-ss", "5.2", "-t", "36.5", "-i", src_main,
        "-i", str(ov_demo_header),
        "-i", str(ov_cap_1),
        "-i", str(ov_cap_2),
        "-i", str(ov_cap_3),
        "-i", str(ov_cap_4),
        "-i", str(ov_cap_5),
        "-i", str(ov_cap_6),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,fps=30[b0];"
        "[b0][1:v]overlay=0:0[b1];"
        "[b1][2:v]overlay=0:0:enable='between(t,0.0,4.5)'[b2];"
        "[b2][3:v]overlay=0:0:enable='between(t,4.5,11.5)'[b3];"
        "[b3][4:v]overlay=0:0:enable='between(t,11.5,17.5)'[b4];"
        "[b4][5:v]overlay=0:0:enable='between(t,17.5,25.5)'[b5];"
        "[b5][6:v]overlay=0:0:enable='between(t,25.5,31.0)'[b6];"
        "[b6][7:v]overlay=0:0:enable='between(t,31.0,36.5)'[v];"
        "[0:a]highpass=f=90,lowpass=f=8000,loudnorm=I=-15:TP=-1.5:LRA=11[a]",
        "-map", "[v]", "-map", "[a]", *enc_scene, s4
    ], "Scene 4 (Live Telemetry & OpenCV Demo)")

    # Scene 5: Mobile Web Dashboard (5.5s) from screen-20261204-110311.mp4 (4.5s + 1.0s hold, muted raw audio)
    s5 = str(SCENE_DIR / "scene5_mobile.mp4")
    run_ffmpeg([
        "-loop", "1", "-t", "5.5", "-i", str(ov_mobile_bg),
        "-i", src_mobile,
        "-f", "lavfi", "-t", "5.5", "-i", "anullsrc=r=48000:cl=stereo",
        "-filter_complex",
        "[1:v]fps=30,scale=640:1432:flags=lanczos,tpad=stop_mode=clone:stop_duration=1.1,trim=0:5.5,setpts=PTS-STARTPTS[phone];"
        "[0:v][phone]overlay=220:240:shortest=1[v]",
        "-map", "[v]", "-map", "2:a", *enc_scene, s5
    ], "Scene 5 (Mobile Web Dashboard)")

    # Scene 6: Branded Outro Card (4.0s)
    s6 = str(SCENE_DIR / "scene6_outro.mp4")
    run_ffmpeg([
        "-loop", "1", "-t", "4.0", "-i", str(ov_outro),
        "-f", "lavfi", "-t", "4.0", "-i", "anullsrc=r=48000:cl=stereo",
        "-filter_complex",
        "[0:v]fps=30,fade=t=out:st=3.4:d=0.6[v]",
        "-map", "[v]", "-map", "1:a", *enc_scene, s6
    ], "Scene 6 (Outro Card)")

    # Stitch all 6 scenes with smooth 0.4s crossfades
    # Durations: 4.5, 4.0, 14.0, 36.5, 5.5, 4.0
    # Offsets (cumulative - 0.4 per transition):
    # t1 = 4.1
    # t2 = 4.1 + 4.0 - 0.4 = 7.7
    # t3 = 7.7 + 14.0 - 0.4 = 21.3
    # t4 = 21.3 + 36.5 - 0.4 = 57.4
    # t5 = 57.4 + 5.5 - 0.4 = 62.5
    # Final duration = 62.5 + 4.0 = 66.5s
    d = 0.4
    run_ffmpeg([
        "-i", s1, "-i", s2, "-i", s3, "-i", s4, "-i", s5, "-i", s6,
        "-filter_complex",
        f"[0:v][1:v]xfade=transition=fade:duration={d}:offset=4.1[v01];"
        f"[v01][2:v]xfade=transition=slideleft:duration={d}:offset=7.7[v02];"
        f"[v02][3:v]xfade=transition=fade:duration={d}:offset=21.3[v03];"
        f"[v03][4:v]xfade=transition=slideup:duration={d}:offset=57.4[v04];"
        f"[v04][5:v]xfade=transition=fade:duration={d}:offset=62.5[vout];"
        f"[0:a][1:a]acrossfade=d={d}[a01];"
        f"[a01][2:a]acrossfade=d={d}[a02];"
        f"[a02][3:a]acrossfade=d={d}[a03];"
        f"[a03][4:a]acrossfade=d={d}[a04];"
        f"[a04][5:a]acrossfade=d={d}[aout]",
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.2",
        "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(OUTPUT_VIDEO),
    ], "Final Master Render (LinkedIn MP4)")

    print(f"\nDONE! Saved LinkedIn demo video to: {OUTPUT_VIDEO}")


if __name__ == "__main__":
    main()
