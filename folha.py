#!/usr/bin/env python3
"""folha.py pasta [saida.jpg] — contact sheet (3 colunas) dos slide-*.png de uma pasta."""
import sys, glob, os
from PIL import Image
d = sys.argv[1]; fs = sorted(glob.glob(os.path.join(d, 'slide-*-post.png'))) or sorted(glob.glob(os.path.join(d, '*.png')))
cols = 3; tw = 520; ims = [Image.open(f).convert('RGB') for f in fs]; th = int(tw * ims[0].height / ims[0].width)
rows = (len(ims) + cols - 1) // cols; g = 14
sh = Image.new('RGB', (cols * tw + (cols + 1) * g, rows * th + (rows + 1) * g), (28, 30, 31))
for i, im in enumerate(ims): sh.paste(im.resize((tw, th), Image.LANCZOS), (g + (i % cols) * (tw + g), g + (i // cols) * (th + g)))
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(d, 'folha.jpg'); sh.save(out, quality=88); print(out, sh.size)
