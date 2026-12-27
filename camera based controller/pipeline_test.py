"""Feed a real saved crop through the worker, then stop delivering frames."""
from pathlib import Path
from types import SimpleNamespace
from pipeline import Pipeline
from reference import CenterReference
from wheel import Event,clock,time,combine,Pad,np
d=np.load(Path('diagnostics/drop-20261227-024715.npz'),allow_pickle=False)
cam=SimpleNamespace(ready=Event(),active=True,frame=None)
pipe=Pipeline(cam,dict(smooth=32,dead=2,range=53,invert=True,hold=False))
pipe.center(d['center'],CenterReference(d['calibration'],d['corners']))
sink=SimpleNamespace(running=True,sample=None)
pipe.output=sink
frames=d['frames']
def deliver(gray):
    t=clock()
    cam.frame=t,gray
    cam.ready.set()
    while (pipe.latest is None or pipe.latest[1]!=t) and clock()-t<1:
        time.sleep(.002)
    assert not pipe.error and pipe.latest[1]==t
    return t
for i in range(55):
    t=deliver(frames[i])
    assert sink.sample[1]==t,i
for i in range(20,-1,-1):
    t=deliver(frames[i])
assert abs(sink.sample[0])>.2
last=sink.sample[1]
deliver(np.zeros_like(frames[0]))
time.sleep(.26)
x,t,hold=sink.sample
assert t==last and combine(Pad(1,255,255),x,clock()-t,hold)==Pad()
t=deliver(frames[0])
assert sink.sample[1]==t
cam.active=False
cam.ready.set()
print('PASS saved center frames, stopped feed, neutral combined report and reacquisition')
