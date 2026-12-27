from wheel import *
from speed import Speed
from reference import CenterReference
c=dict(smooth=32,dead=0,range=53,invert=True,hold=False,srp=True,speed=230)
assert curve(53,c)==-1 and curve(-53,c)==1 and curve(.49,c)==0
assert srp_filter(0,0,0,.033,220)==65 and srp_filter(0,0,0,.033,40)==50
assert srp_filter(8,0,0,.033,200)==12 and srp_filter(-5,8,8,.033,200)==5
def pose(a):
    a=math.radians(a)
    return np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
for sign in (-1,1):
    tr=Tracker()
    tr.feed(pose(0),0,c)
    tr.feed(pose(sign*12),.033,c)
    assert abs(tr.angle)>11
    tr.feed(pose(-sign*10),.066,c)
    assert tr.angle*sign< -9 and tr.tau==5
    tr.feed(None,.33,c)
    assert combine(Pad(1,255,255),tr.x,.33-tr.last)==Pad()
d=np.load('diagnostics/drop-20261227-024715.npz')
v=LiveDetector()
v.reference=CenterReference(d['calibration'],d['corners'])
standard,highway=Tracker(),Tracker()
standard.center=highway.center=d['center']
samples=[]
for i,(t,f) in enumerate(zip(d['times'],d['frames'])):
    if i>=55:break
    j,p=v.detect(f,t)
    assert j is not None
    standard.feed(j,t,dict(c,srp=False))
    highway.feed(j,t,c)
    if i>=30:samples.append([standard.x,highway.x])
print('RMS LX percent in saved near-center frames',np.sqrt(np.mean(np.square(samples),axis=0))*100)
assert np.std(samples,axis=0)[1]<np.std(samples,axis=0)[0]
print('Speed now',Speed().read(),'PASS')
