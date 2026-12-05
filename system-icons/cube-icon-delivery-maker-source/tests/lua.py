#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
import json,shlex,struct,unittest
from pathlib import Path
from lupa import LuaRuntime
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/tests'
ICON=b'/data/cube/system-icons/icon'

class Delivery:
    def __init__(self,payload,script,old=None,short=None,fail_write=None,fail_publish=False,corrupt=False):
        self.files={b'/resource/pack.bin':payload};self.dirs={b'/',b'/resource',b'/data',b'/data/cube',b'/data/cube/system-icons',ICON}
        self.handles={};self.next=1;self.short=short;self.fail_write=fail_write;self.fail_publish=fail_publish;self.corrupt=corrupt;self.max_read=0;self.commands=[]
        self.lua=LuaRuntime(encoding=None,unpack_returned_tuples=True)
        g=self.lua.globals()
        for key,fn in {b'open':self.open,b'read':self.read,b'write':self.write,b'close':self.close,b'seek':self.seek,b'remove':self.remove,b'rename':self.rename,b'execute':self.execute}.items():g[b'py_'+key]=fn
        self.lua.execute(b'''
        observed={messages={}}
        io={open=function(path,mode)
          local id=py_open(path,mode);if not id then return nil,'open failed' end
          local f={}
          function f:read(n)return py_read(id,n)end
          function f:write(s)if py_write(id,s)then return self end return nil,'full' end
          function f:close()return py_close(id)end
          function f:seek(mode,n)return py_seek(id,mode,n or 0)end
          return f
        end}
        os={remove=py_remove,rename=py_rename,execute=py_execute}
        local function node(parent,props)
          local n={props=props}
          function n:set(p)if p.text then table.insert(observed.messages,p.text)end end
          function n:clear_flag(_)end
          function n:add_flag(_)end
          function n:onClicked(cb)observed.click=cb end
          return n
        end
        local lvgl={Object=node,Label=node,OPA=function(x)return x end,Font=function(...)return 0 end,
          HOR_RES=function()return 336 end,VER_RES=function()return 480 end,
          FLAG={SCROLLABLE=1,CLICKABLE=2,EVENT_BUBBLE=4},ALIGN={CENTER=0}}
        lvgl.Timer=function(o)
          o.paused=true
          function o:pause()self.paused=true end
          function o:resume()self.paused=false end
          function o:ready()end
          observed.timer=o;return o
        end
        require=function(name)assert(name=='lvgl');return lvgl end
        SCRIPT_PATH='/resource/'
        ''')
        # Names are extracted from the fixed generated script without changing it.
        info=self.lua.execute(script+b'\nreturn {name=PACK_NAME,final=FINAL,stage=STAGE,backup=BACKUP}')
        self.final,self.stage,self.backup=info[b'final'],info[b'stage'],info[b'backup']
        if old:
            self.dirs.add(self.final)
            for file,data in old.items():self.files[self.final+b'/'+file]=data
    def open(self,path,mode):
        if mode==b'rb' and path not in self.files:return None
        if mode==b'wb':
            if path.rsplit(b'/',1)[0] not in self.dirs:return None
            self.files[path]=b''
        handle=self.next;self.next+=1;self.handles[handle]=[path,mode,0];return handle
    def read(self,handle,n):
        assert isinstance(n,int) and 0<=n<=65536
        self.max_read=max(self.max_read,n);name,mode,at=self.handles[handle]
        if self.short:n=min(n,self.short)
        data=self.files[name][at:at+n];self.handles[handle][2]+=len(data)
        if self.corrupt and name.startswith(self.stage+b'/') and data and at==0:data=bytes([data[0]^1])+data[1:]
        return data or None
    def write(self,handle,data):
        path,mode,at=self.handles[handle]
        if self.fail_write and self.fail_write in path:return False
        old=self.files[path];self.files[path]=old[:at]+data+old[at+len(data):];self.handles[handle][2]+=len(data);return True
    def close(self,handle):self.handles.pop(handle,None);return True
    def seek(self,handle,mode,n):
        name,_,at=self.handles[handle];target=n+(len(self.files[name]) if mode==b'end' else at if mode==b'cur' else 0)
        if target<0:return None
        self.handles[handle][2]=target;return target
    def remove(self,name):
        if name in self.files:del self.files[name];return True
        return False
    def rename(self,a,b):
        exists=a in self.files or a in self.dirs
        if a==b:return exists
        if not exists or b in self.files or b in self.dirs:return False
        if self.fail_publish and a==self.stage and b==self.final:return False
        if a in self.files:self.files[b]=self.files.pop(a);return True
        for path in list(self.files):
            if path.startswith(a+b'/'):self.files[b+path[len(a):]]=self.files.pop(path)
        for path in list(self.dirs):
            if path==a or path.startswith(a+b'/'):self.dirs.remove(path);self.dirs.add(b+path[len(a):])
        return True
    def execute(self,command):
        words=shlex.split(command.decode());self.commands.append(words)
        assert len(words)==3 and words[:2] in [['mkdir','-p'],['rm','-rf']],words
        path=words[2].encode();assert path==ICON or path.startswith(ICON+b'/.incoming-') or path.startswith(ICON+b'/.previous-'),path
        if words[0]=='mkdir':
            parts=path.split(b'/')
            for i in range(2,len(parts)+1):self.dirs.add(b'/'.join(parts[:i]))
        else:
            self.files={p:d for p,d in self.files.items() if p!=path and not p.startswith(path+b'/')}
            self.dirs={p for p in self.dirs if p!=path and not p.startswith(path+b'/')}
        return True
    def run(self):
        observed=self.lua.globals().observed;observed.click()
        # Repeated clicks during a delivery must not start or wipe a second job.
        observed.click()
        for _ in range(20000):
            timer=observed.timer
            if timer is None or timer.paused:break
            timer.cb(timer)
        else:raise AssertionError('Lua did not terminate')
        return [observed.messages[i].decode() for i in range(1,len(observed.messages)+1)]

def cipk(entries):
    out=b'CIPK'+struct.pack('<I',len(entries))
    for name,data in entries:out+=struct.pack('<IB',len(data),len(name))+name+data
    return out

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.script=(WORK/'main.lua').read_bytes();cls.payload=(WORK/'pack.bin').read_bytes()
    def test_real_browser_generated_script_delivers_chinese_quoted_name(self):
        d=Delivery(self.payload,self.script);messages=d.run()
        self.assertTrue(any(x.startswith('已投递') for x in messages),messages)
        self.assertIn("晴日 'A' $()",d.final.decode());self.assertIn(d.final+b'/activities.bin',d.files)
        self.assertFalse(d.handles);self.assertLessEqual(d.max_read,65536)
        self.assertNotIn(d.stage,d.dirs)
    def test_short_reads_and_large_animation_use_bounded_buffers(self):
        entries=[(b'activities.bin',b'poster'),(b'activities_anim.bin',bytes(range(256))*3000)]
        d=Delivery(cipk(entries),self.script,short=257);messages=d.run()
        self.assertTrue(any(x.startswith('已投递') for x in messages));self.assertEqual(d.files[d.final+b'/activities_anim.bin'],entries[1][1]);self.assertFalse(d.handles)
    def test_same_name_replaces_the_directory_and_removes_stale_icons(self):
        d=Delivery(cipk([(b'alarm.bin',b'new')]),self.script,old={b'activities.bin':b'old',b'settings.bin':b'stale'})
        self.assertTrue(any(x.startswith('已投递') for x in d.run()))
        self.assertEqual(d.files[d.final+b'/alarm.bin'],b'new');self.assertNotIn(d.final+b'/settings.bin',d.files);self.assertNotIn(d.backup,d.dirs)
    def test_bad_payloads_leave_an_existing_pack_untouched(self):
        good=cipk([(b'alarm.bin',b'valid')]);duplicate=cipk([(b'alarm.bin',b'a'),(b'alarm.bin',b'b')])
        for payload in [b'BAD!'+good[4:],good[:-1],good+b'x',duplicate,cipk([(b'../outside.bin',b'x')])]:
            with self.subTest(payload=payload[:12]):
                d=Delivery(payload,self.script,old={b'old.bin':b'keep'});messages=d.run()
                self.assertFalse(any(x.startswith('已投递') for x in messages),messages)
                self.assertEqual(d.files[d.final+b'/old.bin'],b'keep');self.assertFalse(d.handles)
    def test_write_or_readback_failure_preserves_old_pack(self):
        for kwargs in [{'fail_write':b'alarm.bin'},{'corrupt':True}]:
            d=Delivery(cipk([(b'alarm.bin',b'new')]),self.script,old={b'old.bin':b'keep'},**kwargs)
            messages=d.run();self.assertFalse(any(x.startswith('已投递') for x in messages),messages)
            self.assertEqual(d.files[d.final+b'/old.bin'],b'keep');self.assertFalse(d.handles)
    def test_publish_failure_restores_the_old_directory_and_retry_works(self):
        d=Delivery(cipk([(b'alarm.bin',b'new')]),self.script,old={b'old.bin':b'keep'},fail_publish=True)
        messages=d.run();self.assertFalse(any(x.startswith('已投递') for x in messages))
        self.assertEqual(d.files[d.final+b'/old.bin'],b'keep');d.fail_publish=False
        self.assertTrue(any(x.startswith('已投递') for x in d.run()));self.assertEqual(d.files[d.final+b'/alarm.bin'],b'new')
    def test_interrupted_old_generation_is_recovered_before_retry(self):
        d=Delivery(cipk([(b'alarm.bin',b'new')]),self.script)
        d.dirs.add(d.backup);d.files[d.backup+b'/old.bin']=b'keep'
        d.fail_write=b'alarm.bin';messages=d.run()
        self.assertFalse(any(x.startswith('已投递') for x in messages));self.assertEqual(d.files[d.final+b'/old.bin'],b'keep')

if __name__=='__main__':unittest.main(verbosity=2)
