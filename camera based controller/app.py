from speed import Speed
from ds4_output import DS4Bridge
from pipeline import Pipeline
from live_log import LiveLog
from dropout import Recorder
from reference import CenterReference
from wheel import *
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
from pathlib import Path
import json,sys

# Limit OpenCV worker contention within this process only.
cv.setNumThreads(2)

file = Path(__file__).with_name('settings.json')
bg,panel,ink,accent = '#10161e','#1c2734','#eff5ff','#63efc4'
root = tk.Tk()
root.title('Apex   /   Camera steering')
root.configure(bg=bg,padx=18,pady=15)
root.option_add('*Font','{Segoe UI} 10')
settings = dict(range=60,dead=2,smooth=32,invert=0,camera=0,slot=0,ds4=1,srp=1)
try:
    saved = json.loads(file.read_text())
    settings.update({k:int(saved.get(k,default)) for k,default in settings.items()})
except Exception:
    pass
v = {k:tk.IntVar(value=n) for k,n in settings.items()}
def row(parent):
    f = tk.Frame(parent,bg=bg)
    f.pack(fill='x',pady=4)
    return f
def label(parent,text='',size=10,color=ink):
    w = tk.Label(parent,text=text,bg=bg,fg=color,font=('Segoe UI',size),anchor='w')
    w.pack(fill='x')
    return w
def button(parent,name,cmd,hot=False):
    w = tk.Button(parent,text=name,command=cmd,relief='flat',bg=accent if hot else panel,
        fg=bg if hot else ink,padx=10,pady=5,cursor='hand2')
    w.pack(side='left',expand=True,fill='x',padx=2)
    return w

left = tk.Frame(root,bg=bg)
left.pack(side='left',anchor='n')
right = tk.Frame(root,bg=bg,width=260,height=560)
right.pack(side='left',anchor='n',padx=(18,0))
right.pack_propagate(False)
label(left,'APEX    /    Camera steering',17,accent)
preview = tk.Canvas(left,width=640,height=360,bg='#090d12',highlightthickness=0)
preview.pack(pady=8)
pic = preview.create_image(320,180)
meter = tk.Canvas(left,width=640,height=14,bg=panel,highlightthickness=0)
meter.pack()
meter.create_line(320,0,320,14,fill=ink)
bar = meter.create_rectangle(320,2,320,12,fill=accent,width=0)
tracking = label(left,'',13)
stats = label(left)
raw=label(left)
out = label(left,'Preview only',12,accent)
cam = bridge = recorder = pipeline = None
hold=tk.BooleanVar(value=False)
log=LiveLog()
log_on=tk.BooleanVar(value=False)
def toggle_log():
    log.toggle(log_on.get(),config())
log_button=tk.Checkbutton(left,text='Live console log (text only)',variable=log_on,command=toggle_log,
    bg=bg,fg=ink,selectcolor=panel,activebackground=panel,activeforeground=ink)
log_button.pack(anchor='w')
profile=tk.Checkbutton(left,text='SRP highway profile',variable=v['srp'],bg=bg,fg=ink,selectcolor=panel,
    activebackground=panel,activeforeground=ink)
profile.pack(anchor='w')
root.bind('<F8>',lambda e:log_button.invoke())
speed=Speed()
tuning=label(left,'',10,accent)
def config():
    return dict(hold=hold.get(),**{k:n.get() for k,n in v.items()})
def capture():
    global recorder
    if recorder and not recorder.done:
        recorder.finish()
        return
    if bridge or not cam or not centered or tracker.pose is None or clock()-tracker.last>.15:
        messagebox.showinfo('Dropout capture','Use preview only. Center first, then click while tracking at center.')
        return
    if abs(tracker.angle)>12:
        messagebox.showinfo('Dropout capture','Return to center before arming the crop.')
        return
    recorder=Recorder(last_gray,last_p,tracker.center,config())
    recorder.ref_patch=vision.reference.ref.copy()
def change_hold():
    if bridge:
        x,t,_=bridge.sample
        bridge.sample=(x,t,False)
        if hold.get():
            hold.set(False)
            messagebox.showinfo('Steering hold','Stop output before enabling hold.')

tracker = Tracker()
vision = LiveDetector()
stamp = start = clock()
fps = 0
centered = False
def stop():
    global bridge
    if pipeline:
        pipeline.output=None
    if bridge:
        bridge.running = False
        bridge = None
    if recorder and not recorder.done:
        recorder.finish()
    out.config(text='Preview only')
def source(live):
    global cam,tracker,centered,start,stamp,vision,fps,pipeline
    vision = LiveDetector()
    fps=0
    log.reset()
    stop()
    if cam:
        cam.active = False
    cam = Camera(v['camera'].get()) if live else None
    tracker = Tracker()
    pipeline=Pipeline(cam,config()) if cam else None
    centered = not live
    start = stamp = clock()
    preview.itemconfig(pic,image='')
    stats.config(text='')
def calibrate(full=False):
    global centered,tracker
    if tracker.pose is None or clock()-tracker.last>.2:
        messagebox.showinfo('Calibration','Keep the whole marker visible.')
    elif full:
        if centered and 10<=abs(tracker.angle)<=140:
            v['range'].set(round(abs(tracker.angle)))
        else:
            messagebox.showinfo('Range','Center first, then hold a turn of 10 to 140 degrees.')
    else:
        if recorder and not recorder.done:
            recorder.finish()
        j = tracker.pose
        tracker = Tracker()
        tracker.center = j
        if cam:
            vision.reference=CenterReference(last_gray,last_p)
            pipeline.center(j,vision.reference)
        centered = True
def arm():
    global bridge
    if recorder and not recorder.done:
        messagebox.showinfo('Output','Finish the preview recording first.')
        return
    if bridge and bridge.running:
        return
    if not cam or not centered or clock()-tracker.last>.15:
        messagebox.showinfo('Output','Start Camera, show marker and press Center first.')
        return
    try:
        bridge = (DS4Bridge if v['ds4'].get() else Bridge)(v['slot'].get())
        pipeline.output=bridge
    except Exception as e:
        messagebox.showerror('Controller output',str(e))
label(right,'SOURCE',10,accent)
f = row(right)
tk.Label(f,text='Camera',bg=bg,fg=ink).pack(side='left',padx=5)
tk.Spinbox(f,from_=0,to=9,width=3,state='readonly',textvariable=v['camera']).pack(side='left')
tk.Label(f,text='Pad',bg=bg,fg=ink).pack(side='left',padx=5)
tk.Spinbox(f,from_=0,to=3,width=3,state='readonly',textvariable=v['slot']).pack(side='left')
v['slot'].trace_add('write',lambda *_:stop())
f = row(right)
button(f,'Demo',lambda:source(False))
button(f,'Start camera',lambda:source(True),True)
label(right,'CALIBRATION',10,accent)
f = row(right)
button(f,'Center  [C]',calibrate)
button(f,'Set full turn',lambda:calibrate(True))
scales={}
for k,name,lo,hi in [('range','Full lock per side (°)',10,140),('dead','Center deadzone (°)',0,9),('smooth','Smoothing (ms)',0,150)]:
    scales[k]=tk.Scale(right,label=name,from_=lo,to=hi,variable=v[k],orient='horizontal',bg=bg,fg=ink,
             troughcolor=panel,activebackground=accent,highlightthickness=0,bd=0)
    scales[k].pack(fill='x')
tk.Checkbutton(right,text='Invert steering',variable=v['invert'],bg=bg,fg=ink,selectcolor=panel,
               activebackground=panel,activeforeground=ink).pack(anchor='w')
f = row(right)
for name,value in [('DS4',1),('Xbox 360',0)]:
    tk.Radiobutton(f,text=name,variable=v['ds4'],value=value,bg=bg,fg=ink,selectcolor=panel,
        activebackground=panel,activeforeground=ink).pack(side='left',expand=True)
v['ds4'].trace_add('write',lambda *_:stop())
f=row(right)
button(f,'Enable output',arm,True)
button(f,'Stop  [Esc]',stop)
tk.Checkbutton(right,text='Hold LX on loss (0.5 s)',variable=hold,command=change_hold,
    bg=bg,fg=ink,selectcolor=panel,activebackground=panel,activeforeground=ink).pack(anchor='w')
label(right,'Then fade by 0.66 s. Movement unseen.',9)
record_button=button(row(right),'Record dropout (local crops)',capture)
record_info=label(right,'Recorder: off',9,accent)
def profile_changed(*args):
    active=v['srp'].get()
    scales['smooth'].config(state='disabled' if active else 'normal',label='Auto smoothing (slider inactive)' if active else 'Smoothing (ms)')
    scales['dead'].config(label='Deadzone (SRP minimum 0.5 deg)' if active else 'Center deadzone (deg)')
v['srp'].trace_add('write',profile_changed)
profile_changed()
root.update_idletasks()
right.configure(height=max(560,sum(w.winfo_reqheight()+8 for w in right.winfo_children())))
root.bind('<Escape>',lambda e:stop())
root.bind('c',lambda e:calibrate())
def tick():
    global stamp,fps,tracker,last_gray,last_p
    now=clock()
    visible=bool(root.winfo_viewable())
    fresh=False
    if cam:
        pipeline.settings=dict(config(),speed=speed.read() if v['srp'].get() else None)
        result=pipeline.latest
        if result and result[0] is pipeline.engine and result[1]>stamp:
            _,stamp,img,last_gray,last_p,tracker,fps,proc,size,short=result
            fresh=True
            if recorder and not recorder.done:
                recorder.add(last_gray,stamp,tracker.pose is not None,tracker.angle,proc*1000)
        while pipeline.metrics:
            log.frame(*pipeline.metrics.popleft())
    elif visible:
        img=demo(65*math.sin((now-start)*1.2))
        j,last_p=detect(img)
        if tracker.center is None:
            tracker.center=detect(demo(0))[0]
        tracker.feed(j,now,config())
        fps=1/max(.001,now-stamp) if stamp!=start else 0
        stamp=now
        proc=clock()-stamp
        size=short=0
        if last_p is not None:
            lengths=np.linalg.norm(last_p-np.roll(last_p,-1,axis=0),axis=1)
            size,short=round(lengths[0]),round(min(lengths))
        log.frame(stamp,roll(tracker.center,j) if j is not None else None,tracker.pose is not None,size,short,proc)
        fresh=True
    if fresh and visible:
        h,w=img.shape[:2]
        scale=min(640/w,360/h)
        small=cv.resize(img,(int(w*scale),int(h*scale)))
        rgb=cv.cvtColor(small,cv.COLOR_BGR2RGB if small.ndim==3 else cv.COLOR_GRAY2RGB)
        marker_info='Searching for ID 0'
        if last_p is not None:
            marker_info=f'ID 0 {size}/{short}px'
            pts=np.int32(last_p*scale)
            cv.polylines(rgb,[pts],True,(99,239,196),2)
            cv.circle(rgb,tuple(pts[0]),4,(255,185,50),-1)
        preview.photo=ImageTk.PhotoImage(Image.fromarray(rgb))
        preview.itemconfig(pic,image=preview.photo)
        source_rate=f'Camera {cam.fps:.0f}  /  ' if cam else ''
        stats.config(text=f'{w} x {h}   {source_rate}Tracking {fps:.0f} fps    {marker_info}    Capture to pose {proc*1000:.0f} ms')
    if recorder:
        record_info.config(text='Recorder: '+recorder.status)
        record_button.config(text='Record dropout (local crops)' if recorder.done else 'Save clip now')
    sample_time=clock()
    age = sample_time-tracker.last
    lx = steering(tracker.x,age,hold.get()).lx
    x = lx/32767
    if log.enabled:
        mode='DEMO' if not cam else 'CAM' if centered else 'UNCENTERED'
        if cam and cam.error:
            mode='CAM_ERROR'
        if cam:
            mode+=f' {"VISIBLE" if visible else "MIN"} camFPS={cam.fps:.1f}'
        log.tick(sample_time,mode,tracker,fps,loss_label(age,hold.get()),lx,bridge)
    if v['srp'].get():
        kmh=pipeline.settings.get('speed') if cam else None
        source_text=f'{kmh:.0f} km/h' if kmh is not None else 'No live speed / highway fallback'
        tuning.config(text=f"SRP   |   {source_text}   |   Filter {tracker.tau:.0f} ms   |   Gamma 1.30   |   Deadzone {max(.5,v['dead'].get()):g} deg")
    else:
        tuning.config(text='Standard steering   |   Fixed smoothing and linear response')
    meter.coords(bar,320,2,320+319*x,12)
    state=loss_label(age,hold.get())
    if not cam:
        state='DEMO'
    elif cam.error or pipeline.error:
        state='LOST / '+(cam.error or pipeline.error)
    elif not centered and age<.08:
        state='Hold straight and press C'
    tracking.config(fg='#ffad71' if state.startswith('LOST') else ink)
    tracking.config(text=f'{state}     {tracker.angle:+.1f}°     LX {x:+.0%}')
    pad=read_pad(v['slot'].get())
    raw.config(text=f'Physical pad   LT {pad.lt}   RT {pad.rt}   Buttons {pad.buttons:04X}   LY {pad.ly}   R {pad.rx}, {pad.ry}' if pad else 'Selected physical pad slot is empty')
    if bridge:
        out.config(text=bridge.status)
    root.after((16 if visible else 36) if cam else 26,tick)
def close():
    stop()
    if cam:
        cam.active = False
    if '--smoke' not in sys.argv:
        file.write_text(json.dumps({k:n.get() for k,n in v.items()}))
    root.after(120,root.destroy)
root.protocol('WM_DELETE_WINDOW',close)
source(False)
tick()
if '--smoke' in sys.argv:
    def check():
        print(tracking['text'],stats['text'],right.winfo_reqheight(),right.winfo_children()[-1].winfo_y())
        close()
    if '--log-test' in sys.argv:
        log_button.invoke()
        root.after(950,log_button.invoke)
    root.after(1200,check)
root.mainloop()




