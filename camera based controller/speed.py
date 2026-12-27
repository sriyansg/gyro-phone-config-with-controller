"""Read the existing Assetto Corsa physics page without creating a mapping."""
import ctypes as ct
import struct
import time

kernel=ct.WinDLL('kernel32')
kernel.OpenFileMappingW.argtypes=[ct.c_uint,ct.c_int,ct.c_wchar_p]
kernel.OpenFileMappingW.restype=ct.c_void_p
kernel.MapViewOfFile.argtypes=[ct.c_void_p,ct.c_uint,ct.c_uint,ct.c_uint,ct.c_size_t]
kernel.MapViewOfFile.restype=ct.c_void_p
kernel.UnmapViewOfFile.argtypes=[ct.c_void_p]
kernel.CloseHandle.argtypes=[ct.c_void_p]

class Speed:
    def __init__(self):
        self.next=0
        self.value=None
        self.packet=None
        self.changed=0

    def read(self):
        now=time.monotonic()
        if now<self.next:
            return self.value
        self.next=now+.1
        self.value=None
        handle=kernel.OpenFileMappingW(4,False,'acpmf_physics')
        if not handle:
            self.next=now+1
            return None
        try:
            view=kernel.MapViewOfFile(handle,4,0,0,32)
            if view:
                try:
                    packet,speed=struct.unpack('<i24xf',ct.string_at(view,32))
                    if packet!=self.packet:
                        self.packet,self.changed=packet,now
                    if now-self.changed<.6 and 0<=speed<=600:
                        self.value=speed
                finally:
                    kernel.UnmapViewOfFile(view)
        finally:
            kernel.CloseHandle(handle)
        return self.value
