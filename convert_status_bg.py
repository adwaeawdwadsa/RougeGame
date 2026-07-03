from PIL import Image

img = Image.open('assets/images/ui/00808.bmp')
img = img.convert('RGBA')
data = img.getdata()
new_data = []
for item in data:
    if item[0] < 20 and item[1] < 20 and item[2] < 20:
        new_data.append((0, 0, 0, 0))
    else:
        new_data.append(item)
img.putdata(new_data)
img.save('assets/images/ui/status_bg_clean.png')
print('转换完成')