'use strict';
const state={studioBoard:null,current:null,job:null,online:false,busy:false,working:false,closingTicket:0,recoveryReady:false,closePending:false};
const $=id=>document.getElementById(id);
const ipcPending=new Set();
let ipcSequence=0;
window.ipcAck=ticket=>ipcPending.delete(ticket);
function send(cmd,data={}){
 const number=n=>Number.isSafeInteger(n)&&n>=0?String(n):'', word=s=>typeof s==='string'&&/^[A-Za-z0-9_-]{1,32}$/.test(s)?s:'';
 const reject=()=>{
  const type=({send:'done',researchTask:'researchTask',deliver:'delivery',freeAI:'freeAI',board:'board',tool:'tool',models:'models',start:'models',hardware:'hardware',remember:'recovery',resume:'recovery'})[cmd]||'error';
  const message='IPC kuyruğu dolu. Biraz sonra yeniden dene.';
  queueMicrotask(()=>window.receive({type,cmd,code:'busy',id:data.id,ticket:data.ticket,action:data.action,job:data.job,name:data.name,ok:false,error:message,message}))
 };
 const control=['stop','taskPause','taskCancel','exit','checked'].includes(cmd);
 if(ipcPending.size>=(control?32:24))return reject();
 const ticket=++ipcSequence;
 const header=['EH1',word(cmd),number(data.id),number(data.ticket),word(data.action),word(data.job)||number(data.job),number(ticket)].join('|');
 ipcPending.add(ticket);
 try{window.ipc.postMessage(header+'\n'+JSON.stringify({...data,cmd}))}
 catch{ipcPending.delete(ticket);reject()}
}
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
$('palette').onclick=()=>$('theme').click();
$('theme').onchange=()=>{
 const dark=$('theme').checked;document.body.classList.toggle('dark',dark);
 $('palette').innerHTML=icon(dark?'sunlight':'moon');
 send('theme',{dark});
 $('palette').title=dark?'Açık temaya geç':'Koyu temaya geç';
};
window.receive=v=>{
 if(v?.type==='freeAI')return state.studioBoard.cloudReply(v);
 if(v?.type==='board')return state.studioBoard.reply(v);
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
 if(v?.type==='recovery')return restoreSession(v);
 if(v?.type==='taskTick')return taskTick(v);
 if(v?.type==='delivery'&&v.job===taskId)return taskState(v.message);
 if(v?.type==='researchTask')return taskReply(v);
 if(v?.type==='tool')return toolResult(v);
 if(v?.type==='close')return requestClose();
 if(v?.type==='models'){
  $('start').hidden=!v.error;$('start').disabled=false;
  if(v.name){
   $('profile').textContent=v.name;
   $('greeting').textContent='Merhaba, '+v.name.split(' ')[0];
   $('initials').textContent=v.name.split(' ').slice(0,2).map(w=>w[0]).join('').toLocaleUpperCase('tr')
  }
  const names=v.names||[],prev=state.current.model||$('model').value;state.online=!!names.length;
  $('model').replaceChildren(...names.map(n=>new Option(n==='qwen3:8b'?'Qwen3 8B':n,n)));
  if(!state.online)$('model').add(new Option('Model yok',''));
  else $('model').value=names.includes(prev)?prev:names.includes('qwen3:8b')?'qwen3:8b':names[0];
  $('status').className=state.online?'online':'offline';$('status').textContent=state.online?'Yerel bağlantı':v.error?'Çevrimdışı':'Model yok';
  note(v.error?'Yerel model bağlantısı yok. Ollama’yı başlatmak için düğmeyi kullan veya Ayarlar’dan modelleri yenile.':
   !state.online?'Yerel model bulunamadı. Ollama’ya bir model ekledikten sonra Ayarlar’dan modelleri yenile.':'');return
 }
 if(v?.type==='queue'){
  if(!state.job||state.job.id!==v.id||state.job.text||state.job.waitMs!==undefined)return;
  if(v.wait_ms===null){
   state.job.el.textContent='Sırada. Önceki model işleminin bitmesi bekleniyor…';
  }else if(Number.isSafeInteger(v.wait_ms)&&v.wait_ms>=0){
   state.job.waitMs=v.wait_ms;
   state.job.el.textContent=v.wait_ms?'Yanıt hazırlanıyor… Sırada geçen süre '+v.wait_ms+' ms':'Yanıt hazırlanıyor…';
  }
  return;
 }
 if(v?.type==='chunk'||v?.type==='done'){
  if(!state.job||state.job.id!==v.id)return;
  if(v.type==='done')return finish(v.error);
  const box=$('center'),tail=box.scrollHeight-box.scrollTop-box.clientHeight<55;
  if(!state.job.text){state.job.el.textContent='';state.job.el.classList.remove('thinking')}
  state.job.text+=v.text;state.job.el.append(v.text);if(tail)bottom();return
 }
 state.busy=false;if(!v)return;
 if(v.type==='chatArchive')mergeSnapshot(v.data);
 if(v.type==='chatSaved')note(v.count+' sohbet ve taslak bu Windows hesabıyla korundu. Ekler arşive alınmadı.');
 if(v.type==='session')create(v.data);
 if(v.type==='attachment'){state.current.file=v;render();$('input').focus()}
 if(v.type==='codeSaved')note('Kod yeni dosyaya kaydedildi.');
 if(v.type==='saved')note('Sohbet kaydedildi.');
 if(v.error)note(v.error)
};
$('gpu').onclick=()=>{$('gpu').disabled=true;send('hardware')};
$('resetRecovery').onclick=()=>send('remember',{resetRecovery:true});
function restoreSession(v){
 if(v.resetRecovery){
  if(v.error){$('prefState').textContent=v.error;note(v.error);return}
  state.recoveryReady=true;$('resetRecovery').hidden=true;$('prefState').textContent='Önceki kayıt yedeklendi. Yeni oturum başlatıldı.';
  remember();return
 }
 if(v.cmd==='remember'&&v.ticket){
  if(!v.error)confirmedTicket=v.ticket;
  if(v.ticket===state.closingTicket){
   state.closingTicket=0;
   if(!v.error)return send('exit');
   $('exitStatus').textContent='Kayıt başarısız. '+v.error+' Tekrar denemek için Kapat düğmesini kullan.';
   $('discardExit').hidden=false;
   $('stay').disabled=$('leave').disabled=false;
   $('archiveBeforeExit').disabled=!!state.job||!chats.some(c=>c.messages.length||c.draft);
  }
 }
 if(v.cmd==='resume'){
  state.recoveryReady=!v.error;$('resetRecovery').hidden=!v.error;
 }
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
  if(s.enabled&&s.draft&&!state.current.draft&&!state.current.messages.length&&!state.job&&!state.busy&&!state.working){
   if(s.draftScope){
    if(s.draftScope!==projectKey)registerScope(s.draftScope,'Kurtarılan proje · '+s.draftScope.slice(0,8));
    state.recoveryReady=false;switchChatScope(s.draftScope);state.recoveryReady=true;
   }
   state.current.draft=s.draft;render();note('Yerel taslak kurtarıldı.')
  }
  const warning=[s.warning,s.projectWarning].filter(Boolean).join(' ');
  if(warning){$('prefState').textContent=warning;note(warning)}
 }
}
function requestClose(){
 if(state.closingTicket)return;
 $('discardExit').hidden=true;$('exitStatus').textContent='';
 if(state.busy||state.working){
  const msg='İşlem sürüyor. Tamamlanınca pencereyi tekrar kapatabilirsin.';
  if($('vault').open)$('vMsg').textContent=msg;else if($('tools').open)$('toolInfo').textContent=msg;else note(msg);
  return;
 }
 if(state.studioBoard.pending())return;
 if(state.closePending)return;
 if(state.studioBoard.protecting()){
  state.closePending=true;
  state.studioBoard.flushDraft().then(ok=>{
   state.closePending=false;
   if(ok)requestClose();else note('Taslak korunamadı. Kapatmadan önce yeniden dene.')
  });
  return
 }
 const others=otherScopeCount();
 if(state.studioBoard.dirty())$('exitStatus').textContent='Proje taslağı veya AI yanıtı kaydedilmedi. Sohbet arşivine dahil edilmez.';
 const formDraft=[...document.querySelectorAll('[data-dirty-watch]')].some(el=>el.value);
 if(!state.studioBoard.dirty()&&!others&&!chats.some(c=>c.draft||c.messages.length||c.file)&&!vaultDrafts.size&&!editDrafts.size&&!formDraft)return exitAfterSave();
 if(others)$('exitStatus').textContent=others+' diğer alanda açık çalışma var. Arşiv yalnızca seçili alanı kapsar.';
 if($('prefs').open)$('prefs').close();
 $('archiveBeforeExit').disabled=!!state.job||!chats.some(c=>c.messages.length||c.draft);
 if(!$('exit').open)$('exit').showModal();
}
