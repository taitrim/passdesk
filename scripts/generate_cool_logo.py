# scripts/generate_cool_logo.py
from PIL import Image, ImageDraw, ImageFilter
import math

def create_cool_icon():
    size = (512, 512)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Background soft neon glow
    glow_img = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_img)
    glow_draw.ellipse([70, 70, 442, 442], fill=(10, 132, 255, 60))
    glow_draw.ellipse([110, 110, 402, 402], fill=(139, 92, 246, 70))
    glow_img = glow_img.filter(ImageFilter.GaussianBlur(35))
    img.paste(glow_img, (0, 0), glow_img)

    # 2. Main Shield / Hexagonal Squircle
    # Rounded rectangle with macOS curvature
    r = 85
    bounds = [56, 56, 456, 456]
    
    # Base dark sapphire glass
    mask = Image.new("L", size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(bounds, radius=r, fill=255)

    # Gradient fill
    gradient = Image.new("RGBA", size)
    g_draw = ImageDraw.Draw(gradient)
    for y in range(size[1]):
        ratio = y / size[1]
        # From Deep Obsidian (#0c101c) to Midnight Sapphire (#1a233a) to Cyber Indigo (#2e1065)
        r_col = int(12 + ratio * 34)
        g_col = int(16 + ratio * 20)
        b_col = int(28 + ratio * 72)
        g_draw.line([(0, y), (size[0], y)], fill=(r_col, g_col, b_col, 255))
    
    img.paste(gradient, (0, 0), mask)

    # Inner glow rim / border
    border_img = Image.new("RGBA", size, (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(border_img)
    b_draw.rounded_rectangle(bounds, radius=r, outline=(56, 189, 248, 180), width=4)
    b_draw.rounded_rectangle([bounds[0]+2, bounds[1]+2, bounds[2]-2, bounds[3]-2], radius=r-2, outline=(168, 85, 247, 140), width=2)
    img.paste(border_img, (0, 0), border_img)

    # Specular glass highlight at top
    glass = Image.new("RGBA", size, (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glass)
    g_draw.rounded_rectangle([bounds[0]+6, bounds[1]+6, bounds[2]-6, 210], radius=r-6, fill=(255, 255, 255, 28))
    glass = glass.filter(ImageFilter.GaussianBlur(10))
    img.paste(glass, (0, 0), mask)

    # 3. Draw High-Tech Vector Elements: Cyber Shield + Server Rack Matrix + Neon Key
    fg = Image.new("RGBA", size, (0, 0, 0, 0))
    fg_draw = ImageDraw.Draw(fg)

    # Shield polygon contour
    shield_pts = [
        (256, 115),  # Top center
        (380, 160),  # Top right
        (355, 305),  # Mid right
        (256, 405),  # Bottom point
        (157, 305),  # Mid left
        (132, 160),  # Top left
    ]
    # Outer shield border
    fg_draw.polygon(shield_pts, fill=(15, 23, 42, 220), outline=(56, 189, 248, 230))

    # Inner shield accent
    inner_shield = [
        (256, 135),
        (360, 175),
        (338, 295),
        (256, 380),
        (174, 295),
        (152, 175),
    ]
    fg_draw.polygon(inner_shield, fill=(20, 28, 55, 230), outline=(139, 92, 246, 200))

    # Server Blades (3 Layered Neon Racks)
    # Rack 1 (Top)
    fg_draw.rounded_rectangle([190, 195, 322, 225], radius=6, fill=(30, 41, 59, 240), outline=(56, 189, 248, 220), width=2)
    fg_draw.ellipse([202, 207, 210, 215], fill=(52, 211, 153, 255)) # Green LED
    fg_draw.ellipse([216, 207, 224, 215], fill=(56, 189, 248, 255)) # Blue LED
    fg_draw.line([(240, 210), (310, 210)], fill=(148, 163, 184, 180), width=3) # Server slot line

    # Rack 2 (Middle)
    fg_draw.rounded_rectangle([190, 238, 322, 268], radius=6, fill=(30, 41, 59, 240), outline=(139, 92, 246, 220), width=2)
    fg_draw.ellipse([202, 250, 210, 258], fill=(52, 211, 153, 255)) # Green LED
    fg_draw.ellipse([216, 250, 224, 258], fill=(251, 191, 36, 255)) # Amber LED
    fg_draw.line([(240, 253), (310, 253)], fill=(148, 163, 184, 180), width=3)

    # Rack 3 (Bottom)
    fg_draw.rounded_rectangle([190, 281, 322, 311], radius=6, fill=(30, 41, 59, 240), outline=(236, 72, 153, 220), width=2)
    fg_draw.ellipse([202, 293, 210, 301], fill=(52, 211, 153, 255)) # Green LED
    fg_draw.ellipse([216, 293, 224, 301], fill=(236, 72, 153, 255)) # Rose LED
    fg_draw.line([(240, 296), (310, 296)], fill=(148, 163, 184, 180), width=3)

    # Central Cyber Key (Glowing Electric Cyan Overlay)
    # Key Ring
    fg_draw.ellipse([236, 142, 276, 182], outline=(56, 189, 248, 255), width=4)
    fg_draw.ellipse([246, 152, 266, 172], outline=(168, 85, 247, 240), width=2)
    # Key Shaft
    fg_draw.line([(256, 182), (256, 355)], fill=(56, 189, 248, 255), width=5)
    # Key Teeth
    fg_draw.line([(256, 325), (274, 325)], fill=(56, 189, 248, 255), width=4)
    fg_draw.line([(256, 345), (270, 345)], fill=(168, 85, 247, 255), width=4)

    # Circuit nodes & traces
    fg_draw.line([(152, 175), (190, 210)], fill=(56, 189, 248, 120), width=2)
    fg_draw.line([(360, 175), (322, 210)], fill=(56, 189, 248, 120), width=2)
    fg_draw.line([(174, 295), (190, 296)], fill=(168, 85, 247, 120), width=2)
    fg_draw.line([(338, 295), (322, 296)], fill=(168, 85, 247, 120), width=2)

    img.paste(fg, (0, 0), fg)

    # Save to high-res passdesk.ico
    img.save(
        "passdesk.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    )
    # Also save as logo PNG for embedding or inspection
    img.save("passdesk_logo.png", format="PNG")
    print("Cool PassDesk logo & ICO created successfully!")

if __name__ == "__main__":
    create_cool_icon()
