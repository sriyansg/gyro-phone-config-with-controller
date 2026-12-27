"""Numeric steering diagnostics. No camera, filesystem or controller access."""
from datetime import datetime
from queue import Queue, Full
from threading import Thread
import math

def console_writer(queue):
    while True:
        try:
            print(queue.get(),flush=True)
        except (OSError,ValueError,AttributeError):
            return

def ms(seconds):
    return str(round(1000*max(0,seconds))) if math.isfinite(seconds) else '-'

class LiveLog:
    def __init__(self,sink=None):
        self.enabled=False
        self.sink=sink
        self.reset()

    def reset(self):
        self.last_print=-math.inf
        self.frame_time=-math.inf
        self.visibility='WAIT'
        self.angle=None
        self.proc=0
        self.clear_window()

    def clear_window(self):
        self.angles=[]
        self.misses=self.rejects=0

    def emit(self,text):
        stamp=datetime.now().strftime('%H:%M:%S.%f')[:-3]
        self.sink(f'{stamp} {text}')

    def toggle(self,on,config):
        if self.sink is None:
            # Never let a paused or slow terminal stall the camera or output.
            queue=Queue(maxsize=6)
            Thread(target=console_writer,args=(queue,),daemon=True).start()
            def offer(line):
                try:
                    queue.put_nowait(line)
                except Full:
                    pass
            self.sink=offer
        self.enabled=on
        self.reset()
        if on:
            self.emit('Apex live ON | degrees, milliseconds, signed LX units | '+str(config))
            self.emit('ID=top/shortest px | span=raw min:max | miss/rej=counts per interval | cam=before loss | LX=after loss | sent/win=last report/XInput')
        else:
            self.emit('Apex live OFF')

    def frame(self,t,angle,accepted,size,short,proc):
        if not self.enabled:
            return
        self.frame_time=t
        self.angle=angle
        self.proc=proc
        self.visibility=f'{size}/{short}' if size else 'MISS'
        if not size:
            self.misses+=1
        elif not accepted:
            self.visibility+=':REJ'
            self.rejects+=1
        elif angle is not None:
            self.angles.append(angle)

    def tick(self,now,mode,tracker,fps,state,lx,bridge):
        if not self.enabled or now-self.last_print<.1:
            return
        self.last_print=now
        raw='-' if self.angle is None else f'{self.angle:+.1f}'
        span=f'{min(self.angles):+.1f}:{max(self.angles):+.1f}' if self.angles else '-'
        output='pad=OFF'
        if bridge is not None:
            if not bridge.running:
                output='pad=STOPPED '+bridge.status
            else:
                report=bridge.observed
                output=f'pad={bridge.slot}->{bridge.virtual}'
                if report is None:
                    output+=' waiting'
                else:
                    when,sent,actual=report
                    if actual is None:
                        output+=f' sent={sent:+d} win=n/a sendAge={ms(now-when)}'
                    else:
                        output+=f' sent={sent:+d} win={actual:+d} pollAge={ms(now-when)}'
        self.emit(f'{mode} {state} age={ms(now-tracker.last)} ID={self.visibility} '
                  f'raw={raw} filt={tracker.angle:+.1f} span={span} miss/rej={self.misses}/{self.rejects} '
                  f'\n             cam={tracker.x:+.1%} LX={lx:+d} {output} '
                  f'fps={fps:.0f} proc={ms(self.proc)} frameAge={ms(now-self.frame_time)}')
        self.clear_window()
