from wheel import *
from types import SimpleNamespace
assert dictionary is not None and ct.sizeof(State)==16
assert np.array_equal(cv.imread('Marker.png',0),marker)
center = detect(demo(0))[0]
errors=[]
for a in range(-140,141,2):
    img = cv.GaussianBlur(demo(a),(5,5),1)
    j,p = detect(img)
    assert j is not None,a
    errors.append(abs(roll(center,j)-a))
print(len(errors),'views, worst error',max(errors))
assert max(errors)<2
assert detect(np.zeros((360,640),np.uint8))[0] is None
assert detect(np.hstack([demo(0),demo(30)]))[0] is None
assert detect(np.pad(cv.aruco.generateImageMarker(dictionary,1,120),30,constant_values=255))[0] is None
img = demo(0)
img[:180]=0
assert detect(img)[0] is None
c=dict(smooth=45,dead=2,range=60,invert=0)
t=Tracker()
t.feed(center,0,c)
t.feed(detect(demo(20))[0],.03,c)
assert 0<t.angle<20
t.feed(None,.05,c)
assert t.last==.03
t.feed(detect(demo(125))[0],.06,c)
assert t.last==.03
assert curve(-1,c)==0 and curve(62,c)==1
c['invert']=1
assert curve(-60,c)==1
assert steering(1,.01)==Pad(lx=32767)
assert abs(steering(-1,.16).lx+16384)<=1
assert steering(1,.24)==Pad()
d=SimpleNamespace(report=SimpleNamespace(),update=lambda:None)
for x in (-1,-.5,0,.5,1):
    for age in (0,.16,.25,.51,.72):
        for hold in (False,True):
            report=steering(x,age,hold)
            assert report==Pad(lx=report.lx)
            source=Pad(0x9123,255,155,-1789,-321,987,654)
            combined=combine(source,x,age,hold)
            expected=source._replace(lx=report.lx) if age<.24 else report
            assert combined==expected and combine(None,x,age,hold)==Pad()
            send(d,combined)
            r=d.report
            assert (r.wButtons,r.bLeftTrigger,r.bRightTrigger,r.sThumbLX,r.sThumbLY,r.sThumbRX,r.sThumbRY)==expected
print('PASS camera LX + physical buttons, triggers, LY and right stick, stale neutral')
for other in range(1,50):
    img = np.pad(cv.aruco.generateImageMarker(dictionary,other,96),24,constant_values=255)
    assert not fallback(img),other
rng=np.random.default_rng(42)
for i in range(50):
    noise=rng.integers(0,256,(240,320),dtype=np.uint8)
    assert not fallback(noise)
    scene=np.full_like(noise,220)
    for _ in range(15):
        cv.rectangle(scene,tuple(rng.integers(0,220,2)),tuple(rng.integers(0,220,2)),35,-1)
    assert not fallback(scene)
print('PASS 49 alternate IDs, 50 noise and 50 random rectangle scenes')

# A motion estimate alone must never keep controller output live.
for replacement in ('blank','covered','wrong','noise'):
    live = LiveDetector()
    tracker = Tracker()
    frame = demo(0)
    for t in (0,.033):
        j,p0 = live.detect(frame,t)
        assert j is not None
        tracker.feed(j,t,c)
    assert live.detect(frame,.033)==(None,None)
    lost = frame.copy()
    if replacement=='blank':
        lost.fill(130)
    elif replacement=='covered':
        lost[135:228,260:380]=130
    elif replacement=='wrong':
        other = cv.aruco.generateImageMarker(dictionary,1,120)
        replacement_img=cv.warpPerspective(other,cv.getPerspectiveTransform((square+1)*59.5,p0),frame.shape[::-1],borderValue=255)
        cv.fillConvexPoly(lost,np.int32(p0),255)
        lost=cv.min(lost,replacement_img)
    else:
        lost=rng.integers(0,256,frame.shape,dtype=np.uint8)
    for t in (.066,.12,.19,.274):
        j,_ = live.detect(lost,t)
        assert j is None,replacement
        tracker.feed(j,t,c)
        assert tracker.last==.033
    assert steering(.8,.274-tracker.last)==Pad()
    assert live.detect(demo(15),.32)[0] is not None
print('PASS live loss, stale time, neutral at timeout, and reacquisition')

# The player index is unreliable. Prove ownership via the XInput slot delta.
from unittest.mock import patch
import wheel
for mode in ('ok','mirror','missing','multiple','changed','unresponsive'):
    history=[]
    def observed(i):
        if i==0:
            return history[-1] if mode=='mirror' else Pad(rt=31)
        if i==1:
            return Pad() if mode=='unresponsive' else history[-1]
    current={'missing':{1},'multiple':{0,1,2},'changed':{0,1}}.get(mode,{0,1})
    with patch.object(wheel,'slots',return_value=current),patch.object(wheel,'read_pad',side_effect=observed),patch.object(wheel,'send',side_effect=lambda _,p:history.append(p)),patch.object(wheel.time,'sleep'):
        try:
            target=identify(None,{0,2} if mode=='changed' else {0},0)
            assert mode=='ok' and target==1
        except RuntimeError as e:
            assert mode!='ok' and 'Feedback blocked' in str(e)
        assert not history or history[-1]==Pad()
print('PASS verified new slot, mirrored input, lost source, ambiguous slots, failed handshake')
