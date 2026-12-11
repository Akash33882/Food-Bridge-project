from pathlib import Path

from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
size = 256
image = Image.new("RGBA", (size, size))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((4, 4, 251, 251), radius=60, fill="#24563a")
stroke = "#e9f5d9"
draw.line([(128,178),(128,118),(149,99),(181,77)], fill=stroke, width=10, joint="curve")
draw.line([(128,137),(106,119),(80,95)], fill=stroke, width=10, joint="curve")
draw.ellipse((143,64,198,107), outline=stroke, width=8)
draw.ellipse((61,80,115,126), outline=stroke, width=8)
draw.rounded_rectangle((74,173,182,184), radius=5, fill=stroke)
draw.arc((66,156,190,223), start=200, end=340, fill=stroke, width=8)

for filename in ("frontend/assets/foodbridge.png", "windows/src/main/resources/foodbridge.png",
                 "android/app/src/main/res/drawable/foodbridge.png"):
    location = root / filename
    location.parent.mkdir(parents=True,exist_ok=True)
    image.save(location)
image.save(root / "windows/src/main/resources/foodbridge.ico", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
