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
 if(v.type==='codeSaved')note('Kod yeni dosyaya kaydedildi.');
 if(v.type==='saved')note('Sohbet kaydedildi.');
 if(v.error)note(v.error)
};
$('gpu').onclick=()=>{$('gpu').disabled=true;send('hardware')};
function restoreSession(v){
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
}
function requestClose(){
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
}
