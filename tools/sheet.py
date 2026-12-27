import sys; from PIL import Image
I=[Image.open(f).convert('RGB') for f in open(sys.argv[1]+'.list').read().split()]; w,h=I[0].size
W=Image.new('RGB',(w*2,h*((len(I)+1)//2)))
for i,x in enumerate(I):W.paste(x,((i%2)*w,(i//2)*h))
W.save(sys.argv[1]+'.png')
