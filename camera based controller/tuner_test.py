import ctypes as c
l=c.CDLL(r'C:\Program Files\obs-studio\bin\64bit\lua51.dll')
l.luaL_newstate.restype=c.c_void_p
s=c.c_void_p(l.luaL_newstate())
l.luaL_openlibs(s)
l.lua_tolstring.restype=c.c_char_p
code=b"""
local noop=function()end
script={}
class=setmetatable({},{__call=function(_,n,ctor) local t={} return setmetatable(t,{__call=function(_,...)return setmetatable(ctor(...),{__index=t})end}) end})
stringify=setmetatable({parse=function(a)return a end},{__call=function(_,a)return a end})
local writes={}
local count=0
local ini={mapConfig=function(_,m)m.HEADER.INPUT_METHOD='WHEEL' m.STEER.SCALE=.3 m.STEER.LOCK=90 return m end,setAndSave=function(_,s,k,v) writes[k]=v end,get=function()return 450 end}
ac={getCar=function()return {steer=0}end,log=noop,store=noop,getFolder=function()return ''end,FolderID={},INIConfig={load=function()return ini end,carData=function()return ini end},reloadControlSettings=function()count=count+1 end}
setTimeout=function(f)f()end
vec2=noop
local press=''
ui=setmetatable({Icons={},ButtonFlags={},time=function()return 0 end,availableSpaceX=function()return 350 end,slider=function(_,v)return v,false end,button=function(k)return press==k end,checkbox=function(k)return press==k end},{__index=function()return noop end})
dofile('ApexSteering/ApexSteering.lua')
script.windowMain()
assert(count==0)
press='+1%' script.windowMain() assert(math.abs(writes.SCALE-.31)<.0001)
press='Invert' script.windowMain() assert(writes.SCALE<0)
press='Match Apex (106 degrees)' script.windowMain() assert(writes.LOCK==106)
press='Auto-adjust scale to car lock' script.windowMain() assert(math.abs(writes.SCALE+106/900)<.00001)
"""
if l.luaL_loadstring(s,code) or l.lua_pcall(s,0,0,0): raise Exception(l.lua_tolstring(s,-1,None))
print('PASS simulated CSP controls')
