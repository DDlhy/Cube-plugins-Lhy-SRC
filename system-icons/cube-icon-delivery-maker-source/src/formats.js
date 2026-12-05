/* SPDX-License-Identifier: AGPL-3.0-only */
(() => {
  'use strict';
  const encoder = new TextEncoder();
  const utf8 = value => encoder.encode(value);
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  const view = b => new DataView(b.buffer, b.byteOffset, b.byteLength);
  const concat = parts => { const out = new Uint8Array(parts.reduce((n,p)=>n+p.length,0)); let at=0; for(const p of parts){out.set(p,at);at+=p.length;} return out; };
  const ascii = b => String.fromCharCode(...b);
  const magic = (b,s) => b.length>=s.length && s.split('').every((c,i)=>b[i]===c.charCodeAt(0));
  const u32 = n => {const b=new Uint8Array(4);view(b).setUint32(0,n>>>0,true);return b;};
  function validName(name) {
    assert(typeof name==='string' && name.trim().length>0 && utf8(name).length<=63,'图标包名称需为 1–63 个 UTF-8 字节');
    assert(!name.startsWith('.') && !/[\x00-\x1f\x7f/\\:]/u.test(name) && !/[\uD800-\uDFFF]/u.test(name),'名称不能以点开头，或包含斜杠、反斜杠、冒号及控制字符');
    return name;
  }
  function clipUTF8(text,limit) {let out='';for(const c of text){if(utf8(out+c).length>limit)break;out+=c;}return out;}
  // SHA-256 fallback also works when a local HTML file has no Web Crypto.
  const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
  const rotr=(x,n)=>(x>>>n)|(x<<(32-n));
  function sha256Fallback(bytes) {
    const size=Math.ceil((bytes.length+9)/64)*64,padded=new Uint8Array(size),d=view(padded);padded.set(bytes);padded[bytes.length]=128;
    d.setUint32(size-8,Math.floor(bytes.length/0x20000000),false);d.setUint32(size-4,(bytes.length*8)>>>0,false);
    const h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64);
    for(let at=0;at<size;at+=64){
      for(let i=0;i<16;i++)w[i]=d.getUint32(at+i*4,false);
      for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];w[i]=(w[i-16]+(rotr(a,7)^rotr(a,18)^(a>>>3))+w[i-7]+(rotr(b,17)^rotr(b,19)^(b>>>10)))>>>0;}
      let [a,b,c,e0,e,f,g,h0]=h;
      for(let i=0;i<64;i++){const t1=(h0+(rotr(e,6)^rotr(e,11)^rotr(e,25))+((e&f)^(~e&g))+K[i]+w[i])>>>0,t2=((rotr(a,2)^rotr(a,13)^rotr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h0=g;g=f;f=e;e=(e0+t1)>>>0;e0=c;c=b;b=a;a=(t1+t2)>>>0;}
      [a,b,c,e0,e,f,g,h0].forEach((n,i)=>h[i]=(h[i]+n)>>>0);
    }
    const out=new Uint8Array(32);h.forEach((n,i)=>view(out).setUint32(i*4,n,false));return out;
  }
  async function sha256(bytes) {return globalThis.crypto?.subtle ? new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)) : sha256Fallback(bytes);}
  function validateStatic(bytes,animated=false) {
    assert(bytes.length>12 && bytes.length<=524288 && bytes[0]===0x19,'原生静态 BIN 格式或大小无效（上限 512 KiB）');
    const d=view(bytes),w=d.getUint16(4,true),h=d.getUint16(6,true),stride=d.getUint32(8,true),cf=bytes[1];
    assert(w>=1&&w<=512&&h>=1&&h<=512,'原生图片尺寸需在 1–512 像素范围内');
    assert(!animated||(w===96&&h===96),'动态图标的静态封面必须为 96×96');
    if([10,15,16].includes(cf)){const row=w*({10:1,15:3,16:4}[cf]);assert(stride>=row&&stride<=row+64&&bytes.length===12+(cf===10?1024:0)+stride*h,'原生图片像素长度或 stride 不匹配');}
    return {width:w,height:h,format:cf,stride};
  }
  function unpackBits(bytes,length=9216) {
    const out=new Uint8Array(length);let at=0,n=0;
    while(at<bytes.length){const tag=bytes[at++],count=(tag&127)+1;assert(n+count<=length,'动画解码越界');
      if(tag&128){assert(at<bytes.length,'动画压缩数据不完整');out.fill(bytes[at++],n,n+count);}
      else{assert(at+count<=bytes.length,'动画压缩数据不完整');out.set(bytes.subarray(at,at+count),n);at+=count;}n+=count;
    }assert(n===length,'动画帧像素数量不正确');return out;
  }
  function packBits(bytes) {
    const out=[];let at=0;
    while(at<bytes.length){let run=1;while(run<128&&at+run<bytes.length&&bytes[at+run]===bytes[at])run++;
      if(run>=3){out.push(128|(run-1),bytes[at]);at+=run;continue;}
      const start=at;at+=run;
      while(at<bytes.length&&at-start<128){if(at+2<bytes.length&&bytes[at]===bytes[at+1]&&bytes[at]===bytes[at+2])break;at++;}
      out.push(at-start-1);for(let i=start;i<at;i++)out.push(bytes[i]);
    }return new Uint8Array(out);
  }
  function validateAnimation(bytes) {
    assert(bytes.length>=1084&&bytes.length<=1048576&&magic(bytes,'DGF1'),'DGF1 动画格式无效或超过 1 MiB');
    const d=view(bytes),n=d.getUint16(8,true),table=d.getUint32(20,true),payload=d.getUint32(24,true);
    assert(d.getUint16(4,true)===96&&d.getUint16(6,true)===96&&d.getUint16(10,true)===0&&n>=1&&n<=256,'动画需为 96×96、1–256 帧');
    assert(table===1084&&payload===1084+n*12&&payload<=bytes.length,'动画帧表偏移错误');
    let end=payload,total=0;const records=[];
    for(let i=0;i<n;i++){const at=table+i*12,delay=d.getUint32(at,true),offset=d.getUint32(at+4,true),size=d.getUint32(at+8,true);
      assert(delay>=1&&delay<=60000&&offset===end&&size>=1&&size<=18432&&offset+size<=bytes.length,'动画帧时长或长度无效');
      unpackBits(bytes.subarray(offset,offset+size));records.push({delay,offset,size});total+=delay;end+=size;
    }assert(end===bytes.length&&total===d.getUint32(12,true),'动画总时长或尾部长度不匹配');
    return {frames:n,cycle:total,plays:d.getUint32(16,true),records};
  }
  function animationIndex(stems) {
    const out=new Uint8Array(20),d=view(out);out.set(utf8('CIA1'));[96,96,38,0].forEach((n,i)=>d.setUint16(4+i*2,n,true));
    let low=0,high=0;for(const stem of stems){const bit=MAKER_DATA.stems.indexOf(stem);assert(bit>=0,'系统 UI 素材不支持动画');if(bit<32)low|=1<<bit;else high|=1<<(bit-32);}
    d.setUint32(12,low>>>0,true);d.setUint32(16,high>>>0,true);return out;
  }
  function validateIndex(b) {assert(b.length===20&&magic(b,'CIA1'),'动画索引需为 20 字节 CIA1');const d=view(b);assert(d.getUint16(4,true)===96&&d.getUint16(6,true)===96&&d.getUint16(8,true)===38&&d.getUint16(10,true)===0&&(d.getUint32(16,true)>>>6)===0,'动画索引字段无效');}
  function cipk(entries) {
    assert(entries.length>=1&&entries.length<=256,'图标包最多包含 256 个文件，请减少素材数量');
    const parts=[utf8('CIPK'),u32(entries.length)],seen=new Set();
    for(const {name,data} of entries){assert(/^[A-Za-z0-9_]+\.bin$/.test(name)&&name.length<=64&&!seen.has(name),'文件名重复或不符合图标包规范：'+name);seen.add(name);
      assert(data.length>0&&data.length<=(name.endsWith('_anim.bin')?1048576:524288),'文件超过大小限制：'+name);
      parts.push(u32(data.length),new Uint8Array([name.length]),utf8(name),data);
    }const bytes=concat(parts);assert(bytes.length<=0xffffff,'图标包超过 16 MiB 容器上限，请减少素材');return bytes;
  }
  function nativeRGBA(pixels,w=96,h=96) {
    assert(pixels.length===w*h*4,'图片像素长度错误');const out=new Uint8Array(12+pixels.length),d=view(out);out.set([0x19,0x10,0,0]);d.setUint16(4,w,true);d.setUint16(6,h,true);d.setUint32(8,w*4,true);
    for(let i=0;i<pixels.length;i+=4){out[12+i]=pixels[i+2];out[13+i]=pixels[i+1];out[14+i]=pixels[i];out[15+i]=pixels[i+3];}return out;
  }
  async function makeAnimation(frames,delays,plays,source) {
    assert(frames.length>=1&&frames.length<=256&&frames.length===delays.length,'GIF 帧数需为 1–256');
    const {palette,indices}=quantize(frames),blocks=indices.map(packBits),payload=1084+12*frames.length;
    const header=new Uint8Array(60),d=view(header);header.set(utf8('DGF1'));[96,96,frames.length,0].forEach((n,i)=>d.setUint16(4+i*2,n,true));
    d.setUint32(12,delays.reduce((a,b)=>a+b,0),true);d.setUint32(16,plays,true);d.setUint32(20,1084,true);d.setUint32(24,payload,true);header.set(await sha256(source),28);
    const table=new Uint8Array(frames.length*12);let offset=payload;
    blocks.forEach((block,i)=>{const t=view(table);t.setUint32(i*12,delays[i],true);t.setUint32(i*12+4,offset,true);t.setUint32(i*12+8,block.length,true);offset+=block.length;});
    const result=concat([header,palette,table,...blocks]);validateAnimation(result);return result;
  }
  const colorKey=(r,g,b,a)=>a===0?0:1+(r>>3)+(g>>3)*32+(b>>3)*1024+(a>>4)*32768;
  function quantize(frames) {
    const histogram=new Map();
    for(const rgba of frames){for(let i=0;i<rgba.length;i+=4){let r=rgba[i],g=rgba[i+1],b=rgba[i+2],a=rgba[i+3];if(!a)r=g=b=0;const key=colorKey(r,g,b,a);let p=histogram.get(key);if(!p){p={key,count:0,sums:[0,0,0,0]};histogram.set(key,p);}p.count++;p.sums[0]+=r;p.sums[1]+=g;p.sums[2]+=b;p.sums[3]+=a;}}
    const points=[...histogram.values()].filter(p=>p.key!==0);points.forEach(p=>p.color=p.sums.map(x=>x/p.count));
    const describe=list=>{let n=0;const min=[255,255,255,255],max=[0,0,0,0];for(const p of list){n+=p.count;for(let c=0;c<4;c++){min[c]=Math.min(min[c],p.color[c]);max[c]=Math.max(max[c],p.color[c]);}}const ranges=max.map((x,i)=>x-min[i]),axis=ranges.indexOf(Math.max(...ranges));return {list,axis,score:ranges[axis]*Math.sqrt(n)};};
    const boxes=points.length?[describe(points)]:[];
    while(boxes.length<255){let at=-1,score=-1;for(let i=0;i<boxes.length;i++)if(boxes[i].list.length>1&&boxes[i].score>score){score=boxes[i].score;at=i;}if(at<0)break;
      const box=boxes.splice(at,1)[0],list=box.list.sort((a,b)=>a.color[box.axis]-b.color[box.axis]||a.key-b.key),total=list.reduce((n,p)=>n+p.count,0);let sum=0,split=1;
      for(let i=0;i<list.length-1;i++){sum+=list[i].count;split=i+1;if(sum>=total/2)break;}boxes.push(describe(list.slice(0,split)),describe(list.slice(split)));
    }
    const colors=boxes.map(box=>{const sums=[0,0,0,0];let n=0;for(const p of box.list){n+=p.count;p.sums.forEach((v,i)=>sums[i]+=v);}return {color:sums.map(v=>Math.round(v/n)),points:box.list};}).sort((a,b)=>{for(let i=0;i<4;i++)if(a.color[i]!==b.color[i])return a.color[i]-b.color[i];return 0;});
    const palette=new Uint8Array(1024),lookup=new Map([[0,0]]);colors.forEach(({color:[r,g,b,a],points},i)=>{const slot=i+1;palette.set([b,g,r,a],slot*4);for(const p of points)lookup.set(p.key,slot);});
    const indices=frames.map(rgba=>{const out=new Uint8Array(rgba.length/4);for(let i=0;i<out.length;i++){const at=i*4;out[i]=lookup.get(colorKey(rgba[at],rgba[at+1],rgba[at+2],rgba[at+3]));}return out;});return {palette,indices};
  }
  function xiaomiRLE(bytes) {
    const out=[];let at=0;
    while(at<bytes.length){let run=1;while(run<127&&at+run<bytes.length&&bytes[at+run]===bytes[at])run++;
      if(run>=3){out.push(run,bytes[at]);at+=run;continue;}
      const start=at;at+=run;while(at<bytes.length&&at-start<127){if(at+2<bytes.length&&bytes[at]===bytes[at+1]&&bytes[at]===bytes[at+2])break;at++;}
      out.push(128|(at-start));for(let i=start;i<at;i++)out.push(bytes[i]);
    }return new Uint8Array(out);
  }
  function previewBlock(rgba,w=336,h=480) {
    const {palette,indices}=quantize([rgba]),raw=concat([palette,indices[0]]),stream=concat([u32(0x5aa521e0),u32(raw.length*16+1),xiaomiRLE(raw)]),header=new Uint8Array(12),d=view(header);
    header.set([0x10,0x04,0,0]);d.setUint16(4,w,true);d.setUint16(6,h,true);d.setUint32(8,stream.length,true);return concat([header,stream]);
  }
  async function identifier(name) {const digest=await sha256(utf8('cube-system-icons-delivery/'+name));let n=0;for(let i=0;i<6;i++)n+=digest[i]*2**(8*i);return String(n%1000000000000).padStart(12,'0');}
  function p67(files,preview,name,id) {
    assert(/^\d{12}$/.test(id),'表盘 ID 必须为 12 位十进制数字');assert(files.length===2&&files[0].name==='main.lua'&&files[1].name==='pack.bin','表盘资源顺序错误');
    const title=utf8('图标投递·'+clipUTF8(name,45));assert(title.length<=59,'表盘标题过长');
    const props=0x158+16*files.length,thumb=props+16;let cursor=thumb+preview.length;
    const blocks=files.map(file=>{const path=utf8('_lua/xiaomi-band-10-pro/'+file.name);assert(path.length<=255&&file.data.length<=0xffffff,'表盘资源超过长度限制');const block=concat([u32((file.data.length|(path.length<<24))>>>0),new Uint8Array(16),path,file.data]);const result={offset:cursor,block};cursor+=block.length;return result;});
    const out=new Uint8Array(cursor),d=view(out);d.setUint32(0,0x1234a55a,true);d.setUint32(4,0x00010000,true);d.setUint32(0x10,0x800,true);d.setUint32(0x14,0x10000,true);d.setUint16(0x1c,1,true);d.setUint32(0x20,thumb,true);out.set(utf8(id),0x28);out.set(title,0x68);out.set(title,0x100);
    const pairs=[[0x80000000,thumb],[1,0x148],[0,0x158],[0,0x158],[0,0x158],[0,0x158],[files.length,0x158],[0,props],[0,props],[0,props],[0,props]];
    pairs.forEach(([n,at],i)=>{d.setUint32(0xa8+i*8,n,true);d.setUint32(0xac+i*8,at,true);});
    const record=(at,index,type,offset,size)=>{d.setUint16(at,index,true);out[at+3]=type;d.setUint32(at+8,offset,true);d.setUint32(at+12,size,true);};
    record(0x148,0,0,props,16);blocks.forEach(({offset,block},i)=>{record(0x158+i*16,i,5,offset,block.length);out.set(block,offset);});record(props,0,5,0,0);out.set(preview,thumb);return out;
  }
  async function delivery(name,entries,preview) {validName(name);const id=await identifier(name),script=MAKER_DATA.lua.replace('"__PACK_NAME__"',()=>JSON.stringify(name)).replace('"__PACK_ID__"',()=>JSON.stringify(id));return {bytes:p67([{name:'main.lua',data:utf8(script)},{name:'pack.bin',data:cipk(entries)}],preview,name,id),id,script};}
  window.CubeFormats={assert,utf8,view,concat,magic,validName,sha256,sha256Fallback,validateStatic,validateAnimation,validateIndex,packBits,unpackBits,animationIndex,nativeRGBA,makeAnimation,quantize,previewBlock,identifier,p67,cipk,delivery};
})();
