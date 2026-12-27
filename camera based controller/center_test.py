"""Run with the original marker portrait. No camera or gamepad access."""
from wheel import *
import sys
im=cv.imread(sys.argv[1],0)
src=np.float32([[1080,1179],[1672,1143],[1730,1784],[1157,1839]])
tile=cv.warpPerspective(im,cv.getPerspectiveTransform(src,(square+1)*120+30),(300,300))
rng=np.random.default_rng(53)
live=LiveDetector()
tracker=Tracker()
cfg=dict(range=53,dead=2,smooth=32,invert=1)
background=cv.resize(rng.integers(20,200,(48,80),dtype=np.uint8),(1280,720))
angles=[-53]*6+list(range(-52,0,4))+[0]*24
times=[]
miss=[]
for i,angle in enumerate(angles):
    a=math.radians(angle)
    q=square @ [[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]]
    dest=np.float32(83*(q @ [[.84,.08],[-.15,1]])/(1+.045*q[:,0:1]+.02*q[:,1:])+[160+angle*.3,160])
    patch=cv.warpPerspective(tile,cv.getPerspectiveTransform((square+1)*120+30,dest),(320,320),borderValue=60)
    lighting=max(0,1-abs(angle)/35)
    ramp=(np.arange(320)-160)*.39*lighting
    patch=cv.GaussianBlur(patch,(11,11),1.65)*.49+43+ramp+rng.normal(0,2,patch.shape)
    frame=background.copy()
    frame[200:520,480:800]=np.clip(patch,0,255).astype(np.uint8)
    t=i*.055
    start=clock()
    j,p=live.detect(frame,t)
    times.append((clock()-start)*1000)
    if i==0:
        tracker.center=geometry(np.float32(83*(square @ [[.84,.08],[-.15,1]])/(1+.045*square[:,0:1]+.02*square[:,1:])+160))[0]
    tracker.feed(j,t,cfg)
    if tracker.pose is None:miss.append(i)
    if i==5:print('right',tracker.angle,tracker.x)
print('misses',miss,'center',tracker.angle,tracker.x,'median/p95 ms',np.percentile(times,[50,95]))
assert not miss and tracker.x==0
cold=LiveDetector()
start=clock()
j,p=cold.detect(frame,0)
print('cold center',j is not None,(clock()-start)*1000)
assert j is not None
# Removing the marker must stop refresh even on the same lighting gradient.
last=tracker.last
covered=frame.copy()
covered[200:520,480:800]=np.clip(100+ramp,0,255)
for dt in (.055,.11,.165,.22,.241):
    j,p=live.detect(covered,last+dt)
    tracker.feed(j,last+dt,cfg)
    assert j is None and tracker.last==last
    output=steering(1,dt)
    if dt<.08:
        assert output.lx==32767
    elif dt<.24:
        assert 0<output.lx<32767 and output.rt==0
    else:
        assert output==Pad()
assert live.detect(frame,last+.30)[0] is not None
assert curve(-53,cfg)==1 and curve(0,cfg)==0
# Wrong codes under the same light must not pass either decoder.
from ink import match
for marker_id in range(1,50):
    wrong=cv.aruco.generateImageMarker(dictionary,marker_id,180)
    patch=cv.warpPerspective(wrong,cv.getPerspectiveTransform((square+1)*89.5,dest),(320,320),borderValue=255)
    patch=np.clip(cv.GaussianBlur(patch,(11,11),1.65)*.49+43+ramp,0,255).astype(np.uint8)
    assert match(patch,dest) is None and detect(patch)[0] is None,marker_id
print('PASS shaded center, occlusion, timeout, reacquisition, 49 shaded negatives')
