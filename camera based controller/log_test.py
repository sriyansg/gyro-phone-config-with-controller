"""Offline console checks with deliberately different sent and observed LX."""
from live_log import LiveLog
from wheel import Bridge,Pad,loss_label,clock
from types import SimpleNamespace
from unittest.mock import patch
import re
lines=[]
log=LiveLog(lines.append)
tracker=SimpleNamespace(last=1.,angle=3.4,x=.25)
def tick(t,bridge=None,hold=False):
    log.tick(t,'CAM',tracker,30,loss_label(t-1.,hold),8192,bridge)
tick(1)
assert not lines
log.toggle(True,{})
log.frame(.96,2.,True,140,90,.012)
log.frame(.98,None,False,0,0,.014)
log.frame(.99,140.,False,140,90,.01)
log.frame(1.,4.,True,141,99,.011)
output=SimpleNamespace(running=True,slot=0,virtual=1,observed=(1.,8000,7900))
tick(1.01,output)
for key in ('TRACKING','span=+2.0:+4.0','miss/rej=1/1','raw=+4.0','filt=+3.4','ID=141/99','pad=0->1','sent=+8000 win=+7900','LX=+8192'):
    assert key in lines[-1],key
assert re.match(r'\d\d:\d\d:\d\d\.\d{3}',lines[-1])
n=len(lines)
for i in range(99):tick(1.01+i/1000)
assert len(lines)==n
log.frame(1.1,None,False,0,0,.05)
tick(1.15)
assert 'LOST / FADING' in lines[-1] and 'ID=MISS' in lines[-1] and 'pad=OFF' in lines[-1]
tick(1.27,hold=True)
assert 'LOST / HOLD' in lines[-1]
tick(1.4)
assert 'LOST / NEUTRAL' in lines[-1]
log.toggle(False,{})
tick(2)
assert lines[-1].endswith('OFF')
# Verify bridge compares the preceding sent report with actual XInput.
b=SimpleNamespace(slot=0,virtual=1,running=True,device=object(),sample=(.5,clock(),False))
reports=[]
def send(_,p):
    reports.append(p)
    if len(reports)==2:b.running=False
with patch('wheel.read_pad',side_effect=lambda i:Pad(rt=44) if i==0 else Pad(lx=16111)),patch('wheel.send',send):
    Bridge.loop(b)
assert b.observed[1:]==(16384,16111) and reports[0].rt==44 and reports[-1]==Pad()
print('PASS live toggle, timestamps, rate cap, excursions, loss states, virtual readback and stop')
