// Keep task traffic independent of chat, vault and generic tool replies.
let productionPlan=null,clipURL,rendering=false;
const productionNames={report:'İnceleme ve CSV',game:'Orbit oyunu',movie:'Orbit videosu',channel:'Orbit yayın taslağı',code:'Rust satır özeti'};
$('prepareJob').onclick=()=>requestTask('prepare');
function showDelivery(value){
 const panel=$('deliveries'),job=taskId;
 const button=(label,click)=>{const el=document.createElement('button');el.type='button';el.textContent=label;el.onclick=click;panel.append(el);return el};
 for(const file of value.outputs||[]){
  const details=document.createElement('details'),title=document.createElement('summary'),pre=document.createElement('pre');
  title.textContent=file.name+' · Önizle';
  pre.textContent=file.text;
  pre.style.cssText='white-space:pre-wrap;max-height:180px;overflow:auto';
  details.append(title,pre);panel.append(details);
  button(file.name+' kaydet',()=>send('deliver',{projectKey,job,name:file.name,hash:file.hash}));
 }
 if(value.outputs?.length&&['movie','channel'].includes(value.kind)){
  const note=document.createElement('p');note.textContent='Şablon hazır. Video her açılışta yeniden üretilir. Kaydetmediğin video korunmaz.';panel.append(note);
  const render=button('Videoyu oluştur',async()=>{
   if(rendering)return;
   rendering=true;render.disabled=true;
   const c=document.createElement('canvas');c.width=640;c.height=360;c.style.width='100%';panel.append(c);
   try{
    const result=await studioClip(c);
    if(!c.isConnected||job!==taskId)return;
    if(result.width!==640||result.height!==360||result.pulses.length!==3||result.duration<1.5||result.duration>3)throw Error();
    const bytes=Uint8Array.from(atob(result.data),s=>s.charCodeAt(0));
    const v=document.createElement('video');v.controls=true;v.style.width='100%';
    v.src=clipURL=URL.createObjectURL(new Blob([bytes],{type:'video/webm'}));panel.append(v);
    button('orbit.webm kaydet',()=>send('deliver',{projectKey,job,name:'orbit.webm',clip:Array.from(bytes)}));
    taskState('640 × 360 · '+result.duration.toFixed(2)+' sn · üç ton doğrulandı.');
   }catch{if(c.isConnected){taskState('Video üretilemedi. Tekrar deneyebilirsin.');render.disabled=false}}
   finally{rendering=false;c.remove()}
  });
 }
}
function clearDelivery(){
 $('deliveries').replaceChildren();$('makePanel').hidden=true;
 if(clipURL)URL.revokeObjectURL(clipURL);clipURL=null;
}
let taskId='';
let taskRevision=null,taskPhase=null;
let taskBefore, taskNext;
for(const name of ['taskFirst','taskOlder','taskFilter']){
 const el=$(name);
 el[name==='taskFilter'?'onchange':'onclick']=()=>{
  if(taskPending)return;
  taskBefore=name==='taskOlder'?taskNext:undefined;
  requestTask('load');
 };
}
let taskSequence=0, taskPending=null, taskVersion=null, taskScope=null;
function taskState(message){
 $('taskStatus').textContent=message;
 const resume=['ready','paused'].includes(taskPhase);
 const scanning=['scan','resume','finish'].includes(taskPending?.action);
 $('scanTask').hidden=false;
 for(const name of ['taskFilter','taskFirst','taskOlder'])$(name).disabled=!!taskPending;
 $('taskHistory').disabled=!!taskPending;
 $('scanTask').textContent='Yeni arama';
 $('scanTask').disabled=!!taskPending||taskVersion===null||!['none','completed','failed','cancelled','paused','ready'].includes(taskPhase);
 $('resumeTask').hidden=$('discardTask').hidden=!resume||!!taskPending;
 $('pauseTask').hidden=!scanning;
 $('loadTask').disabled=!!taskPending;
 $('stopTask').hidden=!scanning;
 $('taskQuery').readOnly=!!taskPending;
}
function requestTask(action){
 if(taskPending||!projectKey||projectKey!==taskScope)return;
 if(action==='resume'&&productionPlan)action='finish';
 const indices=[...$('taskRows').querySelectorAll('input:checked')].map(el=>Number(el.value));
 if(action==='prepare'&&!indices.length)return taskState('En az bir doğrulanmış satır seç.');
 const query=$('taskQuery').value.trim();
 if(['scan','resume'].includes(action)&&(taskVersion===null||!query)){ $('taskQuery').focus();return }
 clearDelivery();
 if(action!=='load'){taskBefore=undefined;$('taskFilter').value=''}
 const id=++taskSequence;
 taskPending={id,action};
 $('taskRows').replaceChildren();
 $('taskProgress').textContent='';
 taskState(action==='cancel'?'İptal ediliyor…':action!=='load'?'Yerel dosyalar taranıyor…':'Son kayıt doğrulanıyor…');
 send('researchTask',{id,action,projectKey,...(action==='prepare'?{indices,kind:$('makeKind').value}:{}),before:taskBefore,filter:$('taskFilter').value,job:action==='scan'?'':taskId,version:taskVersion,revision:taskRevision,query:['scan','resume'].includes(action)?query:''});
}
function taskReply({id,value,error}){
 if(taskPending?.id!==id)return;
 taskPending=null;
 taskVersion=null;taskPhase=null;
 if(! $('taskDialog').open||projectKey!==taskScope)return;
 if(error||value?.projectKey!==taskScope){
  $('taskActive').textContent='Durumu yenilemek için son kaydı denetle.';
  $('taskProgress').textContent='';
  return taskState(error||'Proje değişti. Yeniden aç.');
 }
 taskVersion=value.version;
 const p=value.progress;
 taskId=p.job;productionPlan=p.plan;
 $('resumeTask').textContent=p.plan?'Planı çalıştır':'Devam et';
 $('taskRoute').textContent=(p.job?'Sağlayıcı · '+p.provider+' · ':'')+(p.plan?'Yerel şablon · '+productionNames[p.plan]:value.recommendation)+(value.codexInstalled?' Codex CLI bulundu':' Codex CLI bulunamadı')+' · oturum ve kota bilinmiyor · dış çağrı kapalı. '+' '+(value.agyAvailable?'agy bulundu, doğrulanmadı.':'agy kullanılamıyor.');
 taskRevision=p.revision;taskPhase=p.state;
 const states={none:'Henüz görev yok',ready:'Hazır',running:'Çalışıyor',paused:'Duraklatıldı',waiting_approval:'Onay bekliyor',waiting_resource:'Kaynak bekliyor',verifying:'Doğrulanıyor',completed:'Tamamlandı',failed:'Başarısız',cancelled:'İptal edildi',uncertain:'Sonucu belirsiz'};
 const history=$('taskHistory');
 history.replaceChildren();
 for(const j of p.jobs){
  const label=(productionNames[j.provider]||'Arama')+' · '+j.id.slice(0,8)+' · '+(states[j.state]||'Bilinmiyor')+' · '+new Date(j.updated*1000).toLocaleString('tr-TR');
  history.add(new Option(label,j.id,false,j.id===taskId));
 }
 if(!p.jobs.length)history.add(new Option('Henüz kayıt yok',''));
 taskNext=p.nextBefore;
 $('taskOlder').hidden=!taskNext;
 $('taskFirst').hidden=!taskBefore;
 if(p.jobs.length&&!p.jobs.some(j=>j.id===taskId))history.add(new Option('Kayıt seç · açık görev '+taskId.slice(0,8),'',true,true),0);
 const active=p.active?{id:p.active}:null;
 $('taskActive').textContent=active?'Çalışan görev · '+active.id.slice(0,8):'Çalışan görev yok';
 const reason={interrupted:'Kesinti sonrası ilerleme korundu.',changed:'Kaynak değişti. Yeni arama başlat.',user:'Kullanıcı isteği.',read:'Okuma başarısız.'};
 const operation=p.operation==='resume'?'Devam işlemi · ':p.operation==='load'&&p.job?'Kayıt açıldı · ':'';
 $('taskProgress').textContent=(p.job?p.job.slice(0,8)+' · ':'')+operation+(states[p.state]||'Durum bilinmiyor')+' · '+p.files+(p.plan?' kaynak satırı':' dosya')+(p.line?' · son satır '+p.line:'')+' '+(reason[p.reason]||'');
 if(p.plan&&['ready','paused'].includes(p.state)){
  $('taskProgress').textContent+=' · '+productionNames[p.plan]+' · kaynak görev '+p.parent.slice(0,8);
  return taskState('Seçili kaynaklar yeniden doğrulanacak. Dosya kaydetmek için ayrıca klasör seçmen gerekir.');
 }
 showDelivery(value);
 const resultVersion=p.resultVersion??taskVersion;
 if(!resultVersion)return taskState('Bu görev için tamamlanmış sonuç yok.');
 const status={current:'Doğrulandı',changed:'Dosya değişti',missing:'Dosya bulunamadı',blocked:'Erişim engellendi'};
 let stale=0;
 for(const row of value.rows){
  const li=document.createElement('li'), hash=document.createElement('small');
  if(row.status!=='current')stale++;
  li.textContent=value.project+' · '+row.path+' · satır '+row.line+' — '+status[row.status];
  if(row.status==='current')li.append('\n'+row.excerpt);
  hash.textContent='SHA-256 · '+row.sha256;
  if(row.status==='current'&&p.state==='completed'&&!value.kind){
   const pick=document.createElement('input');pick.type='checkbox';pick.checked=true;pick.value=String(value.rows.indexOf(row));pick.setAttribute('aria-label',row.path+' satır '+row.line);pick.style.width='auto';li.prepend(pick);
   $('makePanel').hidden=false;
  }
  li.append(hash);
  $('taskRows').append(li);
 }
 taskState((p.state==='completed'?'Doğrulanan kayıt ':'Önceki tamamlanan kayıt ')+resultVersion+' · '+value.scanned+' dosya · '+value.rows.length+' kayıtlı eşleşme · '+stale+' geçersiz. '+
  (value.limited?'Tarama eksik. Başka eşleşmeler olabilir.':'Kayıt anındaki izinli kapsam tarandı.')+' Yeni dosyalar için yeniden ara.');
}
function taskTick({id,value:p}){
 if(taskPending?.id!==id||projectKey!==taskScope||!$('taskDialog').open)return;
 $('taskActive').textContent='Çalışan görev · '+p.job.slice(0,8)+' · local.text';
 $('taskProgress').textContent=(p.state==='verifying'?'Doğrulanıyor':'Çalışıyor')+
  ' · son kesinleşen ilerleme '+p.files+(p.plan?' kaynak satırı':' dosya')+(p.line?' · satır '+p.line:'');
}
$('openTask').onclick=()=>{
 if(!projectKey||working||$('openTask').hidden)return;
 if(taskScope!==projectKey)$('taskQuery').value='';
 taskBefore=taskNext=undefined;$('taskFilter').value='';$('taskFirst').hidden=$('taskOlder').hidden=true;
 taskScope=projectKey;taskId='';$('taskHistory').replaceChildren();$('taskRoute').textContent='';$('taskActive').textContent='';
 taskVersion=null;
 $('taskProject').textContent=projectPath;
 $('taskDialog').showModal();
 requestTask('load');
 $('taskQuery').focus();
};
$('taskHistory').onchange=()=>{taskId=$('taskHistory').value;$('taskQuery').value='';requestTask('load')};
$('taskForm').onsubmit=e=>{e.preventDefault();requestTask('scan')};
$('loadTask').onclick=()=>requestTask('load');
$('resumeTask').onclick=()=>requestTask('resume');
$('discardTask').onclick=()=>requestTask('cancel');
$('pauseTask').onclick=()=>{if(taskPending){send('taskPause',{id:taskPending.id});taskState('İlerleme kaydediliyor…')}};
function cancelTask(){
 if(!taskPending)return;
 send('taskCancel',{id:taskPending.id});
 taskState('İptal istendi. Kesinleşmiş kayıt korunacak.');
}
$('stopTask').onclick=cancelTask;
$('taskDialog').onclose=()=>{
 clearDelivery();
 if(taskPending)send('taskPause',{id:taskPending.id});
 taskPending=null;
 $('taskRows').replaceChildren();
};
$('closeTask').onclick=()=>$('taskDialog').close();
