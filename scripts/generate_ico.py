from PIL import Image
import os

png_path = r"tools\KeePassXC\share\icons\application\256x256\apps\keepassxc.png"
if os.path.exists(png_path):
    img = Image.open(png_path)
    img.save("passdesk.ico", format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("passdesk.ico created successfully!")
else:
    print("PNG not found, generating custom icon")
    img = Image.new("RGBA", (256, 256), color=(10, 132, 255, 255))
    img.save("passdesk.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    print("Default passdesk.ico created!")
