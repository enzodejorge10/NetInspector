from PIL import Image, ImageDraw
from pathlib import Path
im=Image.new('RGBA',(256,256),(8,13,22,255)); d=ImageDraw.Draw(im)
d.rounded_rectangle((14,14,242,242),radius=55,outline=(22,119,255,255),width=15)
center=(128,128)
for pt in [(68,78),(188,78),(68,178),(188,178)]:
 d.line((center,pt),fill=(0,217,255,255),width=10)
 d.ellipse((pt[0]-15,pt[1]-15,pt[0]+15,pt[1]+15),fill=(234,243,255,255))
d.ellipse((105,105,151,151),fill=(0,217,255,255))
out=Path(__file__).resolve().parents[1]/'src/netinspector/resources/icons/netinspector.ico'; im.save(out,format='ICO',sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
