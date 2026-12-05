#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
import argparse,base64,hashlib,importlib.util,io,json,struct,sys,zipfile,threading,functools
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def native(image):
    image=image.convert('RGBA');w,h=image.size
    return b'\x19\x10\0\0'+struct.pack('<HHI',w,h,w*4)+image.tobytes('raw','BGRA')

def main():
    p=argparse.ArgumentParser();p.add_argument('--cube-root',type=Path,required=True);p.add_argument('--chaos-root',type=Path,required=True);p.add_argument('--chromium',default='/usr/bin/chromium');a=p.parse_args()
    work=ROOT/'work/tests';work.mkdir(parents=True,exist_ok=True)
    fixtures=work/'fixtures';fixtures.mkdir(exist_ok=True)
    image=Image.new('RGBA',(32,32),(230,70,95,255));image.save(fixtures/'activities.png')
    (fixtures/'ctrl_setting.bin').write_bytes(native(Image.new('RGBA',(32,32),(130,80,210,255))))
    one=Image.new('RGBA',(24,24),(240,90,120,255));two=Image.new('RGBA',(24,24),(40,180,130,255))
    one.save(fixtures/'alarm.gif',save_all=True,append_images=[two],duration=[70,130],loop=2,disposal=[1,1])
    (fixtures/'custom.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><circle cx="32" cy="32" r="29" fill="#c4a5f4"/></svg>')
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT/'dist')))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    errors=[];requests=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=a.chromium)
        context=browser.new_context(accept_downloads=True,viewport={'width':1280,'height':1000},device_scale_factor=1)
        context.route('http://**',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort());context.route('https://**',lambda route:route.abort())
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http://','https://')) and not r.url.startswith(origin+'/') else None)
        page.goto(origin+'/cube-icon-delivery-maker.html');page.wait_for_function('Boolean(window.CubeIconMaker)')
        assert page.title()=='Cube 图标投递器制作'
        # Protocol vectors are independent of the producer's own readback.
        got=page.evaluate("Array.from(CubeFormats.sha256Fallback(CubeFormats.utf8('abc'))).map(x=>x.toString(16).padStart(2,'0')).join('')")
        assert got==hashlib.sha256(b'abc').hexdigest()
        assert page.evaluate("(()=>{for(const n of [1,2,3,127,128,129,256,9216]){const a=Uint8Array.from({length:n},(_,i)=>i%17);const b=CubeFormats.unpackBits(CubeFormats.packBits(a),n);if(a.some((x,i)=>x!==b[i]))return false;}return true;})()")
        assert page.evaluate("(()=>{for(const n of ['', '   ', '..', '../x', 'x/y', 'x\\\\y', 'x:y']){try{CubeFormats.validName(n);return false;}catch{}}return true;})()")
        # Template replacement must preserve JavaScript replacement metacharacters.
        for name in ["新包 $& $' $`", '晴日🌤️ "A"']:
            script=page.evaluate("async name=>(await CubeFormats.delivery(name,[{name:'alarm.bin',data:new Uint8Array([1])}],new Uint8Array([1]))).script",name)
            assert ('local PACK_NAME = '+json.dumps(name,ensure_ascii=False,separators=(',',':'))) in script
        # Independently compare GIF disposal 2/3 and transparency to Pillow's compositor.
        for disposal in [2,3]:
            palette=[0,0,0,240,30,60,30,220,110,40,100,240]+[0]*756
            gif_frames=[]
            for box,color in [((20,20,38,38),1),((56,20,74,38),2),((56,56,74,74),3)]:
                frame=Image.new('P',(96,96),0);frame.putpalette(palette);ImageDraw.Draw(frame).rectangle(box,fill=color);gif_frames.append(frame)
            path=fixtures/f'disposal-{disposal}.gif'
            gif_frames[0].save(path,save_all=True,append_images=gif_frames[1:],duration=[70,130,90],transparency=0,disposal=[1,disposal,1],optimize=False)
            encoded=page.evaluate("async b=>Array.from((await CubeMedia.gif(new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],'test.gif',{type:'image/gif'}))).animation)",base64.b64encode(path.read_bytes()).decode())
            animation=bytes(encoded)
            with Image.open(path) as expected:
                for i in range(3):
                    expected.seek(i);rgba=expected.convert('RGBA');_,start,size=struct.unpack_from('<III',animation,1084+i*12)
                    packed=animation[start:start+size];indices=bytearray();at=0
                    while at<len(packed):
                        tag=packed[at];at+=1;count=(tag&127)+1
                        if tag&128:indices.extend(bytes([packed[at]])*count);at+=1
                        else:indices.extend(packed[at:at+count]);at+=count
                    assert len(indices)==9216
                    for x,y in [(29,29),(65,29),(65,65),(29,65)]:
                        bgra=animation[60+indices[y*96+x]*4:64+indices[y*96+x]*4];actual=(bgra[2],bgra[1],bgra[0],bgra[3]);want=rgba.getpixel((x,y))
                        assert actual==want or actual[3]==want[3]==0,(disposal,i,(x,y),actual,want)
        page.locator('#pack-name').fill("晴日 'A' $()")
        page.locator('#files').set_input_files([str(fixtures/n) for n in ['activities.png','alarm.gif','ctrl_setting.bin','custom.svg']])
        page.wait_for_function("document.querySelectorAll('.asset-row').length===4 && !document.querySelector('#pack-name').disabled")
        assert page.locator('#export').is_disabled()
        page.get_by_label('custom.svg 对应图标').select_option('weather')
        assert page.locator('#export').is_enabled()
        page.screenshot(path=str(work/'desktop.png'),full_page=True)
        with page.expect_download(timeout=45000) as pending:page.locator('#export').click()
        downloaded=pending.value;downloaded.save_as(work/'delivery.bin')
        assert '晴日' in downloaded.suggested_filename
        assert page.locator('#result.visible').is_visible()
        assert not errors,errors
        # Parse using Cube's production reader and byte-compare against its writer.
        spec=importlib.util.spec_from_file_location('cube_installer',a.cube_root/'tools/installer.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        data=(work/'delivery.bin').read_bytes();resources=module.inspect(data)
        files=[(name.split('/')[-1],body) for name,body in resources.items()]
        preview_at=struct.unpack_from('<I',data,0x20)[0];preview_size=12+struct.unpack_from('<I',data,preview_at+8)[0];preview=data[preview_at:preview_at+preview_size]
        title=data[0x68:0xa4].split(b'\0',1)[0].decode();identifier=data[0x28:0x34]
        assert module.pack(files,preview,title,version=0x10000,watchface_id=identifier)==data
        (work/'main.lua').write_bytes(resources['_lua/xiaomi-band-10-pro/main.lua']);payload=resources['_lua/xiaomi-band-10-pro/pack.bin'];(work/'pack.bin').write_bytes(payload)
        sys.path.insert(0,str(a.chaos_root/'tools'));import build_icon_pack as reference
        entries=dict(reference.decode_cipk(payload));assert set(entries)=={'activities.bin','alarm.bin','ctrl_setting.bin','weather.bin','alarm_anim.bin','animations.bin'}
        for name in ['activities.bin','alarm.bin','weather.bin']:assert reference.validate_static(entries[name],name=='alarm.bin')==(96,96)
        assert entries['ctrl_setting.bin']==(fixtures/'ctrl_setting.bin').read_bytes()
        animation=entries['alarm_anim.bin'];meta=reference.validate_animation(animation)
        assert meta['frames']==2 and meta['cycle_ms']==200 and meta['plays']==3
        assert animation[28:60]==hashlib.sha256((fixtures/'alarm.gif').read_bytes()).digest()
        assert struct.unpack('<4s4HQ',entries['animations.bin'])==(b'CIA1',96,96,38,0,1<<2)
        # Independent preview decoder: checks producer RLE and transparent screen corners.
        assert preview[:4]==b'\x10\x04\0\0';assert struct.unpack_from('<HH',preview,4)==(336,480)
        stream=preview[12:];assert struct.unpack_from('<I',stream)[0]==0x5aa521e0
        expected=struct.unpack_from('<I',stream,4)[0]>>4;raw=bytearray();at=8
        while at<len(stream):
            control=stream[at];at+=1
            if control<128:raw.extend(bytes([stream[at]])*control);at+=1
            else:n=control&127;raw.extend(stream[at:at+n]);at+=n
        assert len(raw)==expected==1024+336*480
        first=raw[1024];assert raw[first*4+3]==0
        # Empty-name boundary, SVG external URL rejection and failed import messaging.
        page.locator('#pack-name').fill('');assert page.locator('#export').is_disabled()
        page.locator('#pack-name').fill('晴日图标')
        page.locator('#clear').click();page.locator('#demo').click()
        page.wait_for_function("document.querySelectorAll('.asset-row').length===4 && !document.querySelector('#pack-name').disabled")
        assert page.locator('#export').is_enabled()
        page.screenshot(path=str(work/'demo.png'),full_page=True)
        page.set_viewport_size({'width':375,'height':1000});page.screenshot(path=str(work/'mobile.png'),full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        page.set_viewport_size({'width':320,'height':1000});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        page.locator('#clear').click()
        page.locator('#files').set_input_files({'name':'bad.svg','mimeType':'image/svg+xml','buffer':b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/p.png"/></svg>'})
        page.wait_for_function("document.querySelectorAll('.asset-row').length===1 && !document.querySelector('#pack-name').disabled")
        assert page.locator('.file-meta.bad').count()==1 and page.locator('#export').is_disabled()
        assert not requests,requests
        assert not errors,errors
        browser.close()
    result={'browser':'Chromium; localhost; external network disabled; file:// blocked by managed browser policy','checks':['offline file import/export','PNG/SVG native conversion','GIF DGF1 timing/loops/source hash','GIF transparency and disposal 2/3 against Pillow','raw system UI BIN preservation','CIA1 fixed bit order','Cube production p67 byte identity','independent CIPK/DGF1 validators','preview RLE','Chinese/quoted pack name and replacement metacharacters','320/375/1280 responsive layouts','SVG external-reference rejection'],'device_validation':'not performed; actual device installation/display require target hardware'}
    (work/'browser-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print('PASS browser:',', '.join(result['checks']))
if __name__=='__main__':main()
