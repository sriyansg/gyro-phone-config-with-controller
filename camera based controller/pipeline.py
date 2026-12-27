"""Latest-frame tracking independent of Tk scheduling and rendering."""
from collections import deque
from copy import copy
from threading import Thread
import cv2 as cv
import numpy as np
from wheel import Tracker, LiveDetector, clock, roll

class Pipeline:
    def __init__(self,camera,settings):
        self.camera=camera
        self.settings=settings
        self.engine=(Tracker(),LiveDetector())
        self.output=None
        self.latest=None
        self.metrics=deque(maxlen=60)
        self.error=''
        Thread(target=self.run,daemon=True).start()

    def center(self,j,ref):
        tracker,vision=Tracker(),LiveDetector()
        tracker.center=j
        vision.reference=ref
        self.engine=tracker,vision
        self.latest=None

    def run(self):
        cam=self.camera
        last=None
        fps=0
        while cam.active:
            cam.ready.wait(.1)
            cam.ready.clear()
            frame=cam.frame
            if frame is None or (last is not None and frame[0]<=last):
                continue
            t,img=frame
            if last is not None:
                dt=max(.001,t-last)
                fps=1/(.85/fps+.15*dt) if fps else 1/dt
            last=t
            engine=self.engine
            tracker,vision=engine
            try:
                gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY) if img.ndim==3 else img
                j,p=vision.detect(gray,t)
                cfg=self.settings
                tracker.feed(j,t,cfg)
                if engine is not self.engine or not cam.active:
                    continue
                out=self.output
                if out is not None and out.running:
                    out.sample=tracker.x,tracker.last,cfg['hold']
                proc=clock()-t
                size=short=0
                if p is not None:
                    lengths=np.linalg.norm(p-np.roll(p,-1,axis=0),axis=1)
                    size,short=round(lengths[0]),round(min(lengths))
                angle=roll(tracker.center,j) if j is not None else None
                self.metrics.append((t,angle,tracker.pose is not None,size,short,proc))
                self.latest=(engine,t,img,gray,p,copy(tracker),fps,proc,size,short)
                self.error=''
            except Exception as exc:
                # Do not renew the timestamp on errors. The bridge watchdog
                # uses the original capture time even when the UI is blocked.
                self.error=str(exc)
