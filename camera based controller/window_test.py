"""Controlled Tk comparison. No webcam, game, controller writes, or settings saves."""
import tkinter as tk
from pathlib import Path
from wheel import *
from reference import CenterReference
import sys
from types import SimpleNamespace
from unittest.mock import patch

d=np.load(Path('diagnostics/drop-20261227-024715.npz'))
frames=d['frames']
origin=np.float32([475,220])
ox,oy=map(int,origin)
bg=cv.resize(np.random.default_rng(53).integers(40,170,(35,62),dtype=np.uint8),(1280,720))
images=[]
for frame in frames[:21]:
    image=bg.copy()
    image[oy:oy+len(frame),ox:ox+frame.shape[1]]=frame
    images.append(cv.cvtColor(image,cv.COLOR_GRAY2BGR))
images+=images[-2:0:-1]
class Source:
    def __init__(self,index):
        self.ready=Event()
        self.frame=None
        self.active=True
        self.error=''
        self.fps=30.
        self.count=0
        Thread(target=self.run,daemon=True).start()
    def run(self):
        start=clock()
        while self.active:
            self.frame=clock(),images[self.count%len(images)]
            self.ready.set()
            self.count+=1
            time.sleep(max(0,start+self.count/30-clock()))
class Sink:
    running=True
    status='Preview test only'
    observed=None
    slot=0
    virtual=1
    def __init__(self):
        self.history=[]
    @property
    def sample(self):return (0,-math.inf,False)
    @sample.setter
    def sample(self,value):
        self.history.append((clock(),value[1],value[0]))
env={'__file__':str(Path('app.py').resolve()),'__name__':'benchmark'}
with patch.object(tk.Tk,'mainloop',lambda self:None):
    exec(compile(Path('app.py').read_text('utf-8-sig'),'app.py','exec'),env)
root=env['root']
env['Camera']=Source
env['read_pad']=lambda slot:None
env['source'](True)
env['tracker'].center=d['center']
env['vision'].reference=CenterReference(cv.cvtColor(images[0],cv.COLOR_BGR2GRAY),detect(frames[0])[1]+origin)
env['pipeline'].center(d['center'],env['vision'].reference)
env['centered']=True
sink=Sink()
env['bridge']=sink
env['pipeline'].output=sink
source=env['cam']
def phase(i):
    if i==3:
        source.active=False
        root.destroy()
        return
    if i:root.iconify()
    def begin():
        t0=clock()
        state=root.state()
        n=source.count
        if i==2:
            def block():
                if clock()-t0<3.8:
                    time.sleep(.13)
                    root.after(210,block)
            root.after(180,block)
        def end():
            t1=clock()
            hist=[r for r in sink.history if t0<=r[0]<t1]
            if hist:
                a,b,x=np.array(hist).T
                age=np.diff(a)+(a-b)[:-1]
                print(state,'UI stalls',i==2,'source fps',round((source.count-n)/(t1-t0),1),'updates',len(a),'fresh',sum(np.diff(b)>0)+1,'peak sample age ms',round(max(age)*1000),'fade gaps',sum(age>.08),'neutral gaps',sum(age>.24),'LX range',round(min(x),2),round(max(x),2),flush=True)
            else:print('NO SAMPLES')
            phase(i+1)
        root.after(4000,end)
    root.after(550,begin)
root.after(300,lambda:phase(0))
root.mainloop()
