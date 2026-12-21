'use strict';
const $=id=>document.getElementById(id), send=(cmd,data={})=>window.ipc.postMessage(JSON.stringify({cmd,...data}));
const paths={
moon:'M20 14A9 9 0 0 1 10 4a9 9 0 1 0 10 10Z',sunlight:'M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
plus:'M12 5v14M5 12h14',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
folder:'M2 18V6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2ZM2 10h20',
gear:'M9 3h6l.5 2.5 2 1.2L20 6l2 4-2 2v1l2 2-2 4-2.5-.7-2 1.2L15 22H9l-.5-2.5-2-1.2L4 19l-2-4 2-2v-1l-2-2 2-4 2.5.7 2-1.2ZM15.5 12.5a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
panel:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM9 3v18',down:'M6 9l6 6 6-6',
dots:'M5 12h.1M12 12h.1M19 12h.1',save:'M4 3h13l4 4v14H3V3ZM7 3v6h9V3M7 21v-7h10v7',
export:'M4 14v6h16v-6M12 15V3M6 9l6-6 6 6',refresh:'M20 11a8 8 0 1 0-2 7M20 4v7h-7',
bulb:'M9 17c0-4-4-4-4-9a7 7 0 0 1 14 0c0 5-4 5-4 9ZM10 21h4M12 17v-6',
text:'M5 3h10l4 4v14H5ZM9 11h6M9 15h5M14 3v5h5',arrow:'M5 19 19 5M7 5h12v12',
code:'M7 6l-6 6 6 6M17 6l6 6-6 6M14 3l-4 18',
clip:'M20 11 11 20a6 6 0 0 1-8-8L13 2a4 4 0 0 1 6 6L9 18a2 2 0 0 1-3-3l9-9',
bolt:'M14 2 4 14h7l-1 8 10-12h-7Z',up:'M12 20V4M5 11l7-7 7 7',
lock:'M5 10h14v11H5ZM8 10V7a4 4 0 1 1 8 0v3',x:'M5 5l14 14M19 5 5 19',
chat:'M4 4h16q2 0 2 2v10q0 2-2 2h-9l-6 4v-4H4q-2 0-2-2V6q0-2 2-2Z',stop:'M6 6h12v12H6Z'};
const icon=k=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="'+(k==='dots'?3.5:1.8)+'"><path d="'+paths[k]+'"/></svg>';
document.querySelectorAll('i').forEach(el=>el.innerHTML=icon(el.dataset.icon));
function scenery(){
 let svg='<defs><linearGradient id="sun" x2="0" y2="1"><stop stop-color="#ffac71"/><stop offset="1" stop-color="#ffd7b4"/></linearGradient><linearGradient id="fade"><stop stop-color="white" stop-opacity="0"/><stop offset=".23" stop-color="white"/><stop offset=".77" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient><mask id="edge"><rect width="540" height="148" fill="url(#fade)"/></mask></defs><g mask="url(#edge)"><circle cx="301" cy="54" r="35" fill="url(#sun)"/>';
 for(let i=0;i<4;i++){
  let path='M0 120';
  for(let x=0;x<=540;x+=2){
   const peak=(mid,w)=>Math.exp(-(((x-mid)/w)**2));
   const y=105+i*9-[57*peak(196,93)+37*peak(400,98),44*peak(341,85)+36*peak(115,120),50*peak(205,94)+21*peak(470,100),37*peak(348,110)+18*peak(80,80)][i]+4*Math.sin(x/22+i*3)+1.8*Math.cos(x/9+i);
   path+=' L'+x+' '+y.toFixed(1);
  }
  const fill=['#d9d5ff','#b4adfb','#867bee','#5e52d3'][i];
  svg+='<path d="'+path+' Q270 165 0 120Z" fill="'+fill+'"/>';
  for(let j=1;j<8;j++)svg+='<path d="'+path+'" transform="translate(0 '+(j*2)+')" fill="none" stroke="white" stroke-width=".7" opacity="'+(.34-j*.037)+'"/>';
 }
 $('art').innerHTML=svg+'<path d="M224 24q6 0 8 5 3-5 9-5M244 13q4 0 6 3 2-3 6-3M253 29q4 0 6 3 2-3 6-3" stroke="#7872ba" stroke-width="1.6" fill="none" stroke-linecap="round"/></g>';
}
scenery();
const narrow=matchMedia('(max-width:800px)');
function resize(){document.body.classList.toggle('fold',narrow.matches)}
resize();narrow.onchange=resize;
$('toggle').onclick=()=>document.body.classList.toggle('fold');
$('more').onclick=()=>{$('menu').hidden=!$('menu').hidden};
document.addEventListener('click',e=>{
 if(!e.target.closest('#more'))$('menu').hidden=true;
 if(narrow.matches&&!e.target.closest('aside,#toggle'))document.body.classList.add('fold')
});
$('settings').onclick=()=>$('prefs').showModal();
$('close').onclick=()=>$('prefs').close();
$('today').textContent=new Intl.DateTimeFormat('tr-TR',{weekday:'long',day:'numeric',month:'long'}).format(new Date());
$('palette').onclick=()=>$('theme').click();
$('theme').onchange=()=>{
 const dark=$('theme').checked;document.body.classList.toggle('dark',dark);
 $('palette').innerHTML=icon(dark?'sunlight':'moon');
 send('theme',{dark});
 $('palette').title=dark?'Açık temaya geç':'Koyu temaya geç';
};
// HTML field limits count UTF-16 code units. Never send half a pair to Rust.
function textPrefix(text,limit){
 if(text.length<=limit)return text;
 const end=text.charCodeAt(limit-1);
 return text.slice(0,end>=0xd800&&end<=0xdbff?limit-1:limit);
}
let chats=[],current,job=null,seq=0,online=false,busy=false;
const chatScopes=new Map(),handoffFields=['goal','done','remaining','check','taskPaths','kind','preferred','labId'];
let chatKey='';
function registerScope(key,label){
 const existing=[...$('scope').options].find(o=>o.value===key);
 if(existing)existing.text=label;else $('scope').add(new Option(label,key));
 $('scopeBar').hidden=false;
}
function switchChatScope(key){
 if(job||busy||working){$('scope').value=chatKey;note('Önce geçerli işlemi tamamla.');return}
 if(key===chatKey)return;
 const handoff=Object.fromEntries(handoffFields.map(id=>[id,$(id).value]));
 chatScopes.set(chatKey,{chats,current,handoff});
 const restored=chatScopes.get(key);
 chatScopes.delete(key);chatKey=key;$('scope').value=key;
 $('withChats').checked=false;
 $('shareable').checked=false;$('urgent').checked=false;
 for(const id of handoffFields)$(id).value=restored?.handoff[id]??({kind:'local',preferred:'auto'}[id]||'');
 $('search').value='';chats=restored?.chats||[];
 if(restored)switchTo(restored.current);else create();
}
function otherScopeCount(){
 return [...chatScopes.values()].filter(s=>s.chats.some(c=>c.draft||c.file||c.messages.length)||handoffFields.slice(0,5).some(k=>s.handoff[k])).length;
}
$('scope').onchange=()=>switchChatScope($('scope').value);
$('scopeVault').onclick=()=>{
 if(chatKey&&chatKey!==projectKey)return note('Bu kasaya dönmek için Dosyalarda ara bölümünden aynı proje klasörünü seç.');
 openVault(chatKey||null)
};
function note(msg=''){$('notice').textContent=msg;$('notice').hidden=!msg}
function size(){const el=$('input');$('hint').textContent=el.value.length>6000?el.value.length+' / 8192':'Enter ile gönder';el.style.height='auto';el.style.height=el.scrollHeight+'px'}
function list(){
 const query=$('search').value.trim().toLocaleLowerCase('tr');
 $('history').replaceChildren();
 for(const chat of chats){
  const title=chat.messages[0]?.content||chat.draft||'Yeni sohbet';
  let preview=title;
  if(query){
   const match=[...chat.messages.map(m=>m.content),chat.draft].find(s=>s.toLocaleLowerCase('tr').includes(query));
   if(!match)continue;
   const start=Math.max(0,match.toLocaleLowerCase('tr').indexOf(query)-12);
   preview=(start?'…':'')+match.slice(start,start+70);
  }
  const b=document.createElement('button');b.innerHTML=icon('chat')+'<span></span>';
  b.firstChild.setAttribute('width','17');b.firstChild.style.flexShrink=0;
  b.lastChild.textContent=textPrefix(preview,70);b.title=textPrefix(title,160);b.classList.toggle('active',chat===current);
  b.onclick=()=>switchTo(chat);$('history').append(b);
 }
 if(!$('history').children.length)$('history').textContent='Sohbet bulunamadı.';
}
function copyAction(text,label){
 const b=document.createElement('button');b.textContent=label;
 b.onclick=async()=>{
  try{
   if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(text);
   else {
    const area=document.createElement('textarea');area.value=text;area.style.position='fixed';area.style.left='-9999px';
    document.body.append(area);area.select();let ok;
    try{ok=document.execCommand('copy')}finally{area.remove()}
    if(!ok)throw Error()
   }
   b.textContent='Kopyalandı';setTimeout(()=>b.textContent=label,1500)
  }catch{note('Panoya erişilemedi. Metni seçip Ctrl+C kullanabilirsin.')}
 };
 return b
}
function formatted(el,text){
 // Use only text nodes for model output. Links and HTML remain inert.
 if(text.length>80000||text.split('\n',1201).length>1200){el.textContent=text;return}
 const fence=String.fromCharCode(96).repeat(3);
 let lines=[],language=null;
 const block=()=>{
  const box=document.createElement('div'),pre=document.createElement('pre'),head=document.createElement('div');
  box.className='codeBlock';pre.textContent=lines.join('\n');
  head.append(language||'Kod',copyAction(pre.textContent,'Kodu kopyala'));
  box.append(head,pre);el.append(box);language=null;lines=[]
 };
 for(const line of text.split(/\r?\n/)){
  if(line.trimStart().startsWith(fence)){
   if(language===null)language=line.trim().slice(3,35);else block();
   continue
  }
  if(language!==null){lines.push(line);continue}
  const heading=line.match(/^#{1,4}\s+(.+)/);
  const row=document.createElement(heading?'h3':'div');
  const content=heading?heading[1]:line.replace(/^[-*] /,'• ');
  if(!content)row.className='space';
  for(const part of content.split(/(\*\*[^*]+\*\*|\x60[^\x60]+\x60)/g)){
   if(part.length>4&&part.startsWith('**')&&part.endsWith('**')){
    const strong=document.createElement('strong');strong.textContent=part.slice(2,-2);row.append(strong)
   }else if(part.length>2&&part.startsWith('\x60')&&part.endsWith('\x60')){
    const code=document.createElement('code');code.textContent=part.slice(1,-1);row.append(code)
   }else row.append(part)
  }
  el.append(row)
 }
 if(language!==null)block()
}
function article(role,text,complete=false){
 const el=document.createElement('article');el.className=role;
 if(role==='assistant'&&complete){
  formatted(el,text);
  const bar=document.createElement('div'),save=document.createElement('button');bar.className='responseTools';
  save.textContent='Not taslağı oluştur';
  save.onclick=()=>{
   if(job||working||busy)return note('İşlem bitince tekrar dene.');
   if(chatKey&&chatKey!==projectKey)return note('Kaydetmek için bu projenin klasörünü yeniden seç.');
   openVault(chatKey||null);prepareRecord({content:text},'note')
  };
  bar.append(copyAction(text,'Kopyala'),save);el.append(bar)
 }else el.textContent=text;
 $('messages').append(el);return el
}
function bottom(){$('center').scrollTop=$('center').scrollHeight}
function render(){
 const m=$('messages');m.replaceChildren();
 const empty=!current.messages.length&&!job&&!current.partial;
 $('welcome').hidden=!empty;m.hidden=empty;
 current.messages.forEach(x=>article(x.role,x.content,true));
 if(!job&&current.partial){
  const box=article('partial',current.partial),bar=document.createElement('div');
  const dismiss=document.createElement('button');
  bar.className='responseTools';dismiss.textContent='Kapat';
  dismiss.onclick=()=>{current.partial='';render()};
  bar.append(copyAction(current.partial,'Yarım yanıtı kopyala'),dismiss);box.append(bar);
 }
 $('input').value=current.draft;size();
 $('file').hidden=!current.file;$('file').textContent=current.file?current.file.name+'  ×':'';
 $('send').innerHTML=icon(job?'stop':'up');$('send').title=job?'Durdur':'Gönder';
 for(const name of ['input','model','attach','fast','open','new','file','refresh','save','export','retry','saveChats','loadChats'])$(name).disabled=!!job;
 list();bottom();
}
function switchTo(chat){
 if(job||busy)return note('Önce geçerli işlemi tamamla.');
 current=chat;note();if(narrow.matches)document.body.classList.add('fold');
 if(current.model){
  if([...$('model').options].some(o=>o.value===current.model))$('model').value=current.model;
  else note('Önceki model mevcut değil. Göndermeden önce seçili modeli kontrol et.');
 }
 render();$('input').focus();
 if($('recoverDraft').checked)remember();
}
function create(data={}){
 if(job||busy)return;
 const chat={messages:data.messages||[],model:data.model,draft:'',file:null};
 chats.unshift(chat);$('search').value='';switchTo(chat);
}
$('new').onclick=()=>{if(current.messages.length||current.draft||current.file)create();else $('input').focus()};
$('search').oninput=list;
$('input').oninput=()=>{current.draft=$('input').value;size();if(!current.messages.length||$('search').value)list()};
$('file').onclick=()=>{current.file=null;render()};
$('fast').onclick=()=>{$('fast').ariaPressed=String($('fast').ariaPressed!=='true')};
$('model').onchange=()=>{current.model=$('model').value;note()};
document.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>{
 $('input').value=textPrefix(current.draft+b.dataset.prompt,8192);$('input').dispatchEvent(new Event('input'));$('input').focus()
});
function load(){
 if(job)return;
 $('status').textContent='Bağlanıyor…';$('status').className='';online=false;send('models');
}
$('retry').onclick=()=>{$('prefs').close();load()};$('refresh').onclick=load;
$('start').onclick=()=>{$('start').disabled=true;note('Yerel Ollama bekleniyor…');send('start')};
$('stay').onclick=()=>$('exit').close();
$('leave').onclick=exitAfterSave;
$('discardExit').onclick=()=>send('exit');
$('exit').oncancel=e=>{if(closingTicket)e.preventDefault()};
function chatSnapshot(){
 const rows=chats.filter(c=>c.messages.length||c.draft);
 return {...(chatKey?{version:2,scope:chatKey}:{version:1}),active:Math.max(0,rows.indexOf(current)),
  chats:rows.map(({messages,model,draft})=>({messages,model:model||'',draft}))};
}
function mergeSnapshot(data){
 const target=data.scope||'';
 if(target!==chatKey){
  if(target&&![...$('scope').options].some(o=>o.value===target))registerScope(target,'Arşiv · '+target.slice(0,8));
  switchChatScope(target);
  if(target!==chatKey)return note('Arşivi açmadan önce devam eden işlemi bitir.');
 }
 const key=c=>JSON.stringify([c.model||'',c.draft,c.messages.map(m=>[m.role,m.content])]);
 const known=new Map(chats.filter(c=>!c.file).map(c=>[key(c),c]));
 const added=[];
 let selected;
 data.chats.forEach((row,i)=>{
  const id=key(row);
  if(!known.has(id)){
   const chat={...row,file:null};
   known.set(id,chat);added.push(chat);
  }
  if(i===data.active)selected=known.get(id);
 });
 if(chats.length===1&&!current.messages.length&&!current.draft&&!current.file)chats=[];
 chats.unshift(...added);$('search').value='';switchTo(selected);
 note(added.length+' sohbet eklendi. '+(data.chats.length-added.length)+' aynı kayıt atlandı. '+$('notice').textContent);
}
$('saveChats').onclick=()=>{
 if(job||busy)return;
 const data=chatSnapshot();
 if(!data.chats.length)return note('Kaydedilecek sohbet veya taslak yok. Dosya ekleri arşive alınmaz.');
 busy=true;send('saveChats',{data});
};
$('loadChats').onclick=()=>{
 if(job||busy)return;
 busy=true;send('loadChats');
};
$('archiveBeforeExit').onclick=()=>{
 $('exit').close();$('saveChats').click();
};
for(const cmd of ['open','attach','save','export'])$(cmd).onclick=()=>{
 if(busy||job)return;
 const writing=cmd==='save'||cmd==='export';
 if(writing&&!current.messages.length)return note('Önce bir sohbet başlat.');
 busy=true;send(cmd,writing?{session:{version:1,model:current.model||$('model').value,messages:current.messages}}:{});
};
function finish(err){
 if(!job)return;
 if(!err){
  current.messages.push({role:'user',content:current.draft},{role:'assistant',content:job.text});
  current.draft='';current.file=null;current.partial='';
 }else if(job.text.trim())current.partial=job.text;
 job=null;render();if($('recoverDraft').checked)remember();note(err);$('input').focus();
}
function submit(){
 if(job){send('stop');finish('Yanıt durduruldu. Taslağın korundu.');return}
 if(busy)return;
 if(!online)return note('Yerel model seçmek için modelleri yenile.');
 if(!current.draft.trim())return $('input').focus();
 const model=$('model').value;current.model=model;note();
 job={id:++seq,text:''};render();article('user',current.draft+(current.file?'\nEk: '+current.file.name:''));
 job.el=article('assistant','Yanıt hazırlanıyor…');job.el.classList.add('thinking');bottom();
 send('send',{id:job.id,model,fast:$('fast').ariaPressed==='true',history:current.messages,draft:current.draft,file:current.file});
}
$('send').onclick=submit;
$('input').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey&&($('enter').checked||e.ctrlKey)){e.preventDefault();submit()}};
document.onkeydown=e=>{
 if($('taskDialog').open||$('bDialog').open)return;
 if($('prefs').open||$('tools').open||$('vault').open||$('exit').open)return;
 if(studioBoard.key(e))return;
 if(e.ctrlKey&&e.key.toLowerCase()==='k'){e.preventDefault();$('brain').click()}
 if(e.ctrlKey&&e.key.toLowerCase()==='n'){e.preventDefault();$('new').click()}
 if(e.ctrlKey&&e.key.toLowerCase()==='s'){e.preventDefault();$(e.shiftKey?'saveChats':'save').click()}
 if(e.key==='Escape'){if(job)submit();$('menu').hidden=true}
};
let pendingSave,recoveryReady=false,saveTicket=0,confirmedTicket=0,closingTicket=0;
function exitAfterSave(){
 if(closingTicket)return;
 if(!recoveryReady||(!pendingSave&&confirmedTicket===saveTicket))return send('exit');
 if(!$('exit').open)$('exit').showModal();
 $('exitStatus').textContent='Yerel kayıt tamamlanıyor…';
 $('discardExit').hidden=true;
 for(const id of ['stay','leave','archiveBeforeExit'])$(id).disabled=true;
 remember();closingTicket=saveTicket;
}
function remember(){
 if(!recoveryReady)return;
 clearTimeout(pendingSave);pendingSave=null;
 send('remember',{ticket:++saveTicket,enabled:$('recoverDraft').checked,remember:$('rememberVault').checked,rememberProject:$('rememberProject').checked,draftScope:chatKey,draft:$('recoverDraft').checked?current.draft:'',dark:$('theme').checked,fast:$('fast').ariaPressed==='true'})
}
window.receive=v=>{
 if(v?.type==='freeAI')return studioBoard.cloudReply(v);
 if(v?.type==='board')return studioBoard.reply(v);
 if(v?.type==='hardware'){
  $('gpu').disabled=false;
  const gpu=v.gpu;
  $('gpuName').textContent=gpu?gpu.name.replace(/^NVIDIA GeForce /,''):'GPU ölçülemedi';
  $('gpuLoad').textContent=gpu?'%'+gpu.load:'Yenile';
  $('vram').hidden=!gpu;
  $('gpuBytes').textContent=gpu?((gpu.used/1024).toFixed(1)+' / '+(gpu.total/1024).toFixed(1)+' GiB VRAM').replaceAll('.',','):'';
  if(gpu)$('vram').value=100*gpu.used/gpu.total;
  $('hardwareInfo').textContent=gpu?gpu.name+' · '+gpu.free+' MiB boş · GPU %'+gpu.load:'GPU ölçülemedi. Yerel model için CPU seçeneği kullanılacak.';
  return
 }
 if(v?.type==='recovery'){
  if(v.cmd==='remember'&&v.ticket){
   if(!v.error)confirmedTicket=v.ticket;
   if(v.ticket===closingTicket){
    closingTicket=0;
    if(!v.error)return send('exit');
    $('exitStatus').textContent='Kayıt başarısız. '+v.error+' Tekrar denemek için Kapat düğmesini kullan.';
    $('discardExit').hidden=false;
    $('stay').disabled=$('leave').disabled=false;
    $('archiveBeforeExit').disabled=!!job||!chats.some(c=>c.messages.length||c.draft);
   }
  }
  recoveryReady=true;
  $('prefState').textContent=v.error||'';
  if(v.error){note(v.error);return}
  if(v.cmd==='resume'&&v.value){
   const s=v.value;
   $('recoverDraft').checked=s.enabled;$('rememberVault').checked=s.remember;
   $('rememberProject').checked=!!s.rememberProject;
   if(s.project?.projectKey&&!projectKey){
    folder=s.project.folder;projectKey=s.project.projectKey;projectPath=s.project.projectPath;
    $('research').title=projectPath;
    registerScope(projectKey,projectPath);
   }
   $('theme').checked=s.dark;$('theme').onchange();$('fast').ariaPressed=String(s.fast);
   if(s.enabled&&s.draft&&!current.draft&&!current.messages.length&&!job&&!busy&&!working){
    if(s.draftScope){
     if(s.draftScope!==projectKey)registerScope(s.draftScope,'Kurtarılan proje · '+s.draftScope.slice(0,8));
     recoveryReady=false;switchChatScope(s.draftScope);recoveryReady=true;
    }
    current.draft=s.draft;render();note('Yerel taslak kurtarıldı.')
   }
   const warning=[s.warning,s.projectWarning].filter(Boolean).join(' ');
   if(warning){$('prefState').textContent=warning;note(warning)}
  }
  return
 }
 if(v?.type==='taskTick')return taskTick(v);
 if(v?.type==='delivery'&&v.job===taskId)return taskState(v.message);
 if(v?.type==='researchTask')return taskReply(v);
 if(v?.type==='tool')return toolResult(v);
 if(v?.type==='close'){
  if(closingTicket)return;
  $('discardExit').hidden=true;$('exitStatus').textContent='';
  if(busy||working){
   const msg='İşlem sürüyor. Tamamlanınca pencereyi tekrar kapatabilirsin.';
   if($('vault').open)$('vMsg').textContent=msg;else if($('tools').open)$('toolInfo').textContent=msg;else note(msg);
   return;
  }
  if(studioBoard.pending())return;
  if(studioBoard.protecting()){
   setTimeout(()=>window.receive({type:'close'}),100);return
  }
  const others=otherScopeCount();
  if(studioBoard.dirty())$('exitStatus').textContent='Proje taslağı veya AI yanıtı kaydedilmedi. Sohbet arşivine dahil edilmez.';
  if(!studioBoard.dirty()&&!others&&!chats.some(c=>c.draft||c.messages.length||c.file)&&!vaultDrafts.size&&!editDrafts.size&&!['paths','from','to','webTerm','vBody','vTitle','vNext','vSource','noteText','goal','done','remaining','check','taskPaths'].some(k=>$(k).value))return exitAfterSave();
  if(others)$('exitStatus').textContent=others+' diğer alanda açık çalışma var. Arşiv yalnızca seçili alanı kapsar.';
  if($('prefs').open)$('prefs').close();
  $('archiveBeforeExit').disabled=!!job||!chats.some(c=>c.messages.length||c.draft);
  if(!$('exit').open)$('exit').showModal();
  return
 }
 if(v?.type==='models'){
  $('start').hidden=!v.error;$('start').disabled=false;
  if(v.name){
   $('profile').textContent=v.name;
   $('greeting').textContent='Merhaba, '+v.name.split(' ')[0];
   $('initials').textContent=v.name.split(' ').slice(0,2).map(w=>w[0]).join('').toLocaleUpperCase('tr')
  }
  const names=v.names||[],prev=current.model||$('model').value;online=!!names.length;
  $('model').replaceChildren(...names.map(n=>new Option(n==='qwen3:8b'?'Qwen3 8B':n,n)));
  if(!online)$('model').add(new Option('Model yok',''));
  else $('model').value=names.includes(prev)?prev:names.includes('qwen3:8b')?'qwen3:8b':names[0];
  $('status').className=online?'online':'offline';$('status').textContent=online?'Yerel bağlantı':v.error?'Çevrimdışı':'Model yok';
  note(v.error||(!online?'Ollama’da kurulu yerel model bulunamadı.':''));return
 }
 if(v?.type==='queue'){
  if(!job||job.id!==v.id||job.text||job.waitMs!==undefined)return;
  if(v.wait_ms===null){
   job.el.textContent='Sırada. Önceki model işleminin bitmesi bekleniyor…';
  }else if(Number.isSafeInteger(v.wait_ms)&&v.wait_ms>=0){
   job.waitMs=v.wait_ms;
   job.el.textContent=v.wait_ms?'Yanıt hazırlanıyor… Sırada geçen süre '+v.wait_ms+' ms':'Yanıt hazırlanıyor…';
  }
  return;
 }
 if(v?.type==='chunk'||v?.type==='done'){
  if(!job||job.id!==v.id)return;
  if(v.type==='done')return finish(v.error);
  const box=$('center'),tail=box.scrollHeight-box.scrollTop-box.clientHeight<55;
  if(!job.text){job.el.textContent='';job.el.classList.remove('thinking')}
  job.text+=v.text;job.el.append(v.text);if(tail)bottom();return
 }
 busy=false;if(!v)return;
 if(v.type==='chatArchive')mergeSnapshot(v.data);
 if(v.type==='chatSaved')note(v.count+' sohbet ve taslak bu Windows hesabıyla korundu. Ekler arşive alınmadı.');
 if(v.type==='session')create(v.data);
 if(v.type==='attachment'){current.file=v;render();$('input').focus()}
 if(v.type==='saved')note('Sohbet kaydedildi.');
 if(v.error)note(v.error)
};
$('gpu').onclick=()=>{$('gpu').disabled=true;send('hardware')};
create();send('resume');
for(const id of ['recoverDraft','rememberVault','rememberProject','theme'])$(id).addEventListener('change',remember);
$('fast').addEventListener('click',remember);
$('input').addEventListener('input',()=>{if($('recoverDraft').checked){clearTimeout(pendingSave);pendingSave=setTimeout(remember,400)}});

let page='',folder='',working=false;
let projectKey=null,projectPath='',vaultKey=null;
const vaultDrafts=new Map(),editDrafts=new Map();
function updateScopeNotice(){
 const show=projectKey&&chatKey!==projectKey&&['research','handoff'].includes(page);
 $('scopeNotice').hidden=!show;
 $('scopeMessage').textContent=show?'Sohbetin farklı bir alanda. Seçili klasör: '+projectPath:'';
}
$('joinProject').onclick=()=>{
 if(working||busy||job||!projectKey||chatKey===projectKey)return;
 switchChatScope(projectKey);
 if(page==='handoff')$('results').replaceChildren();
 $('toolInfo').textContent='Proje sohbetine geçtin. Önceki taslağın kendi alanında kaldı.';
 updateScopeNotice();
 (page==='handoff'?$('goal'):$('term')).focus();
};
function clearSearchHits(){
 if(!$('results').querySelector('[data-search-hit]'))return;
 $('results').replaceChildren();
 $('toolInfo').textContent='Arama değişti. Yeni sonuçlar için Ara düğmesini kullan.';
}
function setProject(v){
 clearSearchHits();
 const fields=['paths','from','to','webTerm'];
 if(projectKey!==v.projectKey){
  if(projectKey&&fields.some(id=>$(id).value))editDrafts.set(projectKey,fields.map(id=>$(id).value));
  const draft=editDrafts.get(v.projectKey);
  if(projectKey)fields.forEach((id,i)=>$(id).value=draft?.[i]||'');
  editDrafts.delete(v.projectKey);
 }
 projectKey=v.projectKey;projectPath=v.projectPath;
 registerScope(projectKey,projectPath);switchChatScope(projectKey);
 updateScopeNotice();
 $('research').title=projectPath;
 $('projectPanel').hidden=false;$('indexName').textContent='';
 $('term').value='';$('searchMode').value='lookup';$('editBox').open=false;
}
for(const key of ['codex','antigravity']){
 for(const [value,name] of Object.entries({unknown:'Bilinmiyor',available:'Uygun',low:'Düşük',exhausted:'Tükendi'}))$(key).add(new Option(name,value));
}
for(const id of ['profileRead','profileSave'])$(id).onclick=()=>{
 if(working||busy||job){$('prefState').textContent='Devam eden işlem var.';return}
 working=true;page='preferences';$('prefState').textContent='İşleniyor…';send('tool',{action:id,model:$('model').value})
};
function runTool(action){
 if(working)return;
 if(['handoffSave','handoffReview'].includes(action)&&(!chatKey||chatKey!==projectKey)){
  $('toolInfo').textContent='Dosyalarda ara bölümünde bir proje seç ve ilgili sohbet alanına geç.';return;
 }
 clearSearchHits();
 working=true;
 $('tools').querySelectorAll('input,textarea,select,button').forEach(el=>el.disabled=true);
 $('toolInfo').textContent='İşleniyor…';
 const opts={action,embed:$('embed').value};
 if(action==='projectSearch')opts.projectKey=projectKey;
 $('editApply')?.remove();
 $('recoverSave')?.remove();
 if(action==='editReview')for(const k of ['paths','from','to'])opts[k]=$(k).value;
 if(['plan','labPlan','handoffSave','handoffReview'].includes(action)){
  if(action==='labPlan')opts.workspace_id=$('labId').value.trim();
  $('results').replaceChildren();
  opts.projectKey=chatKey;
  opts.paths=$('taskPaths').value.split('\n').map(s=>s.trim()).filter(Boolean);
  for(const k of ['goal','kind','codex','antigravity','done','remaining','check','preferred'])opts[k]=$(k).value;
  opts.shareable=$('shareable').checked;opts.urgent=$('urgent').checked;
 }else{
  opts.query=$('term').value;opts.ranked=$('ranked').checked;
  if(action==='add'){opts.text=$('noteText').value;opts.query=''}
 }
 if(action==='web')Object.assign(opts,{query:$('webTerm').value,port:Number($('webPort').value)});
 send('tool',opts);
}
function toolResult({error,value:v}){
 working=false;
 if(page==='vault')return vaultResult(v,error);
 if(page==='preferences'){
  $('prefState').textContent=error||v?.info||'';
  if(v?.selectModel){
   const option=[...$('model').options].find(o=>o.value===v.selectModel||o.value===v.selectModel+':latest');
   if(!option){$('prefState').textContent='Profildeki model şu anda kullanılamıyor.';return}
   $('model').value=option.value;current.model=option.value;$('prefState').textContent='Model seçildi · '+option.value;
  }
  return
 }
 $('tools').querySelectorAll('input,textarea,select,button').forEach(el=>el.disabled=false);
 if(error)clearSearchHits();
 $('toolInfo').textContent=error||'';
 if(error||!v)return;
 if(v.index)$('indexName').textContent=v.index;
 if(v.info){$('toolInfo').textContent=v.info;return}
 if(v.saved){$('toolInfo').textContent='Not yedeği kaydedildi.';return}
 $('results').replaceChildren();
 if(v.checkpoint){
  const t=v.checkpoint,states={unchanged:'Aynı',changed:'Değişmiş',missing:'Bulunamadı',unavailable:'Okunamadı'};
  $('toolInfo').textContent=v.requires_review?'Kaynaklar değişti. Devam etmeden önce farkları incele.':v.sources.length?'Seçilen dosyalar kayıtla eşleşiyor.':'Bu kayıtta kaynak yok.';
  const pre=document.createElement('pre');
  pre.textContent=[t.goal,t.done,t.remaining,t.check,...v.sources.map(s=>s.path+' · '+states[s.state])].filter(Boolean).join('\n\n');
  const load=document.createElement('button');load.textContent='İnceledim, yerel taslağa al';
  load.onclick=()=>{
   if(handoffFields.slice(0,5).some(id=>$(id).value.trim())){
    $('toolInfo').textContent='Bu alanda açık bir görev var. Önce onu kaydet ve formu boşalt.';return
   }
   for(const id of ['goal','kind','done','remaining','check'])$(id).value=t[id];
   $('taskPaths').value=v.sources.map(s=>s.path).join('\n');
   $('shareable').checked=$('urgent').checked=false;$('preferred').value='auto';
   $('results').replaceChildren();$('toolInfo').textContent='Taslak hazır. Paylaşım kapalı.';$('goal').focus()
  };
  $('results').append(pre,load);return
 }
 if(v.recoveryFiles){
  $('toolInfo').textContent='Kaynağına güvendiğin günlüğü kullan. Kopyalar düz metin olarak kaydedilir.';
  for(const file of v.recoveryFiles){
   const title=document.createElement('strong'),pre=document.createElement('pre');
   title.textContent=file.path+' → '+file.copy+' · '+file.status;
   pre.textContent=file.before;$('results').append(title,pre);
  }
  const save=document.createElement('button');save.id='recoverSave';save.className='primary';
  save.textContent='Özgün metinleri ayrı klasöre çıkar…';save.onclick=()=>runTool('recoverSave');$('results').append(save);return
 }
 if(v.changes){
  $('toolInfo').textContent='Önizleme · '+v.changes.root;
  for(const file of v.changes.files){
   const title=document.createElement('strong');title.textContent=file.path;$('results').append(title);
   for(const [label,content] of [['Önce',file.before],['Sonra',file.after]]){
    const pre=document.createElement('pre');pre.textContent=label+'\n'+content;$('results').append(pre)
   }
  }
  const apply=document.createElement('button');apply.id='editApply';apply.className='primary';apply.textContent='Onayla, günlük oluştur ve uygula';apply.onclick=()=>runTool('editApply');$('results').append(apply);return
 }
 if(v.preview){
  $('results').textContent=v.preview;if(!v.agent)return;
  if(['codex','antigravity','lab'].includes(v.agent))$('results').append(copyAction(v.preview,'İncelediğim metni kopyala'));
  const draft=document.createElement('button');draft.textContent='Oturum kaydı hazırla';
  draft.onclick=()=>{
   const target=chatKey||null;
   if(target&&target!==projectKey){$('toolInfo').textContent='Önce bu projenin klasörünü yeniden seç.';return}
   if(vaultDrafts.has(target)||(vaultKey===target&&['vTitle','vBody','vSource','vNext'].some(k=>$(k).value))){$('toolInfo').textContent='Önce kasadaki taslağı tamamla.';return}
   $('tools').close();openVault(target);$('vKind').value='session';$('vTitle').value='Görev devri · '+v.agent;
   $('vBody').value=v.preview;vMode(true)
  };$('results').append(draft);return
 }
 if(v.projectKey){
  setProject(v);
  if($('rememberProject').checked)remember();
 }
 if(v.folder)folder=v.folder;
 $('location').textContent=v.source||v.database||projectPath||folder;
 if(v.added){$('noteText').value='';$('term').value=''}
 $('toolInfo').textContent=(v.added?'Not kaydedildi. ':'')+v.rows.length+' sonuç'+(v.skipped?' · '+v.skipped+' kasa kaydı okunamadı':'');
 if(v.searchLimited)$('toolInfo').textContent+=' · Dosya araması sınırda durdu. Daha dar bir klasör seçebilirsin.';
 for(const row of v.rows){
  const label=row.path?row.path+(row.line?':'+row.line:''):'Not #'+row.id+' · '+row.created_at;
  const text=row.content??row.text;
  const b=document.createElement('button'),title=document.createElement('strong'),excerpt=document.createElement('span');
  b.dataset.searchHit='';
  b.setAttribute('aria-label',label+' · '+(text===undefined?'Arama alanına geç':!$('board').hidden&&page==='research'?'Proje kaynağına ekle':'Alıntıyı taslağa ekle'));
  excerpt.id='hitText'+$('results').childElementCount;
  b.setAttribute('aria-describedby',excerpt.id);
  title.textContent=label;excerpt.textContent=text===undefined?row.bytes+' bayt':textPrefix(text,500);
  b.append(title,excerpt);
  if(text===undefined){
   b.onclick=()=>{$('term').focus();$('toolInfo').textContent='Satır alıntısı seçmek için dosyalarda bir ifade ara.'}
  }else b.onclick=()=>{
   if(!$('board').hidden&&page==='research')return studioBoard.cite(label+'\n'+textPrefix(text,500));
   if(page==='research'&&projectKey&&chatKey!==projectKey){$('toolInfo').textContent='Alıntı eklemek için Proje sohbetine geç düğmesini kullan.';return}
   const quote=label+'\n'+textPrefix(text,500);
   if(current.draft.length+quote.length+2>8192){$('toolInfo').textContent='Taslak sınırını aşan alıntı eklenmedi.';return}
   $('tools').close();current.draft+='\n\n'+quote;render();if($('recoverDraft').checked)remember();$('input').focus()
  };
  $('results').append(b);
 }
}
for(const key of ['research','memory','handoff'])$(key).onclick=()=>{
 if(job||busy||working)return note('Önce geçerli işlemi tamamla.');
 page=key;
 updateScopeNotice();
 $('projectPanel').hidden=page!=='research'||!projectKey;
 $('searchModes').hidden=page!=='research';$('searchMode').value='lookup';
 $('toolTitle').textContent=$(key).textContent;
 $('findPanel').hidden=page==='handoff';$('planPanel').hidden=page!=='handoff';
 $('pick').textContent=page==='memory'?'Not veritabanı seç':'Klasör seç';
 for(const id of ['useDefault','backup','notePanel'])$(id).hidden=page!=='memory';
 $('term').value='';$('location').textContent=page==='research'?folder:'';
 $('toolInfo').textContent='';$('results').replaceChildren();$('tools').showModal();
 if(page==='memory')runTool('notes');
 if(page==='research'&&folder)runTool('lookup');
};
$('pick').onclick=()=>runTool(page==='memory'?'db':'folder');
$('lookup').onclick=()=>runTool(page==='memory'?'notes':$('searchMode').value);
for(const k of ['indexBuild','indexOpen','indexRefresh','editReview','undoReview','recoverReview','web','mediaCheck'])$(k).onclick=()=>runTool(k);
$('editBox').oninput=()=>{$('editApply')?.remove()};
for(const id of ['handoffSave','handoffReview'])$(id).onclick=()=>runTool(id);
$('planPanel').oninput=event=>{
 if(event.target.id!=='shareable')$('shareable').checked=false;
 if($('results').childNodes.length){
  $('results').replaceChildren();
  $('toolInfo').textContent='Görev değişti. Yeni bir önizleme oluştur.';
 }
};
for(const id of ['term','searchMode','ranked','embed','webTerm','webPort']){
 $(id).addEventListener('input',clearSearchHits);
}
$('term').onkeydown=e=>{
 if(e.isComposing)return;
 if(e.key==='Enter'){$('lookup').click();e.preventDefault()}
 if(e.key==='ArrowDown'){
  const first=$('results').querySelector('[data-search-hit]');
  if(first){first.focus();e.preventDefault()}
 }
};
$('results').addEventListener('keydown',e=>{
 if(!e.target.matches('[data-search-hit]')||!['ArrowUp','ArrowDown'].includes(e.key))return;
 const next=e.key==='ArrowUp'?e.target.previousElementSibling:e.target.nextElementSibling;
 if(next?.matches('[data-search-hit]'))next.focus();
 else if(e.key==='ArrowUp')$('term').focus();
 e.preventDefault();
});
$('tools').oncancel=e=>{if(working)e.preventDefault()};
$('dismiss').onclick=()=>$('tools').close();
for(const [id,action] of Object.entries({useDefault:'default',backup:'backup',addNote:'add',labPlan:'labPlan',plan:'plan'}))$(id).onclick=()=>runTool(action);

function clearDecisionReview(){
 const panel=$('decisionReview');panel.replaceChildren();panel.hidden=true;
}
$('vEditor').addEventListener('input',clearDecisionReview);
function vMode(edit){
 clearDecisionReview();
 $('vEditor').hidden=!edit;$('vList').hidden=edit;
 $('vNew').hidden=edit;$('vPull').hidden=edit||vaultKey!==(chatKey||null);
 $('vMsg').textContent='';
 (edit?$('vTitle'):$('vQuery')).focus();
}
function vaultCall(action,extra={}){
 if(working)return;
 working=true;
 $('vault').querySelectorAll('button,input,textarea,select').forEach(el=>el.disabled=true);
 $('vMsg').textContent='İşleniyor…';
 send('tool',{action,projectKey:vaultKey,query:$('vQuery').value,filter:$('vFilter').value,...extra});
}
function switchVaultScope(key){
 $('withChats').checked=false;
 $('bundlePanel').open=false;
 const scopeName=$('scope').selectedOptions[0]?.textContent||'Genel';
 const count=chats.filter(c=>c.messages.length).length;
 $('bundleScope').textContent='Sohbet alanı: '+scopeName+' · '+count+' dolu sohbet. Diğer alanlar yedeklenmez.';
 if(vaultKey!==key){
  const fields=['vTitle','vBody','vNext','vSource'];
  if(fields.some(id=>$(id).value))vaultDrafts.set(vaultKey,Object.fromEntries([...fields,'vKind'].map(id=>[id,$(id).value])));
  $('vEditor').reset();
  for(const [id,value] of Object.entries(vaultDrafts.get(key)||{}))$(id).value=value;
  vaultDrafts.delete(key);vaultKey=key;
  $('vQuery').value='';$('vFilter').value='all';
 }
 $('vaultTitle').textContent=key?'Proje kasası · '+folder:'İkinci beyin';
 $('vaultTitle').title=key?projectPath:'';
 for(const id of ['vChoose','vHome','vRestore','bundlePanel'])$(id).hidden=!!key;
 $('vRows').replaceChildren();$('vSummary').textContent='';$('vRoot').textContent='';
 $('vPrev').hidden=$('vNextPage').hidden=true;
}
function openVault(key,filter){
 if(job||busy||working)return note('Önce geçerli işlemi tamamla.');
 switchVaultScope(key);
 if(filter){$('vQuery').value='';$('vFilter').value=filter}
 page='vault';$('vault').showModal();vMode(false);vaultCall('vault');
}
$('brain').onclick=()=>openVault(null);
$('projectVault').onclick=()=>{if(projectKey&&!working){$('tools').close();openVault(projectKey)}};
$('vault').oncancel=e=>{if(working)e.preventDefault()};
$('vaultClose').onclick=()=>$('vault').close();
$('vNew').onclick=()=>vMode(true);
$('vBack').onclick=()=>vMode(false);
$('vSearch').onclick=$('vFilter').onchange=()=>vaultCall('vault');
document.querySelectorAll('[data-resume]').forEach(el=>el.onclick=()=>{
 if(chatKey&&chatKey!==projectKey)return note('Önce Dosyalarda ara üzerinden proje klasörünü yeniden seç.');
 openVault(chatKey||null,el.dataset.resume)
});
$('bundle').onclick=()=>{
 const scope=Object.fromEntries(['withVault','withNotes','withChats','withSettings'].map(id=>[id,$(id).checked]));
 if(!Object.values(scope).some(Boolean))return $('vMsg').textContent='Yedeklemek için en az bir bölüm seç.';
 const sessions=scope.withChats?chats.filter(c=>c.messages.length).map(c=>({version:1,model:c.model||$('model').value,messages:c.messages})):[];
 if(scope.withChats&&(!sessions.length||sessions.length>100))return $('vMsg').textContent='Bu alanda 1 ile 100 arasında dolu sohbet olmalı.';
 vaultCall('bundle',{...scope,sessions,encrypted:$('protectedBackup').checked,dark:$('theme').checked,fast:$('fast').ariaPressed==='true'})
};
$('unbundle').onclick=()=>vaultCall('unbundle');
$('vBackup').onclick=()=>vaultCall('vaultBackup');
$('vRestore').onclick=()=>{$('vFilter').value='all';$('vQuery').value='';vaultCall('vaultRestore')};
$('vQuery').onkeydown=e=>{if(e.key==='Enter')vaultCall('vault')};
for(const [id,action] of [['vChoose','chooseVault'],['vHome','homeVault']])$(id).onclick=()=>{
 $('vQuery').value='';$('vFilter').value='all';vaultCall(action)
};
$('vPull').onclick=()=>prepareRecord(current.messages.findLast(m=>m.role==='assistant'),'session');
function prepareRecord(last,kind){
 if(!last)return $('vMsg').textContent='Önce bir sohbet yanıtı oluştur.';
 if(['vBody','vTitle','vNext','vSource'].some(k=>$(k).value)){vMode(true);$('vMsg').textContent='Mevcut taslağın korundu.';return}
 $('vKind').value=kind;$('vBody').value=textPrefix(last.content,16000);
 $('vTitle').value=textPrefix(current.messages[0]?.content||'Oturum',100);
 $('vSource').value='EminHub · '+(current.model||'Yerel sohbet');vMode(true);
 $('vMsg').textContent=last.content.length>16000?'İlk 16.000 karakter alındı. Kaydetmeden önce incele.':'Yanıtı kontrol et ve sonraki adımı ekle.';
};
$('vEditor').onsubmit=e=>{
 e.preventDefault();$('vQuery').value='';$('vFilter').value='all';
 vaultCall('capture',{title:$('vTitle').value,kind:$('vKind').value,body:$('vBody').value,source:$('vSource').value,next:$('vNext').value})
};
function vaultResult(v,error){
 $('vault').querySelectorAll('button,input,textarea,select').forEach(el=>el.disabled=false);
 $('vMsg').textContent=error||'';
 if(!v)return;
 if(v.relatedDecisions){
  $('vMsg').textContent='Aynı başlıklı kararlar var. İçerikleri karşılaştır ve kaydetme kararını ver.';
  const list=$('decisionReview');list.replaceChildren();list.hidden=false;
  for(const row of v.relatedDecisions){
   const pre=document.createElement('pre');pre.textContent=row.path+'\n'+row.body;list.append(pre)
  }
  const confirm=document.createElement('button');confirm.type='button';
  confirm.textContent='İnceledim, yeni karar olarak kaydet';
  const fields=['vTitle','vKind','vBody','vSource','vNext'];
  const snapshot=fields.map(id=>$(id).value);
  confirm.onclick=()=>{
   const same=fields.every((id,i)=>$(id).value===snapshot[i]);
   vaultCall('capture',{title:$('vTitle').value,kind:$('vKind').value,body:$('vBody').value,source:$('vSource').value,next:$('vNext').value,reviewToken:same?v.reviewToken:null});
  };
  list.append(confirm);confirm.focus();return
 }
 if(v.archive){
  $('vMsg').textContent=v.archive;
  if(v.settings){$('theme').checked=v.settings.dark;$('theme').onchange();$('fast').ariaPressed=String(v.settings.fast)}
  return;
 }
 if(v.backed){$('vMsg').textContent=v.backed+' Markdown dosyası yedeklendi.';return}
 $('vPrev').hidden=!v.offset;$('vNextPage').hidden=v.offset+50>=v.matched;
 $('vPrev').onclick=()=>vaultCall('vault',{offset:Math.max(0,v.offset-50)});
 $('vNextPage').onclick=()=>vaultCall('vault',{offset:v.offset+50});
 if(v.captured){$('vEditor').reset();vMode(false);$('vMsg').textContent='Kaydedildi · '+v.captured}
 $('vRoot').textContent=v.root;if(!vaultKey&&$('rememberVault').checked)remember();
 $('vSummary').textContent=v.count+' kayıt   ·   '+v.tasks+' açık görev   ·   '+v.matched+' sonuç'+(v.matched>50?' ('+(v.offset+1)+'–'+(v.offset+v.rows.length)+')':'')+(v.skipped?'   ·   '+v.skipped+' okunamadı':'');
 const rows=$('vRows');rows.replaceChildren();
 if(!v.rows.length)rows.textContent=v.count?'Filtreyle eşleşen kayıt yok.':'İlk kararını, görevini veya kaynak bağlantını kaydet. Kayıtların seçili klasörde Markdown dosyaları olarak kalır.';
 for(const row of v.rows){
  const details=document.createElement('details');
  const child=(tag,text)=>{const el=document.createElement(tag);el.textContent=text;details.append(el);return el};
  const category={task:row.done?'Tamamlandı':'Açık görev',note:'Not',inbox:'Gelen kutusu',session:'Oturum',decision:'Karar'}[row.kind];
  child('summary',category+'   ·   '+row.title);
  child('small',row.path);child('pre',row.body);
  if(!$('board').hidden){
   child('button','Proje kaynağına ilk 500 karakteri ekle').onclick=()=>studioBoard.cite(row.path+'\n'+textPrefix(row.body,500),'vault')
  }else child('button','Kaynağıyla taslağa ekle').onclick=()=>{
   if(vaultKey&&chatKey!==vaultKey){$('vMsg').textContent='Önce bu projenin sohbet alanına geç.';return}
   const text=current.draft+'\n\nKaynak: '+row.path+'\n'+row.body;
   if(text.length>8192){$('vMsg').textContent='Taslak 8192 karakteri aşıyor. Gerekli bölümü kopyala.';return}
   $('vault').close();current.draft=text;render();if($('recoverDraft').checked)remember();$('input').focus()
  };
  if(row.kind==='task'&&!row.done)child('button','Tamamlandı olarak işaretle').onclick=()=>vaultCall('complete',{path:row.path,hash:row.hash});
  rows.append(details)
 }
}
