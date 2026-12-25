"""Native notification-area icon, using the Tk thread's Windows message loop."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path


ICON_PATH=Path(__file__).with_name('editor-ia.ico')
CALLBACK_MESSAGE=0x8001
WINDOW_PROC=C.WINFUNCTYPE(C.c_ssize_t,W.HWND,W.UINT,W.WPARAM,W.LPARAM)


class WindowClass(C.Structure):
    _fields_=[('style',W.UINT),('proc',WINDOW_PROC),('class_extra',C.c_int),('window_extra',C.c_int),
              ('instance',W.HINSTANCE),('icon',W.HICON),('cursor',W.HANDLE),('background',W.HBRUSH),
              ('menu',W.LPCWSTR),('name',W.LPCWSTR)]


class Guid(C.Structure):
    _fields_=[('data1',W.DWORD),('data2',W.WORD),('data3',W.WORD),('data4',W.BYTE*8)]


class NotifyIconData(C.Structure):
    _fields_=[('size',W.DWORD),('window',W.HWND),('id',W.UINT),('flags',W.UINT),('message',W.UINT),
              ('icon',W.HICON),('tip',W.WCHAR*128),('state',W.DWORD),('state_mask',W.DWORD),
              ('info',W.WCHAR*256),('version',W.UINT),('title',W.WCHAR*64),('info_flags',W.DWORD),
              ('guid',Guid),('balloon_icon',W.HICON)]


user32=C.WinDLL('user32',use_last_error=True)
shell32=C.WinDLL('shell32',use_last_error=True)
kernel32=C.WinDLL('kernel32',use_last_error=True)


def native(library,name,result,*arguments):
    function=getattr(library,name)
    function.restype=result
    function.argtypes=arguments
    return function


class TrayIcon:
    def __init__(self):
        self.action=None
        self.name=f'TomoterosEditorTray{os.getpid()}'
        self.instance=native(kernel32,'GetModuleHandleW',W.HMODULE,W.LPCWSTR)(None)
        self.callback=WINDOW_PROC(self.window_message)
        self.taskbar_created=native(user32,'RegisterWindowMessageW',W.UINT,W.LPCWSTR)('TaskbarCreated')
        self.default_proc=native(user32,'DefWindowProcW',C.c_ssize_t,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
        self.notify=native(shell32,'Shell_NotifyIconW',W.BOOL,W.DWORD,C.POINTER(NotifyIconData))
        self.icon=native(user32,'LoadImageW',W.HANDLE,W.HINSTANCE,W.LPCWSTR,W.UINT,C.c_int,C.c_int,W.UINT)(
            None,str(ICON_PATH),1,0,0,0x50)
        self.registered=False
        self.window=None
        self.visible=False
        self.data=NotifyIconData(size=C.sizeof(NotifyIconData),id=1,flags=0x87,
                                 message=CALLBACK_MESSAGE,icon=self.icon,tip='Editor IA',version=4)
        try:
            self.registered=bool(native(user32,'RegisterClassW',W.ATOM,C.POINTER(WindowClass))(
                C.byref(WindowClass(proc=self.callback,instance=self.instance,name=self.name))))
            if not self.registered or not self.icon:
                raise C.WinError(C.get_last_error())
            self.window=native(user32,'CreateWindowExW',W.HWND,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,
                               C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,W.LPVOID)(
                0,self.name,self.name,0,0,0,0,0,None,None,self.instance,None)
            if not self.window:
                raise C.WinError(C.get_last_error())
            self.data.window=self.window
            self.add()
        except OSError:
            self.close()
            raise

    def add(self):
        self.visible=bool(self.notify(0,C.byref(self.data)))
        if self.visible:
            self.notify(4,C.byref(self.data))

    def update(self,text):
        tip=text[:127]
        if tip!=self.data.tip:
            self.data.tip=tip
            if self.visible:
                self.notify(1,C.byref(self.data))

    def take_action(self):
        action=self.action
        self.action=None
        return action

    def window_message(self,window,message,wparam,lparam):
        if message==self.taskbar_created:
            self.add()
            return 0
        if message==CALLBACK_MESSAGE:
            event=lparam & 0xffff
            if event in (0x0203,0x0400,0x0401):
                self.action='show'
            elif event==0x007b:
                self.action='menu'
            return 0
        return self.default_proc(window,message,wparam,lparam)

    def menu(self):
        window=self.window
        menu=native(user32,'CreatePopupMenu',W.HMENU)()
        if not menu:
            return
        try:
            append=native(user32,'AppendMenuW',W.BOOL,W.HMENU,W.UINT,C.c_size_t,W.LPCWSTR)
            append(menu,1,0,self.data.tip.replace('\n','  ').replace('&','&&'))
            append(menu,0x0800,0,None)
            append(menu,0,1,'Abrir Editor IA')
            append(menu,0,2,'Sair do Editor IA')
            point=W.POINT()
            native(user32,'GetCursorPos',W.BOOL,C.POINTER(W.POINT))(C.byref(point))
            native(user32,'SetForegroundWindow',W.BOOL,W.HWND)(window)
            selected=native(user32,'TrackPopupMenu',W.BOOL,W.HMENU,W.UINT,C.c_int,C.c_int,C.c_int,W.HWND,W.LPVOID)(
                menu,0x0102,point.x,point.y,0,window,None)
            native(user32,'PostMessageW',W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)(window,0,0,0)
            return {1:'show',2:'quit'}.get(selected)
        finally:
            native(user32,'DestroyMenu',W.BOOL,W.HMENU)(menu)

    def close(self):
        if self.visible:
            self.notify(2,C.byref(self.data))
            self.visible=False
        if self.window:
            native(user32,'DestroyWindow',W.BOOL,W.HWND)(self.window)
            self.window=None
        if self.registered:
            native(user32,'UnregisterClassW',W.BOOL,W.LPCWSTR,W.HINSTANCE)(self.name,self.instance)
            self.registered=False
        if self.icon:
            native(user32,'DestroyIcon',W.BOOL,W.HICON)(self.icon)
            self.icon=None
