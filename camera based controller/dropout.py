"""Local opt-in dropout recorder and offline replay. Never opens any devices."""
from pathlib import Path
from collections import deque
from threading import Thread
import time
import numpy as np

folder=Path(__file__).resolve().parent/'diagnostics'

class Recorder:
    def __init__(self,gray,p,center,config,directory=folder):
        self.directory=directory
        self.center=center.copy()
        self.config=config
        side=int(np.clip(np.linalg.norm(p-np.roll(p,1,axis=0),axis=1).max()*3,220,480))
        h,w=gray.shape
        self.xy=np.int32(np.clip(p.mean(0)-side/2,0,[max(0,w-side),max(0,h-side)]))
        self.side=side
        self.calibration=self.crop(gray)
        self.corners=p-self.xy.astype(np.float32)
        self.ref_patch=np.empty(0,np.uint8)
        self.frames=deque(maxlen=180)
        self.trigger=None
        self.done=False
        self.status='Armed • cropped only'

    def crop(self,gray):
        x,y=self.xy
        return gray[y:y+self.side,x:x+self.side].copy()

    def add(self,gray,t,accepted,angle,processing):
        if self.done:
            return
        if self.trigger is None:
            while self.frames and t-self.frames[0][0]>1.3:
                self.frames.popleft()
        self.frames.append((t,self.crop(gray),accepted,angle,processing))
        if self.trigger is None and not accepted:
            self.trigger=t
            self.status='Recording dropout…'
        if self.trigger is not None:
            if accepted and t-self.trigger<.12:
                self.trigger=None
                self.status='Armed • cropped only'
            elif t-self.trigger>=3 or len(self.frames)>=179:
                self.finish()

    def finish(self):
        if self.done:
            return
        self.done=True
        if not self.frames:
            self.status='Off • no frames'
            return
        self.status='Saving…'
        self.worker=Thread(target=self.save,daemon=False)
        self.worker.start()

    def save(self):
        try:
            self.directory.mkdir(exist_ok=True,parents=True)
            path=self.directory/time.strftime('drop-%Y%m%d-%H%M%S.npz')
            t,images,accepted,angles,ms=zip(*self.frames)
            np.savez_compressed(path,frames=np.stack(images),times=np.array(t)-t[0],
                accepted=accepted,angles=angles,processing=ms,center=self.center,
                calibration=self.calibration,ref_patch=self.ref_patch,corners=self.corners,**self.config)
            self.status='Saved in diagnostics'
        except Exception as exc:
            self.status='Save failed: '+str(exc)

def replay(path,show=False):
    import cv2 as cv
    from wheel import LiveDetector,Tracker
    from reference import CenterReference
    with np.load(path,allow_pickle=False) as data:
        vision=LiveDetector()
        vision.reference=CenterReference(data['calibration'],data['corners'])
        if 'ref_patch' in data and data['ref_patch'].size:
            vision.reference.ref=data['ref_patch']
        tracker=Tracker()
        tracker.center=data['center']
        config={k:data[k].item() for k in ('range','dead','smooth','invert','hold')}
        config['srp']=bool(data['srp']) if 'srp' in data else False
        times,original=data['times'],data['accepted']
        angles,ms=data['angles'],data['processing']
        accepted=[]
        print('frame  time   live  replay  live_deg replay_deg live_ms')
        for i,(t,img) in enumerate(zip(times,data['frames'])):
            j,p=vision.detect(img,t)
            tracker.feed(j,t,config)
            ok=tracker.pose is not None
            accepted.append(ok)
            print(f'{i:4} {t:6.2f} {int(original[i]):5} {int(ok):6} {angles[i]:9.1f} {tracker.angle:10.1f} {ms[i]:7.1f}')
            if show:
                rgb=cv.cvtColor(img,cv.COLOR_GRAY2BGR)
                if ok:
                    cv.polylines(rgb,[np.int32(p)],True,(50,255,80),2)
                cv.putText(rgb,str(i)+(' OK' if ok else ' LOST'),(8,23),0,.6,(0,200,255),2)
                cv.imshow('Apex replay - Esc exits',rgb)
                if cv.waitKey(60)==27:
                    break
        if show:
            cv.destroyAllWindows()
        print('Original detections',sum(original),'Replay detections',sum(accepted),'of',len(times))
        labels=Path(path).with_suffix('.csv')
        if labels.exists() and len(accepted)==len(times):
            import csv
            with labels.open(encoding='utf-8-sig') as f:
                for row in csv.DictReader(f):
                    i=int(row['frame'])
                    expected=int(row['visible'])
                    if accepted[i]!=expected:
                        raise AssertionError(f'Frame {i}: expected visible={expected}')
            print('PASS reviewed frames')
        return np.array(accepted)

if __name__=='__main__':
    import sys
    args=[a for a in sys.argv[1:] if a!='--show']
    path=Path(args[0]) if args else max(folder.glob('drop-*.npz'),default=None)
    if not path:
        raise SystemExit('No local dropout clips yet.')
    replay(path,'--show' in sys.argv)
