import cv2 as cv
from ink import fallback
import numpy as np
import math, time, ctypes as ct
from threading import Thread, Event
from collections import namedtuple

clock = time.perf_counter
dictionary = cv.aruco.getPredefinedDictionary(cv.aruco.DICT_4X4_50)
marker = np.pad(cv.aruco.generateImageMarker(dictionary,0,504),84,constant_values=255)
params = cv.aruco.DetectorParameters()
params.cornerRefinementMethod = cv.aruco.CORNER_REFINE_SUBPIX
params.cornerRefinementWinSize = 3
detector = cv.aruco.ArucoDetector(dictionary,params)
square = np.float32([[-1,-1],[1,-1],[1,1],[-1,1]])

def demo(angle):
    a = math.radians(angle)
    r = np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
    q = square @ r.T
    dest = np.float32((q @ [[76,22],[-36,94]])/(1+q[:,0:1]*.095+q[:,1:]*.04)+[320,180])
    return cv.warpPerspective(marker,cv.getPerspectiveTransform((square+1)*335.5,dest),
                              (640,360),borderValue=65)

def detect(gray,proposal=None,reference=None):
    corners, ids, _ = detector.detectMarkers(gray)
    targets = [c[0] for c,i in zip(corners,ids.flatten()) if i==0] if ids is not None else []
    if not targets:
        targets = fallback(gray)
    if not targets and proposal is not None:
        return geometry(proposal)
    if not targets and reference is not None:
        recovered=reference.search(gray)
        if recovered is not None:
            return geometry(recovered)
    if len(targets)!=1:
        return None,None
    return geometry(targets[0])

def geometry(p):
    if min(np.linalg.norm(p-np.roll(p,1,axis=0),axis=1))<20:
        return None,None
    # Differential of the marker-to-image homography at its center.
    h = cv.getPerspectiveTransform(square,p)
    j = h[:2,:2]-h[:2,2:] @ h[2:,:2]
    if np.linalg.det(j)<=0 or np.linalg.cond(j)>4:
        return None,None
    return j,p

def roll(center,j):
    m = np.linalg.solve(center,j)
    return math.degrees(math.atan2(m[1,0]-m[0,1],m.trace()))

def curve(angle,c):
    dead=max(.5,c['dead']) if c.get('srp') else c['dead']
    x = max(0,abs(angle)-dead)/max(1,c['range']-dead)
    if c.get('srp'):
        x=x**1.3
    return math.copysign(min(1,x),angle)*(-1 if c['invert'] else 1)

def srp_filter(angle,previous,filtered,dt,speed):
    # Ignore tiny frame-to-frame fluctuations when estimating turn speed.
    rate=max(0,abs(angle-previous)-.65)/max(.015,dt)
    highway=1 if speed is None else min(1,max(0,(speed-60)/120))
    steady=35+(15+15*highway)*max(0,1-abs(angle)/8)
    fast=5 if filtered*(angle-previous)<0 and abs(filtered)>3 else 12
    weight=min(1,max(0,(rate-10)/105))
    return steady+(fast-steady)*weight

class Tracker:
    def __init__(self):
        self.center = None
        self.last = -math.inf
        self.angle = self.x = 0
        self.pose = None
        self.blend = -math.inf
        self.raw_angle = None
        self.tau=0
        self.missed = False
    def feed(self,j,t,c):
        if j is None:
            self.pose = None
            self.missed = True
            return
        self.pose = j
        if self.center is None:
            self.center = j
        a = roll(self.center,j)
        dt = t-self.last
        if abs(a)>150 or (dt<.15 and abs(a-self.raw_angle)>15+900*dt):
            self.pose = None
            self.missed = True
            return
        self.tau=c['smooth']
        if c.get('srp'):
            prev=self.raw_angle if dt<.15 else a
            self.tau=srp_filter(a,prev,self.angle,dt,c.get('speed'))
        self.raw_angle = a
        if dt>.08 and math.isfinite(self.last) and (self.missed or dt>=.24):
            self.from_x = self.x*gain(dt,c.get('hold',False))
            self.blend = t
        self.missed = False
        k = 1-math.exp(-dt*1000/max(.01,self.tau))
        self.angle += k*(a-self.angle)
        self.x = curve(self.angle,c)
        if t-self.blend<.10:
            # Blend from the actual held/faded output, never an old full turn.
            self.x = self.from_x+(self.x-self.from_x)*min(1,(t-self.blend+.01)/.10)
        self.last = t

Pad = namedtuple('Pad','buttons lt rt lx ly rx ry',defaults=[0]*7)
class State(ct.Structure):
    _fields_ = list(zip(['packet',*Pad._fields],[ct.c_uint32,ct.c_uint16,ct.c_uint8,ct.c_uint8]+[ct.c_int16]*4))
get_state = ct.WinDLL('xinput1_4').XInputGetState
def read_pad(slot):
    state=State()
    if get_state(slot,ct.byref(state))==0:
        return Pad(*(getattr(state,key) for key in Pad._fields))

def slots():
    return {i for i in range(4) if read_pad(i) is not None}

def gain(age,hold=False):
    return max(0,min(1,((.66 if hold else .24)-age)/.16))

def loss_label(age,hold=False):
    if age<.08:
        return 'TRACKING'
    if hold and age<.50:
        return 'LOST / HOLD'
    return 'LOST / FADING' if gain(age,hold)>0 else 'LOST / NEUTRAL'

def steering(x,age,hold=False):
    return Pad(lx=round(32767*max(-1,min(1,x))*gain(age,hold)))

def combine(source,x,age,hold=False):
    if source is None:
        return Pad()
    # Optional hold applies only to steering. Never latch throttle or buttons.
    base=source if age<.24 else Pad()
    return base._replace(lx=steering(x,age,hold).lx)

def send(device,p):
    r=device.report
    r.wButtons,r.bLeftTrigger,r.bRightTrigger=p.buttons,p.lt,p.rt
    r.sThumbLX,r.sThumbLY,r.sThumbRX,r.sThumbRY=p.lx,p.ly,p.rx,p.ry
    device.update()

def identify(device,before,source):
    # The ViGEm player index can disagree with Windows XInput (observed 0 vs 1).
    # Require a single new slot and prove ownership by two tiny stick reports.
    deadline=clock()+2
    while True:
        current=slots()
        added=current-before
        if source not in before or not before.issubset(current) or len(added)>1:
            raise RuntimeError('Feedback blocked: controller slots changed during setup.')
        if added:
            break
        if clock()>=deadline:
            raise RuntimeError('Feedback blocked: no new Xbox slot. Check HidHide and free slots.')
        time.sleep(.03)
    target=added.pop()
    try:
        for report in (Pad(rx=211,ry=-317),Pad(rx=-419,ry=263),Pad()):
            send(device,report)
            for _ in range(40):
                seen={i:read_pad(i) for i in range(4)}
                if {i for i,v in seen.items() if v is not None}!=current:
                    raise RuntimeError('Feedback blocked: controller connected or disconnected.')
                if seen[target]==report:
                    if report!=Pad() and any(seen[i]==report for i in before):
                        raise RuntimeError('Feedback blocked: a controller mirrors the output.')
                    break
                time.sleep(.005)
            else:
                raise RuntimeError('Feedback blocked: cannot confirm new Xbox slot.')
        return target
    finally:
        send(device,Pad())

class Bridge:
    def __init__(self,slot):
        before=slots()
        if slot not in before:
            raise RuntimeError(f'No controller in slot {slot}. Select the pad that responds to LT/RT.')
        if len(before)==4:
            raise RuntimeError('All Xbox slots occupied. Disconnect an unused pad.')
        import vgamepad as vg
        self.slot=slot
        self.device=vg.VX360Gamepad()
        try:
            self.virtual=identify(self.device,before,slot)
        except Exception:
            self.device=None
            raise
        self.running = True
        self.status = 'Waiting'
        self.observed = None
        self.sample = (0,-math.inf,False)
        Thread(target=self.loop,daemon=True).start()
    def loop(self):
        previous=None
        try:
            while self.running:
                x,t,hold = self.sample
                age = clock()-t
                if self.slot==self.virtual:
                    raise RuntimeError('Feedback blocked: same input and output slot.')
                source=read_pad(self.slot)
                output=read_pad(self.virtual)
                if source is None or output is None:
                    raise RuntimeError('Pad disconnected')
                if not self.running:
                    break
                # This poll precedes the next write, so pair it with the prior report.
                if previous is not None:
                    self.observed=(clock(),previous.lx,output.lx)
                previous=combine(source,x,age,hold)
                send(self.device,previous)
                self.status = f'Xbox {self.slot} -> {self.virtual} / Camera LX   '+loss_label(age,hold)
                time.sleep(.004)
        except Exception as e:
            self.status = str(e)
        finally:
            try:
                send(self.device,Pad())
            finally:
                self.device = None
                self.running = False

class Camera:
    def __init__(self,index):
        self.ready=Event()
        self.fps=0
        self.frame = None
        self.active = True
        self.error = 'Opening camera'
        Thread(target=self.capture,args=(index,),daemon=True).start()
    def capture(self,index):
        for backend in (cv.CAP_DSHOW,cv.CAP_MSMF):
            if not self.active:
                return
            cap = cv.VideoCapture(index,backend)
            try:
                cap.set(cv.CAP_PROP_FRAME_WIDTH,1280)
                cap.set(cv.CAP_PROP_FRAME_HEIGHT,720)
                cap.set(cv.CAP_PROP_BUFFERSIZE,1)
                while self.active:
                    ok,img = cap.read()
                    if not ok:
                        break
                    if self.frame is not None and np.array_equal(img,self.frame[1]):
                        if clock()-self.frame[0]>.24:
                            self.error = "Frozen camera"
                        continue
                    t=clock()
                    if self.frame is not None:
                        dt=t-self.frame[0]
                        self.fps=1/(.85/self.fps+.15*dt) if self.fps else 1/max(.001,dt)
                    self.frame = t,img
                    self.ready.set()
                    self.error = ''
                if self.frame is not None:
                    break
            finally:
                cap.release()
        self.error = 'Camera unavailable • retry Camera'






class LiveDetector:
    """Use motion only to propose corners. Decode the current image every time."""
    def __init__(self):
        self.previous = None
        self.reference = None
        self.last = self.scan = -math.inf

    def detect(self,gray,t):
        if t<=self.last:
            return None,None
        p = None
        if (self.previous is not None and self.previous.shape==gray.shape
                and t-self.last<.12):
            p = self.follow(gray)
            if p is not None:
                # Already decoded this frame. Refit locally instead of running
                # all full-frame threshold passes during a verified turn.
                if t-self.scan>=.18:
                    from ink import align,match
                    self.scan=t
                    fitted=align(gray,p)
                    if fitted is not None and cv.isContourConvex(fitted):
                        decoded=match(gray,fitted)
                        if decoded is not None and np.array_equal(decoded,fitted):
                            p=fitted
                j,p = geometry(p)
                if j is not None:
                    self.previous,self.p,self.last = gray,p,t
                    return j,p
            # If flow fails, search the last marker neighborhood first.
            # Only a fresh decode can renew the pose timestamp.
            margin=int(max(48,np.ptp(self.p,axis=0).max()*.8))
            x,y=np.maximum(0,self.p.min(0).astype(int)-margin)
            right,bottom=self.p.max(0).astype(int)+margin
            patch=gray[y:bottom,x:right]
            if patch.size and patch.size<gray.size*.6:
                _,local=detect(patch)
                if local is not None:
                    p=local+np.float32([x,y])
                    j,p=geometry(p)
                    if j is not None:
                        self.previous,self.p,self.last,self.scan=gray,p,t,t
                        return j,p
        self.scan = t
        j,p = detect(gray,p,self.reference)
        if p is not None:
            self.previous,self.p,self.last = gray,p,t
        else:
            self.previous = None
        return j,p

    def follow(self,gray):
        from ink import match, align
        # Fit a common motion to outer and internal corners to limit drift.
        grid = np.mgrid[-1:1:7j,-1:1:7j].reshape(2,-1).T.astype(np.float32)
        pts = cv.perspectiveTransform(grid[None],cv.getPerspectiveTransform(square,self.p))[0]
        # Build pyramids only over the controller, with motion padding.
        x,y=np.maximum(0,self.p.min(0).astype(int)-80)
        right,bottom=self.p.max(0).astype(int)+80
        offset=np.float32([x,y])
        moved,ok,err = cv.calcOpticalFlowPyrLK(
            self.previous[y:bottom,x:right],gray[y:bottom,x:right],pts-offset,None,
            winSize=(17,17),maxLevel=2,criteria=(3,12,.03))
        moved+=offset
        good = (ok.ravel()>0) & (err.ravel()<24)
        if good.sum()<16:
            return None
        affine,inliers = cv.estimateAffine2D(pts[good],moved[good],ransacReprojThreshold=2)
        if affine is None or inliers.sum()<16 or not .7<np.linalg.det(affine[:,:2])<1.4:
            return None
        p = cv.transform(self.p[None],affine)[0]
        if np.any(p<2) or np.any(p>np.array(gray.shape[::-1])-3):
            return None
        decoded = match(gray,p)
        if decoded is not None and np.array_equal(decoded,p):
            return p
        if self.reference and self.reference.verify(gray,p):
            return p
        # Flow can slip a few pixels at a direction change. Refit the four
        # edges locally before falling back to a full search. Require ID 0
        # in this frame with the same corner order for either path.
        fitted = align(gray,p)
        if fitted is not None and cv.isContourConvex(fitted):
            decoded = match(gray,fitted)
            if decoded is not None and np.array_equal(decoded,fitted):
                return fitted
