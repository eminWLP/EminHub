// Run only with --self-test. No existing conversations or files are used.
const timings={};
let originalJob,productIndex=0;
const products=['report','code','game','channel','movie'];
const verify=ok=>{
 if(!ok)timings.failure=new Error().stack?.split('\n')[2]?.match(/(\d+:\d+)\)?$/)?.[1]||'unknown';
 send('checked',{ok,timings:{...timings,stage}})
};
// Check legacy media independently of the coding interface.
async function checkClip(){
 const c=document.createElement('canvas');c.width=640;c.height=360;
 try{
  const r=await studioClip(c);
  timings.video=[r.width,r.height,r.duration,r.pulses];
  if(r.width!==640||r.height!==360||r.pulses.length!==3||r.duration<1.5||r.duration>3)return verify(false);
  stage=952;
  send('deliver',{projectKey,job:taskId,name:'orbit.webm',clip:Array.from(atob(r.data),s=>s.charCodeAt(0))});
 }catch{verify(false)}
}
let sentAt,attempt;
const handle=window.receive;
let started=false,stage=0,cancelled=false,sawQueue=false,creditChecked=false;
window.receive=v=>{
 try {
  handle(v);
  if(v?.type==='delivery'){
   if(!v.ok||v.job!==taskId){timings.output=productIndex;timings.match=v.job===taskId;return verify(false)}
   if(stage===951){
    if(v.name!==['kanit.csv','summary.rs','orbit.html','taslak.txt','orbit.vtt'][productIndex])return verify(false);
    timings[products[productIndex]]=true;
    if(++productIndex<products.length){
     stage=96;
     $('taskHistory').value=originalJob;
     $('taskHistory').dispatchEvent(new Event('change'));
     return;
    }
    checkClip();
   }else if(stage===952){
    if(v.name!=='orbit.webm')return verify(false);
    timings.clip=true;
    stage=97;
    $('loadTask').click();
   }else return verify(false);
   return;
  }
  if(v?.type==='taskFixture'){
   setProject({...v.value,rows:[{path:'sample.md'}]});
   codingMode(true);
   if($('codeBar').hidden||$('codePath').hidden||$('makeKind'))return verify(false);
   stage='codeRead';
   $('codePath').value='sample.md';
   $('codePath').dispatchEvent(new Event('change'));
   return;
  }
  if(v?.type==='tool'&&stage==='codeRead'){
   if(state.current.file?.name!=='sample.md'||!state.current.file.text.includes('Umurlu'))return verify(false);
   const fence=String.fromCharCode(96).repeat(3);
   state.current.draft='Başlığı düzenle';
   state.job={text:fence+'md\nYeni başlık\nUmurlu\n'+fence};
   finish();
   if(JSON.stringify(chatSnapshot()).includes(v.value.hash))return verify(false);
   stage='codeReview';
   $('messages').querySelector('.codeBlock button:last-child').click();
   if(!$('tools').open)return verify(false);
   return;
  }
  if(v?.type==='tool'&&stage==='codeReview'){
   if(!$('editApply')||!$('results').textContent.includes('Yeni başlık'))return verify(false);
   $('dismiss').click();codingMode(false);
   timings.code_review=true;stage=7;
   $('openTask').click();
   if(!$('taskDialog').open||document.activeElement!==$('taskQuery'))return verify(false);
   return;
  }
  if(v?.type==='researchTask'){
   if(stage===10){
    timings.task_cancel=v.error?'before_start':taskPhase;
    return verify(v.error? v.error.includes('iptal')&&!$('taskRows').children.length : taskPhase==='cancelled'&&taskVersion===2+products.length);
   }
   if(v.error||taskPending||$('taskDialog').scrollWidth>$('taskDialog').clientWidth+1)return verify(false);
   if(stage===7){
    if(taskVersion!==0||!$('taskHistoryBox').matches('details:not([open])'))return verify(false);
    stage=71;
    $('taskQuery').value='umurlu';
    $('taskForm').requestSubmit();
    $('pauseTask').click();
   }else if(stage===71){
    if(taskPhase!=='paused'||$('resumeTask').hidden||taskVersion!==0)return verify(false);
    stage=72;
    $('loadTask').click();
   }else if(stage===72){
    if(taskPhase!=='paused'||!$('taskProgress').textContent.includes('Duraklatıldı'))return verify(false);
    stage=8;
    $('resumeTask').click();
   }else if(stage===8){
    if(taskVersion!==1||taskPhase!=='completed'||!$('taskRows').textContent.includes('sample.md'))return verify(false);
    const picks=$('taskRows').querySelectorAll('input:checked');
    if(!picks.length||$('prepareJob').disabled)return verify(false);
    for(const pick of picks)pick.click();
    if(!$('prepareJob').disabled)return verify(false);
    picks[0].click();
    if($('prepareJob').disabled)return verify(false);
    timings.task_resume=true;
    stage=9;
    $('taskDialog').addEventListener('close',()=>$('openTask').click(),{once:true});
    $('closeTask').click();
   }else if(stage===9){
    const text=$('taskRows').textContent;
    if(taskVersion!==1||!text.includes('Umurlu')||!text.includes('SHA-256')||!text.includes('satır 2'))return verify(false);
    stage=91;
    $('taskQuery').value='başlık';
    $('taskForm').requestSubmit();
   }else if(stage===91){
    if(taskVersion!==2||$('taskHistory').options.length!==2||!$('taskRows').textContent.includes('Başlık'))return verify(false);
    stage=911;
    $('taskFilter').value='paused';
    $('taskFilter').dispatchEvent(new Event('change'));
   }else if(stage===911){
    if($('taskHistory').options.length!==1||$('taskHistory').value!==''||!$('taskRoute').textContent.includes('kota bilinmiyor'))return verify(false);
    stage=912;
    $('taskFilter').value='';
    $('taskFilter').dispatchEvent(new Event('change'));
   }else if(stage===912){
    if($('taskHistory').options.length!==2)return verify(false);
    timings.history_filter=true;
    stage=92;
    $('taskHistory').selectedIndex=1;
    $('taskHistory').dispatchEvent(new Event('change'));
   }else if(stage===92){
    if(!$('taskRows').textContent.includes('Umurlu')||!$('taskProgress').textContent.includes('Kayıt açıldı'))return verify(false);
    timings.task_history=true;
    originalJob=taskId;
    stage=93;
    $('prepareJob').click();
   }else if(stage===93){
    if(taskPhase!=='paused'||productionPlan!==products[productIndex])return verify(false);
    stage=94;
    $('loadTask').click();
   }else if(stage===94){
    if(taskPhase!=='paused'||$('resumeTask').hidden)return verify(false);
    stage=95;
    $('resumeTask').click();
   }else if(stage===95){
    const kind=products[productIndex];
    if(kind==='report'&&!v.value.outputs.some(f=>f.name==='inceleme.html'&&f.text.includes('Umurlu')))return verify(false);
    if(taskPhase!=='completed'||!$('deliveries').querySelector('details')||!v.value.outputs?.length)return verify(false);
    stage=951;
    const file=['kanit.csv','summary.rs','orbit.html','taslak.txt','orbit.vtt'][productIndex];
    const save=Array.from($('deliveries').querySelectorAll('button')).find(b=>b.textContent.startsWith(file+' '));
    if(!save)return verify(false);
    save.focus();
    if(document.activeElement!==save)return verify(false);
    save.click();
   }else if(stage===96){
    if(taskId!==originalJob||$('makePanel').hidden)return verify(false);
    stage=93;
    requestTask('prepare',products[productIndex]);
   }else if(stage===97){
    if(!v.value.outputs.length)return verify(false);
    stage=10;
    $('taskQuery').value='umurlu';
    $('taskForm').requestSubmit();
    if($('stopTask').hidden||$('taskRows').children.length)return verify(false);
    $('stopTask').click();
   }
   return;
  }
  if(v?.type==='models'&&!started){
   if(!creditChecked){
    creditChecked=true;
    const receive=window.receive,replies=[],credits=Array.from({length:24},(_,i)=>-i-1);
    credits.forEach(id=>ipcPending.add(id));
    window.receive=reply=>replies.push(reply);
    for(let id=1;id<=1000;id++)send('send',{id});
    credits.forEach(id=>ipcPending.delete(id));
    queueMicrotask(()=>{
     window.receive=receive;
     if(replies.length!==1000||replies.some((r,i)=>r.id!==i+1||r.code!=='busy'||r.type!=='done'))return verify(false);
     timings.ipc_burst=true;receive(v);
    });
    return;
   }
   started=true;
   if(!$('board').hidden||state.current.coding||$('extras').open)return verify(false);
   $('settings').click();if(!$('prefs').open)return verify(false);
   $('close').click();if($('prefs').open)return verify(false);
   $('vNext').value='Kapanış taslağı';requestClose();
   if(!$('exit').open)return verify(false);
   $('stay').click();$('vNext').value='';
   for(const [id,labels] of [['chatMode','Oluştur|Öğren|Keşfet'],['workMode','Oluştur|Hata ayıkla|Yayınla']]){
    $(id).click();
    const actions=[...$('prompts').querySelectorAll('button')].filter(b=>b.offsetWidth);
    if(actions.map(b=>b.textContent).join('|')!==labels||$(id).ariaPressed!=='true')return verify(false);
    for(const b of actions){
     b.click();
     if(!state.current.draft||state.job||document.activeElement!==$('input'))return verify(false);
     $('input').value='';$('input').dispatchEvent(new Event('input'));
    }
    if($('send').getBoundingClientRect().right>innerWidth+1)return verify(false);
   }
   $('chatMode').click();
   if(!liveTest)timings.startup_ms=v.startup_ms;
   if($('studioVersion').textContent!==expectedVersion)return verify(false);
   for(const limit of [70,100,160,500,8192,16000]){
    const prefix='ğ'.repeat(limit-1);
    if(textPrefix(prefix+'🎥',limit)!==prefix||
       textPrefix(prefix+'🎥a',limit+1)!==prefix+'🎥')return verify(false);
   }
   $('vBody').value='Genel taslak';
   switchVaultScope('test-A');
   if($('vBody').value||!$('bundlePanel').hidden)return verify(false);
   $('vBody').value='Proje taslağı';switchVaultScope('test-B');
   if($('vBody').value)return verify(false);
   switchVaultScope('test-A');
   if($('vBody').value!=='Proje taslağı')return verify(false);
   $('vEditor').reset();switchVaultScope(null);
   if($('vBody').value!=='Genel taslak'||$('bundlePanel').hidden||vaultDrafts.size)return verify(false);
   $('vEditor').reset();
   if($('input').offsetWidth<180||$('prompts').querySelectorAll('button:not([hidden])').length<3||document.body.scrollWidth>innerWidth)return verify(false);
   if($('more').getBoundingClientRect().right>innerWidth+1||$('send').getBoundingClientRect().bottom>innerHeight+1)return verify(false);
   $('palette').click();if(!document.body.classList.contains('dark'))return verify(false);
   $('palette').click();if(document.body.classList.contains('dark'))return verify(false);
   $('research').click();
   if($('searchModes').hidden||$('editBox').open||$('webBox').open)return verify(false);
   setProject({projectKey:'A',projectPath:'A'});$('paths').value='a.txt';
   state.current.draft='A mesajı';state.current.file={name:'A.txt',text:'A içeriği'};
   const projectSnapshot=chatSnapshot();
   if(projectSnapshot.scope!=='A'||projectSnapshot.version!==2)return verify(false);
   switchVaultScope(null);
   if(!$('bundleScope').textContent.includes('A · 0'))return verify(false);
   $('withChats').checked=true;
   $('bundlePanel').open=true;
   switchVaultScope(null);
   if($('withChats').checked||$('bundlePanel').open)return verify(false);
   $('withChats').checked=true;
   $('goal').value='A görevi';$('shareable').checked=true;
   setProject({projectKey:'B',projectPath:'B'});
   if($('paths').value||state.current.draft||state.current.file||$('goal').value||$('shareable').checked||chatSnapshot().chats.length)return verify(false);
   if(otherScopeCount()!==1||$('withChats').checked){
    timings.scope=[otherScopeCount(),$('withChats').checked,...[...chatScopes.values()].map(s=>[s.chats.length,!!s.current.draft,!!s.current.file,...handoffFields.slice(0,5).map(k=>!!s.handoff[k])])];
    return verify(false)
   }
   const returnStart=performance.now();
   setProject({projectKey:'A',projectPath:'A'});
   timings.project_switch_ms=Math.round((performance.now()-returnStart)*100)/100;
   if($('paths').value!=='a.txt'||editDrafts.size)return verify(false);
   if(state.current.draft!=='A mesajı'||state.current.file?.name!=='A.txt'||$('goal').value!=='A görevi'||$('shareable').checked)return verify(false);
   switchChatScope('');
   if(state.current.draft||state.current.file||$('goal').value||document.body.scrollWidth>innerWidth)return verify(false);
   state.current.draft='Genel metin';
   updateScopeNotice();
   if($('scopeNotice').hidden)return verify(false);
   const fixture={rows:[{path:'first.md',line:1,text:'Bir'},{path:'second.md',line:2,text:'İki'}]};
   toolResult({value:fixture});
   const hits=$('results').querySelectorAll('[data-search-hit]');
   if(hits.length!==2||$(hits[1].getAttribute('aria-describedby'))?.textContent!=='İki')return verify(false);
   const arrow=(node,key)=>node.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
   arrow($('term'),'ArrowDown');
   if(document.activeElement!==hits[0])return verify(false);
   arrow(hits[0],'ArrowDown');
   if(document.activeElement!==hits[1])return verify(false);
   arrow(hits[1],'ArrowUp');arrow(hits[0],'ArrowUp');
   if(document.activeElement!==$('term'))return verify(false);
   for(const id of ['term','searchMode','ranked']){
    toolResult({value:fixture});
    $(id).dispatchEvent(new Event('input',{bubbles:true}));
    if($('results').childElementCount)return verify(false);
   }
   toolResult({value:fixture});
   toolResult({error:'Arama yapılamadı'});
   if($('results').childElementCount||$('toolInfo').textContent!=='Arama yapılamadı')return verify(false);
   toolResult({value:{rows:[{path:'note.md',line:1,text:'Alıntı'}],searchLimited:true}});
   if(!$('toolInfo').textContent.includes('sınırda durdu'))return verify(false);
   const quote=$('results').querySelector('button');
   quote.click();
   if(state.current.draft!=='Genel metin'||!$('tools').open)return verify(false);
   const joinStart=performance.now();
   $('joinProject').click();
   timings.join_project_ms=Math.round((performance.now()-joinStart)*100)/100;
   if(chatKey!=='A'||!$('scopeNotice').hidden||!quote.isConnected||state.current.file?.name!=='A.txt')return verify(false);
   switchChatScope('');
   if(state.current.draft!=='Genel metin'||state.current.file)return verify(false);
   state.current.draft='';
   handle({type:'chatArchive',data:projectSnapshot});
   if(chatKey!=='A'||state.current.draft!=='A mesajı'||state.current.file)return verify(false);
   switchChatScope('');
   $('paths').value='';projectKey=null;projectPath='';
   toolResult({value:{recoveryFiles:[{path:'rapor.md',copy:'1.txt',status:'Farklı',before:'<img src=x>'}]}});
   if(!$('recoverSave')||$('results').querySelector('img')||$('editApply'))return verify(false);
   $('dismiss').click();
   const sample=document.createElement('div');
   formatted(sample,'## Başlık\\n**Kalın** <img src=x>\\n```rust\\nfn main() {}\\n```'.replaceAll('\\n','\n'));
   if(!sample.querySelector('h3')||!sample.querySelector('strong')||!sample.querySelector('pre')||sample.querySelector('img'))return verify(false);
   document.querySelector('[data-prompt]').click();
   if(!$('input').value)return verify(false);
   $('new').click();
   if(chats.length!==2||state.current.draft)return verify(false);
   state.recoveryReady=true;
   $('recoverDraft').checked=true;
   $('input').value='Kapanış taslağı';$('input').dispatchEvent(new Event('input'));
   handle({type:'close'});$('leave').click();
   if(!state.closingTicket||pendingSave||!$('leave').disabled)return verify(false);
   handle({type:'recovery',cmd:'remember',ticket:state.closingTicket,error:'Disk dolu'});
   if(!$('exit').open||$('discardExit').hidden||$('stay').disabled||state.closingTicket)return verify(false);
   $('stay').click();$('recoverDraft').checked=false;state.recoveryReady=false;
   const previous=state.current;
   state.current.draft='İkinci taslak';state.current.file={name:'özel.txt',text:'private'};
   const snapshot=chatSnapshot();
   if(snapshot.chats.length!==2||JSON.stringify(snapshot).includes('private'))return verify(false);
   state.current.file=null;state.current.draft='Yerel düzenleme';
   handle({type:'chatArchive',data:snapshot});
   if(chats.length!==3||state.current.draft!=='İkinci taslak'||state.current.file||previous.draft!=='Yerel düzenleme')return verify(false);
   handle({type:'chatArchive',data:snapshot});
   if(chats.length!==3)return verify(false);
   state.current.messages=[{role:'user',content:'Başlangıç'},{role:'assistant',content:'Uzun bir konuşmanın sonunda İstanbul'}];
   $('search').value='istanbul';list();
   if($('history').children.length!==1||!$('history').textContent.includes('İstanbul'))return verify(false);
   $('search').value='ikinci';list();
   if(!$('history').textContent.includes('İkinci taslak'))return verify(false);
   create();
   $('settings').click();$('theme').click();$('close').click();
   if(!document.body.classList.contains('dark'))return verify(false);
   $('handoff').click();
   const sources=['changed','missing','unchanged','unavailable'].map((state,i)=>({path:'abcd'[i]+'.md',state}));
   toolResult({value:{checkpoint:{goal:'Deneme',kind:'local',done:'',remaining:'',check:''},sources,requires_review:true}});
   if(!['a.md · Değişmiş','b.md · Bulunamadı','c.md · Aynı','d.md · Okunamadı']
    .every(label=>$('results').textContent.includes(label)))return verify(false);
   $('results').querySelector('button').click();
   if($('goal').value!=='Deneme'||$('shareable').checked||$('taskPaths').value!==sources.map(s=>s.path).join('\n'))return verify(false);
   $('plan').click();
  }else if(v?.type==='tool'){
   if(v.error)return verify(false);
   if(stage===0){
    if(v.value?.agent!=='local'||!$('results').textContent.includes('Deneme'))return verify(false);
    $('shareable').checked=true;$('goal').value='Değişti';$('goal').dispatchEvent(new Event('input',{bubbles:true}));
    if($('shareable').checked||$('results').childNodes.length)return verify(false);
    stage++;$('dismiss').click();document.querySelector('[data-resume="open"]').click();
    if($('vFilter').value!=='open')return verify(false);$('vFilter').value='all';return
   }
   if(stage===1){
    if(v.value.count!==0)return verify(false);
    stage++;$('vNew').click();$('vKind').value='task';$('vTitle').value='Test';
    $('vBody').value='Deneme';$('vEditor').requestSubmit();return
   }
   if(stage===2){
    if(v.value.tasks!==1)return verify(false);
    stage++;$('vRows').querySelector('details').open=true;
    $('vRows').querySelector('button:last-child').click();return
   }
   if(stage===3||stage===4){
    if(stage===3&&(v.value.tasks!==0||!v.value.rows[0].done))return verify(false);
    stage++;$('vNew').click();$('vKind').value='decision';$('vTitle').value='Plan';
    $('vBody').value='Version '+stage;$('vEditor').requestSubmit();return
   }
   if(stage===5){
    const review=$('decisionReview'),accept=review.querySelector('button');
    if(!accept||!review.getClientRects().length||!review.textContent.includes('Version 4'))return verify(false);
    stage++;accept.click();return
   }
   if(stage!==6||v.value.count!==3||!$('decisionReview').hidden)return verify(false);
   $('vaultClose').click();
   if(!liveTest){
    if($('openTask').hidden)return verify(true);
    stage=7;send('taskFixture');return;
   }
   if(!state.online||![...$('model').options].some(o=>o.value==='qwen3:8b'))return verify(false);
   $('model').value='qwen3:8b';
   $('input').value='Sadece Merhaba yaz.';
   $('input').dispatchEvent(new Event('input'));
   sentAt=performance.now();
   $('send').click();
   attempt=state.job.id;
  }else if(v?.type==='queue'&&v.id===attempt&&state.job&&v.wait_ms===null){
   if(!state.job.el.textContent.includes('bekleniyor'))return verify(false);
   if(cancelled)sawQueue=true;
  }else if(v?.type==='queue'&&v.id===attempt&&state.job&&Number.isSafeInteger(v.wait_ms)){
   if(state.job.waitMs!==v.wait_ms)return verify(false);
   timings[cancelled?'retry_queue_ms':'queue_ms']=v.wait_ms;
   if(deviceCancel&&!cancelled){
    cancelled=true;
    const start=performance.now();
    $('send').click();
    timings.cancel_ui_ms=Math.round(performance.now()-start);
    if(state.job||state.current.partial||state.current.messages.length||state.current.draft!=='Sadece Merhaba yaz.')return verify(false);
    sentAt=performance.now();
    $('send').click();
    if(!state.job||state.job.id===v.id)return verify(false);
    attempt=state.job.id;
   }
  }else if(v?.type==='chunk'&&v.id===attempt&&state.job?.text.trim()){
   const key=cancelled?'retry_first_ms':'first_ms';
   timings[key]??=Math.round(performance.now()-sentAt);
   if(!cancelTest||cancelled)return;
   cancelled=true;
   const start=performance.now();
   $('send').click();
   timings.cancel_ui_ms=Math.round(performance.now()-start);
   if(state.job||state.current.messages.length||!state.current.partial||!$('messages').querySelector('.partial')||
      state.current.draft!=='Sadece Merhaba yaz.'||performance.now()-start>1000)return verify(false);
   const snapshot=chatSnapshot();
   const archived=snapshot.chats[snapshot.active];
   if(archived.draft!==state.current.draft||archived.messages.length||'partial' in archived)return verify(false);
   if(!realCancel&&JSON.stringify(snapshot).includes(state.current.partial))return verify(false);
   sentAt=performance.now();
   $('send').click();
   if(!state.job||state.job.id===v.id)return verify(false);
   attempt=state.job.id;
   const beforeQueue=state.job.el.textContent;
   handle({type:'queue',id:v.id,wait_ms:null});
   handle({type:'queue',id:v.id,wait_ms:900});
   if(state.job.el.textContent!==beforeQueue||state.job.waitMs!==undefined)return verify(false);
   handle({type:'chunk',id:v.id,text:'stale'});
   if(state.job.text)return verify(false);
  }else if(v?.type==='done'&&v.id===attempt){
   timings.complete_ms=Math.round(performance.now()-sentAt);
   if(cancelTest&&!realCancel&&(!sawQueue||!(timings.retry_queue_ms>0)))return verify(false);
   if(timings.queue_ms==null||(!deviceCancel&&timings.first_ms==null)||
      (cancelTest&&(timings.retry_first_ms==null||timings.retry_queue_ms==null)))return verify(false);
   if(cancelTest&&(!cancelled||state.current.partial||!state.current.messages[1]?.content.trim()))return verify(false);
   if(cancelTest&&!realCancel&&state.current.messages[1].content!=='Tekrar başarılı')return verify(false);
   verify(!v.error&&state.current.messages.length===2&&!!$('messages').querySelector('.assistant')?.textContent.trim());
  }
 }catch{verify(false)}
};
