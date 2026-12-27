"""Simulate webcam degradation in memory. Pass the original portrait path."""
from wheel import *
import sys
im = cv.imread(sys.argv[1],0)
src = np.float32([[1080,1179],[1672,1143],[1730,1784],[1157,1839]])
tile = cv.warpPerspective(im,cv.getPerspectiveTransform(src,(square+1)*120+30),(300,300))
rng = np.random.default_rng(507)
bg = cv.resize(rng.integers(35,155,(24,40),dtype=np.uint8),(1280,720))
for contrast,blur,tilt in [(.55,1.3,.75),(.34,1.7,.60),(.26,1.9,.55)]:
    live=LiveDetector()
    errors,times,angles=[],[],[]
    for angle in range(-75,76,3):
        a=math.radians(angle)
        q=square @ np.array([[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]])
        dest=np.float32(45*(q @ [[tilt,.14],[-.22,1]])/(1+.06*q[:,0:1]+.03*q[:,1:])+[640+angle*.45,360])
        patch=cv.warpPerspective(tile,cv.getPerspectiveTransform((square+1)*120+30,dest-np.float32([512,232])),(256,256),borderValue=60)
        patch=cv.GaussianBlur(cv.convertScaleAbs(patch,alpha=contrast,beta=42),(11,11),blur)
        frame=bg.copy()
        frame[232:488,512:768]=np.clip(patch+rng.normal(0,2,patch.shape),0,255).astype(np.uint8)
        t=clock()
        j,p=live.detect(frame,(angle+75)/90)
        times.append((clock()-t)*1000)
        if p is not None:
            ideal = geometry(dest)[0]
            angles.append(abs(roll(ideal,j)))
            errors.append(np.linalg.norm(p-dest,axis=1).mean())
    print("worst roll error", max(angles,default=0))
    print(contrast,len(errors),'/51 worst corner mean',round(max(errors,default=0),2),'median ms',round(np.median(times),2))


    assert len(errors)>=49 and max(angles)<5
    seen=live.last
    for i in range(1,10):
        covered=frame.copy()
        covered[270:460,555:775]=100
        assert live.detect(covered,seen+i/30)==(None,None)
        assert live.last==seen
    assert live.detect(frame,seen+.35)[0] is not None
