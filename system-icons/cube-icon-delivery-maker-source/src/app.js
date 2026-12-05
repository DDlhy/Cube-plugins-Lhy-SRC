/* SPDX-License-Identifier: AGPL-3.0-only */
(() => {
  'use strict';
  const F=CubeFormats,M=CubeMedia,$=id=>document.getElementById(id);
  const state={rows:[],busy:false,abort:null,lastURL:null,next:1};
  const formats={image:'自动转 96×96',gif:'GIF → DGF1 动画',native:'原生 BIN · 保留原尺寸',animation:'原生 DGF1 动画',index:'动画索引 · 导出时更新'};
  const size=n=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KiB':(n/1048576).toFixed(2)+' MiB';
  function status(text='',error=false){$('status').textContent=text;$('status').classList.toggle('error',error);}
  function invalidate(){if(state.lastURL){URL.revokeObjectURL(state.lastURL);state.lastURL=null;}$('result').classList.remove('visible');}
  function nameError(){try{F.validName($('pack-name').value);return '';}catch(e){return e.message;}}
  function setBusy(value){state.busy=value;$('export-card').classList.toggle('busy',value);$('cancel').style.display=value&&state.abort?'flex':'none';$('export').setAttribute('aria-busy',String(value));$('pack-name').disabled=value;$('demo').disabled=value;$('choose-files').disabled=value;$('choose-folder').disabled=value;$('clear').disabled=value||!state.rows.length;for(const node of $('asset-list').querySelectorAll('select,button'))node.disabled=value||node.dataset.fixed==='true';update();}
  function rounded(ctx,x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1;ctx.stroke();}}
  function drawPreview(){
    const c=$('watch-preview'),ctx=c.getContext('2d',{willReadFrequently:true}),name=$('pack-name').value||'图标包名称';
    ctx.clearRect(0,0,336,480);rounded(ctx,0,0,336,480,48,'#000');ctx.textAlign='center';ctx.textBaseline='middle';
    const label=(text,y,font,color,max=286)=>{ctx.font=`${font}px "Noto Sans CJK SC","Microsoft YaHei",sans-serif`;const chars=[...text];let result=text;while(ctx.measureText(result).width>max&&chars.length){chars.pop();result=chars.join('')+'…';}ctx.fillStyle=color;ctx.fillText(result,168,y);};
    label('图标投递',65,34,'#ffffff');label(name,110,26,'#c7b4f4',270);
    rounded(ctx,16,155,304,130,24,'#17191e','#292c34');label('准备就绪',205,22,'#fff');label('等待开始投递',242,18,'#a4a9b5');
    rounded(ctx,16,318,304,64,24,'#a9ebcd');label('投递图标',350,24,'#183c30');
    label('投递后进入 Cube 选择图标包',405,18,'#adb2bd',300);label('覆盖同名包前先恢复系统图标',433,17,'#777e8d',300);
    return c;
  }
  function update(){
    const name=$('pack-name').value,bytes=F.utf8(name).length,error=nameError(),rows=state.rows;
    $('name-counter').textContent=bytes+' / 63 字节';$('name-counter').classList.toggle('invalid',bytes>63);
    $('pack-name').setAttribute('aria-invalid',String(name!==''&&!!error));$('name-error').textContent=name?error:'';
    $('target-path').textContent='/data/cube/system-icons/icon/'+(name||'<图标包名称>')+'/';
    $('asset-count').textContent=rows.length+' 项';$('empty').classList.toggle('hidden',rows.length>0);$('clear').disabled=state.busy||!rows.length;
    $('static-count').textContent=rows.filter(r=>['image','native'].includes(r.kind)).length;
    $('dynamic-count').textContent=rows.filter(r=>['gif','animation'].includes(r.kind)).length;
    const unknown=rows.filter(r=>!r.error&&r.kind!=='index'&&!r.stem).length,broken=rows.filter(r=>r.error).length;
    $('export').disabled=state.busy||!!error||!rows.length||unknown>0||broken>0;
    $('export-label').textContent=state.busy?(state.abort?'正在制作…':'正在读取素材…'):'生成 Lua 表盘 .bin';
    $('export-hint').textContent=!name?'填写名称并添加素材后即可生成':error?'请先调整图标包名称':!rows.length?'添加素材后即可生成':broken?`有 ${broken} 个素材无法读取，请移除或更换`:unknown?`还有 ${unknown} 个文件需要选择对应图标`:'生成后作为表盘安装，在手环上点击投递';
    drawPreview();
  }
  function option(value,text){const o=document.createElement('option');o.value=value;o.textContent=text;return o;}
  function renderRows(){
    const list=$('asset-list'),top=list.scrollTop;list.replaceChildren();
    for(const row of state.rows){
      const item=document.createElement('div');item.className='asset-row'+(row.error?' error':'');
      const thumb=document.createElement('div');thumb.className='thumb';
      if(row.preview){const image=document.createElement('img');image.src=row.preview;image.alt='';image.loading='lazy';image.decoding='async';thumb.append(image);}else thumb.textContent=row.kind==='index'?'CIA1':'BIN';
      const info=document.createElement('div');info.className='asset-info';const title=document.createElement('div');title.className='file-name';title.textContent=row.file.name;title.title=row.file.name;
      const meta=document.createElement('div');meta.className='file-meta'+(row.error?' bad':'');meta.textContent=row.error||`${formats[row.kind]} · ${size(row.file.size)}`;info.append(title,meta);
      const select=document.createElement('select');select.setAttribute('aria-label',row.file.name+' 对应图标');
      if(row.kind==='index'){select.append(option('__index','动画索引（自动生成）'));select.disabled=true;select.dataset.fixed='true';}
      else{
        select.append(option('','选择对应图标…'));const group=document.createElement('optgroup');group.label='桌面应用';
        for(const stem of MAKER_DATA.stems)group.append(option(stem,(MAKER_DATA.labels[stem]||stem)+(MAKER_DATA.labels[stem]?' · '+stem:'')));
        select.append(group);
        if(row.kind==='native'){const sys=document.createElement('optgroup');sys.label='系统 UI 素材（保留原尺寸）';for(const stem of MAKER_DATA.systemStems)sys.append(option(stem,MAKER_DATA.labels[stem]||stem));select.append(sys);}
        select.value=row.stem;select.disabled=state.busy;
        select.addEventListener('change',()=>{row.stem=select.value;invalidate();status();update();});
      }
      const remove=document.createElement('button');remove.className='remove';remove.type='button';remove.textContent='×';remove.setAttribute('aria-label','移除 '+row.file.name);remove.disabled=state.busy;
      remove.addEventListener('click',()=>{if(row.preview?.startsWith('blob:'))URL.revokeObjectURL(row.preview);state.rows=state.rows.filter(r=>r.id!==row.id);invalidate();status();renderRows();update();});
      item.append(thumb,info,select,remove);list.append(item);
    }list.scrollTop=top;
  }
  async function inspect(file){
    const row={id:state.next++,file,kind:'native',stem:'',preview:null,error:null};
    const ext=file.name.split('.').pop().toLowerCase(),base=file.name.replace(/\.[^.]+$/,'').toLowerCase();
    let guess=base.replace(/_anim$/,'');if(MAKER_DATA.allowed.includes(guess))row.stem=guess;
    try{
      F.assert(file.size>0&&file.size<=16*1048576,'单个素材需在 16 MiB 以内且不能为空');
      if(ext==='bin'){
        const bytes=new Uint8Array(await file.arrayBuffer());
        if(base==='animations'||F.magic(bytes,'CIA1')){F.validateIndex(bytes);row.kind='index';row.stem='';}
        else if(F.magic(bytes,'DGF1')){F.validateAnimation(bytes);row.kind='animation';row.preview=M.nativePreview(bytes);}
        else{F.validateStatic(bytes);row.kind='native';row.preview=M.nativePreview(bytes);}
      }else if(ext==='gif'){row.kind='gif';row.preview=URL.createObjectURL(file);}
      else if(ext==='png'||ext==='svg'){row.kind='image';const result=await M.loadImage(file);row.preview=result.url;}
      else throw new Error('请选择 PNG、SVG、GIF 或原生 BIN');
      if(row.kind!=='native'&&row.kind!=='index'&&!MAKER_DATA.stems.includes(row.stem))row.stem='';
    }catch(e){row.error=e.message;}
    return row;
  }
  async function addFiles(files){
    if(state.busy)return;files=Array.from(files).filter(f=>!f.name.startsWith('.')&&/\.(png|svg|gif|bin)$/i.test(f.name));
    if(!files.length){status('没有找到 PNG、SVG、GIF 或 BIN 素材',true);return;}
    if(state.rows.reduce((n,r)=>n+r.file.size,0)+files.reduce((n,f)=>n+f.size,0)>64*1048576){status('一次请选择总计不超过 64 MiB 的素材',true);return;}
    invalidate();setBusy(true);let skipped=0;
    try{for(let i=0;i<files.length;i++){
      if(state.rows.some(r=>r.file.name===files[i].name)){skipped++;continue;}
      status(`读取素材 ${i+1} / ${files.length}`);state.rows.push(await inspect(files[i]));renderRows();await new Promise(r=>setTimeout(r,0));
    }status(skipped?`已跳过 ${skipped} 个同名文件；如需更换，请先移除旧素材`:'');}
    finally{setBusy(false);renderRows();update();$('files').value='';$('folder').value='';}
  }
  async function exportPackage(){
    if(state.busy)return;const name=$('pack-name').value;
    try{F.validName(name);}catch(e){status(e.message,true);return;}
    const snapshot=state.rows.map(r=>({...r}));invalidate();state.abort=new AbortController();setBusy(true);status('正在准备素材…');
    try{
      const {entries}=await M.collect(snapshot,{signal:state.abort.signal,onProgress:text=>status(text)});
      if(state.abort.signal.aborted)throw new DOMException('已取消','AbortError');
      status('生成表盘预览与投递包…');await new Promise(r=>setTimeout(r,0));
      const c=drawPreview(),preview=F.previewBlock(c.getContext('2d').getImageData(0,0,c.width,c.height).data),result=await F.delivery(name,entries,preview);
      if(state.abort.signal.aborted)throw new DOMException('已取消','AbortError');
      const safe=name.replace(/[<>"|?*]/g,'_').replace(/[ .]+$/g,'')||'Icons',filename=`cube-icons-${safe}.bin`,blob=new Blob([result.bytes],{type:'application/octet-stream'}),url=URL.createObjectURL(blob);
      state.lastURL=url;$('download-again').href=url;$('download-again').download=filename;$('result-name').textContent=`${filename} · ${size(result.bytes.length)} · ${entries.length} 个文件`;$('result').classList.add('visible');
      const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();status('制作完成。在手环上打开表盘，点击“投递图标”。');
    }catch(e){status(e.name==='AbortError'?'已取消制作':e.message,e.name!=='AbortError');}
    finally{state.abort=null;setBusy(false);renderRows();update();}
  }
  async function collectDrop(transfer){
    const result=[];
    async function walk(entry){
      if(entry.isFile){const file=await new Promise((yes,no)=>entry.file(yes,no));result.push(file);}
      else if(entry.isDirectory){const reader=entry.createReader();for(;;){const list=await new Promise((yes,no)=>reader.readEntries(yes,no));if(!list.length)break;for(const child of list)await walk(child);}}
    }
    const entries=Array.from(transfer.items||[]).map(x=>x.webkitGetAsEntry?.()).filter(Boolean);
    if(entries.length){for(const entry of entries)await walk(entry);return result;}return Array.from(transfer.files||[]);
  }
  const demoSVG=(background,body)=>`<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><circle cx="48" cy="48" r="45" fill="${background}"/>${body}</svg>`;
  $('demo').addEventListener('click',()=>{
    if(!$('pack-name').value)$('pack-name').value='晴日图标';
    const samples={
      'alarm.svg':demoSVG('#aaf0d0','<g fill="none" stroke="#199d76" stroke-width="5" stroke-linecap="round"><circle cx="48" cy="48" r="25"/><path d="M48 30v18l14 8"/></g>'),
      'weather.svg':demoSVG('#ffe4a0','<circle cx="39" cy="37" r="15" fill="#efad2c"/><path d="M31 67a14 14 0 0 1-1-28 19 19 0 0 1 36 0 14 14 0 0 1 0 28Z" fill="#fff"/>'),
      'heartrate.svg':demoSVG('#ffc0d2','<path d="M48 74 24 51C8 35 30 16 48 34c18-18 40 1 24 17Z" fill="#ed5482"/><path d="M21 48h16l6-11 9 23 6-12h17" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'),
      'settings.svg':demoSVG('#ddc7ff','<g fill="#9863df" transform="translate(48 48)"><circle r="23"/>'+Array.from({length:8},(_,i)=>`<rect x="-5" y="-31" width="10" height="15" rx="2" transform="rotate(${i*45})"/>`).join('')+'<circle r="10" fill="#ddc7ff"/></g>')
    };
    addFiles(Object.entries(samples).map(([name,svg])=>new File([svg],name,{type:'image/svg+xml'})));
  });
  $('choose-files').addEventListener('click',e=>{e.stopPropagation();$('files').click();});$('choose-folder').addEventListener('click',e=>{e.stopPropagation();$('folder').click();});
  $('files').addEventListener('change',e=>addFiles(e.target.files));$('folder').addEventListener('change',e=>addFiles(e.target.files));
  const drop=$('drop-zone');drop.addEventListener('click',e=>{if(!e.target.closest('button')&&!state.busy)$('files').click();});drop.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&!state.busy){e.preventDefault();$('files').click();}});
  drop.addEventListener('dragover',e=>{e.preventDefault();drop.classList.add('drag');});drop.addEventListener('dragleave',()=>drop.classList.remove('drag'));drop.addEventListener('drop',async e=>{e.preventDefault();drop.classList.remove('drag');if(state.busy)return;try{await addFiles(await collectDrop(e.dataTransfer));}catch{status('无法读取拖入的目录，请使用“选择文件夹”',true);}});
  document.addEventListener('dragover',e=>e.preventDefault());document.addEventListener('drop',e=>e.preventDefault());
  $('pack-name').addEventListener('input',()=>{invalidate();status();update();});$('pack-name').addEventListener('blur',()=>{if($('pack-name').value&&nameError())$('name-error').textContent=nameError();});
  $('clear').addEventListener('click',()=>{for(const r of state.rows)if(r.preview?.startsWith('blob:'))URL.revokeObjectURL(r.preview);state.rows=[];invalidate();status();renderRows();update();});
  $('export').addEventListener('click',exportPackage);$('cancel').addEventListener('click',()=>state.abort?.abort());
  $('copy-path').addEventListener('click',async()=>{try{F.validName($('pack-name').value);const text=$('target-path').textContent;if(navigator.clipboard)await navigator.clipboard.writeText(text);else{const n=document.createElement('textarea');n.value=text;document.body.append(n);n.select();document.execCommand('copy');n.remove();}status('投递路径已复制');}catch{status('请先填写有效的图标包名称',true);}});
  if(!('webkitdirectory' in $('folder')))$('choose-folder').classList.add('hidden');
  $('brand-logo').src=MAKER_DATA.logo;$('third-party').textContent=MAKER_DATA.licenses;update();
  document.fonts?.ready.then(drawPreview);
  window.CubeIconMaker={formats:F,media:M,drawPreview};
})();
