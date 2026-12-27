"""Virtual DS4 transport for the same combined Xbox + camera report."""
from threading import Thread
from wheel import Pad, slots, read_pad, combine, clock, loss_label
import math
import time

# XInput masks to DS4 report flags. The low nibble is the DS4 hat.
BUTTONS=((0x1000,0x20),(0x2000,0x40),(0x4000,0x10),(0x8000,0x80),
         (0x100,0x100),(0x200,0x200),(0x10,0x2000),(0x20,0x1000),
         (0x40,0x4000),(0x80,0x8000))
HAT={1:0,9:1,8:2,10:3,2:4,6:5,4:6,5:7}

def axis(value):
    return max(0,min(255,round(127.5+value*127.5/32767)))

def send_ds4(device,p):
    r=device.report
    r.bThumbLX=axis(p.lx)
    r.bThumbLY=axis(-p.ly)
    r.bThumbRX=axis(p.rx)
    r.bThumbRY=axis(-p.ry)
    r.bTriggerL=p.lt
    r.bTriggerR=p.rt
    flags=HAT.get(p.buttons&15,8)
    for mask,flag in BUTTONS:
        if p.buttons&mask:
            flags|=flag
    if p.lt>30:
        flags|=0x400
    if p.rt>30:
        flags|=0x800
    r.wButtons=flags
    r.bSpecial=0
    device.update()

class DS4Bridge:
    virtual='DS4'
    def __init__(self,slot):
        self.slot=slot
        self.before=slots()
        if slot not in self.before:
            raise RuntimeError('Select the physical Xbox pad that responds to LT/RT.')
        import vgamepad as vg
        from vgamepad.win import vigem_client
        self.client=vigem_client
        self.device=vg.VDS4Gamepad()
        self.status='Connecting DS4'
        self.observed=None
        self.sample=(0,-math.inf,False)
        self.running=True
        Thread(target=self.loop,daemon=True).start()

    def loop(self):
        check=0
        try:
            while self.running:
                now=clock()
                if now>=check:
                    # A native DS4 must not add an XInput slot. Reject remappers.
                    if slots()!=self.before:
                        raise RuntimeError('Xbox slots changed. Stop remappers and reconnect.')
                    if not self.client.vigem_target_is_attached(self.device._devicep):
                        raise RuntimeError('Virtual DS4 disconnected')
                    check=now+.1
                source=read_pad(self.slot)
                if source is None:
                    raise RuntimeError('Physical Xbox disconnected')
                x,t,hold=self.sample
                age=clock()-t
                report=combine(source,x,age,hold)
                if not self.running:
                    break
                send_ds4(self.device,report)
                self.observed=(clock(),report.lx,None)
                self.status=f'Xbox {self.slot} -> DS4 / Camera LX   '+loss_label(age,hold)
                time.sleep(.004)
        except Exception as exc:
            self.status=str(exc)
        finally:
            try:
                send_ds4(self.device,Pad())
            finally:
                self.device=None
                self.running=False
