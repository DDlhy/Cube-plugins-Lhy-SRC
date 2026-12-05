/* SPDX-License-Identifier: AGPL-3.0-only */
(() => {
  'use strict';
  const F=CubeFormats;
  const canvas=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c;};
  const pause=()=>new Promise(resolve=>setTimeout(resolve,0));
  function checkAbort(signal){if(signal?.aborted)throw new DOMException('已取消','AbortError');}
  function sanitizeSVG(text) {
    F.assert(!/<!DOCTYPE|<!ENTITY/i.test(text),'SVG 请使用不含外部文档声明的独立文件');
    const doc=new DOMParser().parseFromString(text,'image/svg+xml');
    F.assert(!doc.querySelector('parsererror')&&doc.documentElement.localName==='svg','SVG 文件无法解析');
    for(const node of doc.querySelectorAll('*')){
      F.assert(!['script','foreignObject','iframe','object','embed'].includes(node.localName),'SVG 请移除脚本和嵌入网页');
      for(const a of node.attributes){
        F.assert(!/^on/i.test(a.name),'SVG 请移除事件脚本');
        if(/(?:^|:)href$/i.test(a.name))F.assert(a.value.startsWith('#')||/^data:image\/(?:png|jpeg|webp);base64,/i.test(a.value),'SVG 请移除外部图片和链接');
      }
    }
    F.assert(!/@import|url\(\s*["']?(?:https?:|\/\/|file:|javascript:)/i.test(text),'SVG 请移除外部样式资源');
    return new XMLSerializer().serializeToString(doc);
  }
  async function loadImage(file) {
    const svg=/\.svg$/i.test(file.name),blob=svg?new Blob([sanitizeSVG(await file.text())],{type:'image/svg+xml'}):file;
    const url=URL.createObjectURL(blob),image=new Image();
    try{image.src=url;await image.decode();F.assert(image.naturalWidth>0&&image.naturalHeight>0&&image.naturalWidth<=4096&&image.naturalHeight<=4096,'图片尺寸需在 4096×4096 以内');return {image,url};}
    catch(e){URL.revokeObjectURL(url);throw e;}
  }
  function roundedPixels(image,size=96) {
    const big=canvas(size*4,size*4),ctx=big.getContext('2d',{willReadFrequently:true}),center=size*2,radius=Math.floor(Math.round(size*100/112)/2)*4;
    ctx.beginPath();ctx.arc(center,center,radius,0,Math.PI*2);ctx.clip();ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
    const width=image.naturalWidth||image.width,height=image.naturalHeight||image.height,factor=Math.max(big.width/width,big.height/height);
    ctx.drawImage(image,(big.width-width*factor)/2,(big.height-height*factor)/2,width*factor,height*factor);
    const result=canvas(size,size),r=result.getContext('2d',{willReadFrequently:true});r.imageSmoothingQuality='high';r.drawImage(big,0,0,size,size);return r.getImageData(0,0,size,size).data;
  }
  function nativePreview(bytes) {
    if(F.magic(bytes,'DGF1')){
      const meta=F.validateAnimation(bytes),first=meta.records[0],indices=F.unpackBits(bytes.subarray(first.offset,first.offset+first.size)),rgba=new Uint8ClampedArray(9216*4);
      indices.forEach((index,i)=>{const p=60+index*4;rgba.set([bytes[p+2],bytes[p+1],bytes[p],bytes[p+3]],i*4);});return rgbaURL(rgba,96,96);
    }
    const {width:w,height:h,format:cf,stride}=F.validateStatic(bytes);
    if(![10,15,16].includes(cf))return null;
    const rgba=new Uint8ClampedArray(w*h*4),data=cf===10?1036:12;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const out=(y*w+x)*4,at=data+y*stride+x*(cf===16?4:cf===15?3:1);
      if(cf===10){const p=12+bytes[at]*4;rgba.set([bytes[p+2],bytes[p+1],bytes[p],bytes[p+3]],out);}
      else rgba.set([bytes[at+2],bytes[at+1],bytes[at],cf===16?bytes[at+3]:255],out);
    }return rgbaURL(rgba,w,h);
  }
  function rgbaURL(rgba,w,h){const c=canvas(w,h);c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(rgba),w,h),0,0);return c.toDataURL('image/png');}
  async function gif(file,signal,onProgress=()=>{}) {
    const bytes=new Uint8Array(await file.arrayBuffer());
    F.assert(F.magic(bytes,'GIF87a')||F.magic(bytes,'GIF89a'),'GIF 文件头无效');
    const parsed=GIFLib.parseGIF(bytes.buffer),{width,height,backgroundColorIndex:bg}=parsed.lsd;
    F.assert(width>=1&&height>=1&&width<=2048&&height<=2048,'GIF 尺寸需在 2048×2048 以内');
    const raw=[];let control=null,plays=1;
    for(const block of parsed.frames){
      if(block.gce)control=block.gce;
      if(block.application&&['NETSCAPE2.0','ANIMEXTS1.0'].includes(block.application.id)){
        const b=block.application.blocks;F.assert(b.length>=3&&b[0]===1,'GIF 循环次数记录不完整');const repeat=b[1]|b[2]<<8;plays=repeat===0?0:repeat+1;
      }
      if(block.image){raw.push({...block,gce:block.gce||control});control=null;}
    }
    F.assert(raw.length>=1&&raw.length<=256,'GIF 需包含 1–256 帧，文件不会被自动抽帧');
    const screen=canvas(width,height),ctx=screen.getContext('2d',{willReadFrequently:true}),patch=canvas(1,1),frames=[],delays=[];
    const firstTransparent=raw[0].gce?.extras.transparentColorGiven;
    const background=parsed.gct?.[bg]||[0,0,0];
    function clear(x,y,w,h,transparent){ctx.clearRect(x,y,w,h);if(!transparent){ctx.fillStyle=`rgb(${background.join(',')})`;ctx.fillRect(x,y,w,h);}}
    clear(0,0,width,height,firstTransparent);
    let previous=null,saved=null;
    for(let i=0;i<raw.length;i++){
      checkAbort(signal);const item=raw[i],delay=(item.gce?.delay||0)*10;
      F.assert(delay>=1&&delay<=60000,`GIF 第 ${i+1} 帧需包含 1–60000 ms 的有效时长`);
      if(previous?.disposalType===2)clear(previous.dims.left,previous.dims.top,previous.dims.width,previous.dims.height,previous.transparentIndex!==undefined||firstTransparent);
      else if(previous?.disposalType===3&&saved)ctx.putImageData(saved,0,0);
      const frame=GIFLib.decompressFrame(item,parsed.gct,true),d=frame.dims;
      F.assert(d.width>0&&d.height>0&&d.left+d.width<=width&&d.top+d.height<=height&&frame.patch.length===d.width*d.height*4,'GIF 帧超出画布或数据不完整');
      saved=frame.disposalType===3?ctx.getImageData(0,0,width,height):null;
      patch.width=d.width;patch.height=d.height;patch.getContext('2d').putImageData(new ImageData(frame.patch,d.width,d.height),0,0);
      ctx.drawImage(patch,d.left,d.top);frames.push(roundedPixels(screen));delays.push(delay);previous=frame;
      onProgress(i+1,raw.length);await pause();
    }
    checkAbort(signal);const animation=await F.makeAnimation(frames,delays,plays,bytes);
    return {poster:F.nativeRGBA(frames[0]),animation,frames:frames.length,cycle:delays.reduce((a,b)=>a+b,0),plays};
  }
  async function collect(rows,{signal,onProgress=()=>{}}={}) {
    const posters=new Map(),animations=new Map(),explicit=new Set(),details=[];
    F.assert(rows.length>0,'请先添加图标素材');
    for(let i=0;i<rows.length;i++){
      checkAbort(signal);const row=rows[i];F.assert(!row.error,row.error||'素材无效');
      if(row.kind==='index'){F.validateIndex(new Uint8Array(await row.file.arrayBuffer()));continue;}
      F.assert(row.stem&&MAKER_DATA.allowed.includes(row.stem),`请为 ${row.file.name} 选择对应图标`);
      const desktop=MAKER_DATA.stems.includes(row.stem),animated=row.kind==='gif'||row.kind==='animation';
      F.assert(!animated||desktop,'动态图标只适用于桌面应用');
      onProgress(`处理 ${i+1} / ${rows.length} · ${row.file.name}`);
      if(animated){
        F.assert(!animations.has(row.stem),'同一图标只能提供一份动画：'+row.stem);
        if(row.kind==='gif'){
          const result=await gif(row.file,signal,(n,total)=>onProgress(`转换 ${row.file.name} · ${n} / ${total} 帧`));
          animations.set(row.stem,result.animation);if(!posters.has(row.stem))posters.set(row.stem,result.poster);details.push({stem:row.stem,frames:result.frames,cycle:result.cycle});
        }else{const data=new Uint8Array(await row.file.arrayBuffer()),meta=F.validateAnimation(data);animations.set(row.stem,data);details.push({stem:row.stem,frames:meta.frames,cycle:meta.cycle});}
      }else{
        F.assert(!explicit.has(row.stem),'同一图标重复提供静态封面：'+row.stem);explicit.add(row.stem);
        let data;
        if(row.kind==='native'){data=new Uint8Array(await row.file.arrayBuffer());F.validateStatic(data);}
        else{F.assert(desktop,'系统 UI 素材请使用保留原尺寸的原生 BIN');const loaded=await loadImage(row.file);try{data=F.nativeRGBA(roundedPixels(loaded.image));}finally{URL.revokeObjectURL(loaded.url);}}
        posters.set(row.stem,data);
      }
      await pause();
    }
    F.assert(posters.size>0,'至少需要一个静态图标或 GIF 封面');
    for(const [stem]of animations){F.assert(posters.has(stem),'原生动画需配套静态封面：'+stem);F.validateStatic(posters.get(stem),true);}
    const entries=[...posters].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([stem,data])=>({name:stem+'.bin',data}));
    for(const [stem,data]of [...animations].sort(([a],[b])=>a<b?-1:a>b?1:0))entries.push({name:stem+'_anim.bin',data});
    entries.push({name:'animations.bin',data:F.animationIndex([...animations.keys()])});
    F.cipk(entries);return {entries,details};
  }
  window.CubeMedia={loadImage,roundedPixels,nativePreview,rgbaURL,gif,collect,sanitizeSVG,canvas};
})();
