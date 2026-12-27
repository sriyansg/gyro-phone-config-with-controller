"""Offline dropout tests. No camera or Xbox output."""
from wheel import *
from reference import CenterReference
from dropout import Recorder,replay
import sys,tempfile,contextlib,io
from pathlib import Path
cfg=dict(range=53,dead=2,smooth=32,invert=1,hold=False)
for hold in (False,True):
    cfg['hold']=hold
    for direction in (-1,1):
        for duration in (.06,.12,.34,1.6):
            tracker=Tracker()
            tracker.center=np.eye(2)
            a=math.radians(direction*60)
            turn=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
            tracker.feed(turn,0,cfg)
            assert tracker.x==-direction
            tracker.feed(None,duration,cfg)
            before=steering(tracker.x,duration,hold)
            assert before==Pad(lx=before.lx)
            if duration<.08 or (hold and duration<.5):
                assert before.lx==-direction*32767
            if duration>=.24:
                assert before.rt==before.buttons==0
                if not hold or duration>=.66:assert before==Pad()
            if duration>=.08:assert loss_label(duration,hold).startswith('LOST')
            tracker.feed(np.eye(2),duration,cfg)
            if duration>=.08:
                assert abs(tracker.x-before.lx/32767)<.15
            for i in range(1,12):
                tracker.feed(np.eye(2),duration+i*.033,cfg)
            assert tracker.x==0
    assert steering(1,.66,hold)==Pad()
assert .49<gain(.58,True)<.51
assert gain(.50,True)==1 and gain(.24)==0
# Exercise the worker's stop/disconnect branches with in-memory fakes only.
import wheel
from unittest.mock import patch
for disconnect in (False,True):
    sent=[]
    class Dummy:
        running=True
        slot=0
        virtual=1
        device=object()
        sample=(1,clock()-.3,True)
    dummy=Dummy()
    def fake_send(device,report):
        sent.append(report)
        dummy.running=False
    with patch.object(wheel,'read_pad',return_value=None if disconnect else Pad()),patch.object(wheel,'send',fake_send):
        Bridge.loop(dummy)
    assert sent[-1]==Pad() and not dummy.running
    assert len(sent)==(1 if disconnect else 2)
print('PASS hold/fade, both directions, short/long loss, recovery, stop and disconnect')
# Original photo rectified in memory, with the paper margin darkened.
im=cv.imread(sys.argv[1],0)
src=np.float32([[1080,1179],[1672,1143],[1730,1784],[1157,1839]])
tile=cv.warpPerspective(im,cv.getPerspectiveTransform(src,(square+1)*120+30),(300,300))
def make(angle,margin):
    a=math.radians(angle)
    q=square @ [[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]]
    dest=np.float32(83*(q @ [[.84,.08],[-.15,1]])/(1+.045*q[:,0:1]+.02*q[:,1:])+[320+angle*.35,240])
    frame=cv.warpPerspective(tile,cv.getPerspectiveTransform((square+1)*120+30,dest),(640,480),borderValue=65)
    if not margin:
        mask=np.zeros_like(frame)
        cv.fillConvexPoly(mask,np.int32(dest),255)
        frame[mask==0]=93
    return cv.GaussianBlur(frame,(7,7),1.3),dest
base,corners=make(0,True)
ref=CenterReference(base,corners)
center=geometry(corners)[0]
for angle in [-57,65,-7,0,7]:
    img,actual=make(angle,abs(angle)>20)
    j,q=detect(img,reference=ref)
    print(angle,'baseline',detect(img)[0] is not None,'with reference',j is not None)
    assert j is not None and abs(roll(center,j)-angle)<5
for i in range(1,50):
    wrong=cv.aruco.generateImageMarker(dictionary,i,120)
    frame=cv.warpPerspective(wrong,cv.getPerspectiveTransform((square+1)*59.5,corners),(640,480),borderValue=255)
    assert ref.search(frame) is None,i
with tempfile.TemporaryDirectory() as tmp:
    rec=Recorder(base,corners,center,cfg,Path(tmp))
    for i in range(42):
        ok=i<5 or i>=14
        rec.add(base if ok else np.full_like(base,100),i*.1,ok,0,8)
    rec.worker.join()
    next(Path(tmp).glob('*.npz')).with_suffix('.csv').write_text('frame,visible\n1,1\n8,0\n16,1\n')
    with contextlib.redirect_stdout(io.StringIO()):
        result=replay(next(Path(tmp).glob('*.npz')))
    assert result[:5].all() and not result[5:14].any() and result[14:].all()
    print('PASS recorder and replay',len(result),'frames')
