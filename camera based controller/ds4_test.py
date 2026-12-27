from ds4_output import *
from types import SimpleNamespace
from unittest.mock import patch
import ds4_output
r=SimpleNamespace()
device=SimpleNamespace(report=r,update=lambda:None,_devicep=1)
for direction,expected in [(-1,0),(0,128),(1,255)]:
    p=Pad(0xf3f9,255,145,-111,32767,-32768,-32768)
    send_ds4(device,combine(p,direction,0))
    assert (r.bThumbLX,r.bThumbLY,r.bThumbRX,r.bThumbRY)==(expected,0,0,255)
    assert r.wButtons==0xfff1 and (r.bTriggerL,r.bTriggerR)==(255,145)
for mask,expected in [(0x1000,32),(0x2000,64),(0x4000,16),(0x8000,128),(16,8192),(32,4096),(64,16384),(128,32768),(256,256),(512,512)]:
    send_ds4(device,Pad(buttons=mask))
    assert r.wButtons==expected+8
for i,mask in enumerate((1,9,8,10,2,6,4,5,0)):
    send_ds4(device,Pad(buttons=mask))
    assert r.wButtons==i
for age,hold,target in [(.16,False,191),(.24,False,128),(.32,True,255),(.66,True,128)]:
    send_ds4(device,combine(p,1,age,hold))
    assert r.bThumbLX==target
    if age>=.24:
        assert r.wButtons==8 and r.bTriggerL==r.bTriggerR==0
        assert r.bThumbLY==r.bThumbRX==r.bThumbRY==128
for connected,physical,attached in [({0,1},p,True),({0},None,True),({0},p,False),({0},p,True)]:
    history=[]
    b=SimpleNamespace(client=SimpleNamespace(vigem_target_is_attached=lambda _:attached),slot=0,before={0},device=device,running=True,sample=(1,clock(),False))
    def send(d,report):
        history.append(report)
        b.running=False
    with patch.object(ds4_output,'slots',return_value=connected),patch.object(ds4_output,'read_pad',return_value=physical),patch.object(ds4_output,'send_ds4',send):
        DS4Bridge.loop(b)
    assert history[-1]==Pad()
    assert len(history)==(2 if connected=={0} and physical and attached else 1)
print('PASS DS4 axes, triggers, buttons, D-pad, fade, hold, disconnect and remapper block')
