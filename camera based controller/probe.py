"""Optional private photo test. Pass path to the original portrait as argument."""
from wheel import *
import sys

im = cv.imread(sys.argv[1],0)
assert im.shape == (3840,2880)
src = np.float32([[1080,1179],[1672,1143],[1730,1784],[1157,1839]])
for h in [3840,1440,1080,720,540,360,270,200,160]:
    s = cv.resize(im,(h*3//4,h),interpolation=cv.INTER_AREA)
    j,p = detect(s)
    assert p is not None and np.max(np.abs(p-src*h/3840))<max(4,h*.008),h
    print(h,'OK')
s = cv.resize(im,(405,540),interpolation=cv.INTER_AREA)
assert detect(np.hstack([s,s]))[0] is None
s[175:235,145:255]=200
assert detect(s)[0] is None
tile = cv.warpPerspective(im,cv.getPerspectiveTransform(src,(square+1)*240+60),(600,600))
for size in [120,90,70,55,45,35]:
    errors,times=[],[]
    for angle in [0]+[i for i in range(-120,121,5) if i]:
        a=math.radians(angle)
        q=square @ np.array([[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]])
        dest=np.float32(size/2*(q @ [[.78,.22],[-.34,.95]])/(1+.07*q[:,0:1]+.035*q[:,1:])+[640,360])
        frame=cv.warpPerspective(tile,cv.getPerspectiveTransform((square+1)*240+60,dest),(1280,720),borderValue=95)
        t=clock()
        j,p=detect(frame)
        times.append((clock()-t)*1000)
        if angle==0:
            assert j is not None
            center=j
        if j is not None:
            errors.append(abs(roll(center,j)-angle))
    print(size,len(errors),'/49 max degrees',round(max(errors),2),'median ms',round(np.median(times),2))
    assert max(errors)<5 and (size<90 or len(errors)==49)
