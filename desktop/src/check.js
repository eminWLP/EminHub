// Run only with --self-test. No existing conversations or files are used.
const timings={};
const verify=(ok)=>send('checked',{ok,timings});
let sentAt,attempt;
const handle=window.receive;
let started=false,stage=0,cancelled=false,sawQueue=false;
window.receive=v=>{
 try {
  handle(v);
  if(v?.type==='models'&&!started){
   started=true;
   const originalMessages=current.messages;
   current.messages=Array.from({length:2000},(_,i)=>({role:i%2?'assistant':'user',content:'Mesaj '+i}));
   const renderStart=performance.now();
   const heapBefore=performance.memory?.usedJSHeapSize;
   render();
   timings.long_chat_render_ms=Math.round(performance.now()-renderStart);
   if(heapBefore!=null)timings.js_heap_delta_bytes=performance.memory.usedJSHeapSize-heapBefore;
   if($('messages').querySelectorAll('article').length!==MESSAGE_PAGE)return verify(false);
   $('messages').querySelector('button').click();
   if($('messages').querySelectorAll('article').length!==MESSAGE_PAGE*2)return verify(false);
   current.messages=originalMessages;render();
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
   if($('input').offsetWidth<180||$('art').children.length<2||document.body.scrollWidth>innerWidth)return verify(false);
   if($('more').getBoundingClientRect().right>innerWidth+1||$('send').getBoundingClientRect().bottom>innerHeight+1)return verify(false);
   $('palette').click();if(!document.body.classList.contains('dark'))return verify(false);
   $('palette').click();if(document.body.classList.contains('dark'))return verify(false);
   $('research').click();
   if($('searchModes').hidden||$('editBox').open||$('webBox').open)return verify(false);
   setProject({projectKey:'A',projectPath:'A'});$('paths').value='a.txt';
   current.draft='A mesajı';current.file={name:'A.txt',text:'A içeriği'};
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
   if($('paths').value||current.draft||current.file||$('goal').value||$('shareable').checked||chatSnapshot().chats.length)return verify(false);
   if(otherScopeCount()!==1||$('withChats').checked)return verify(false);
   const returnStart=performance.now();
   setProject({projectKey:'A',projectPath:'A'});
   timings.project_switch_ms=Math.round((performance.now()-returnStart)*100)/100;
   if($('paths').value!=='a.txt'||editDrafts.size)return verify(false);
   if(current.draft!=='A mesajı'||current.file?.name!=='A.txt'||$('goal').value!=='A görevi'||$('shareable').checked)return verify(false);
   switchChatScope('');
   if(current.draft||current.file||$('goal').value||document.body.scrollWidth>innerWidth)return verify(false);
   current.draft='Genel metin';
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
   if(!$('toolInfo').textContent.includes('Arama eksik olabilir'))return verify(false);
   const quote=$('results').querySelector('button');
   quote.click();
   if(current.draft!=='Genel metin'||!$('tools').open)return verify(false);
   const joinStart=performance.now();
   $('joinProject').click();
   timings.join_project_ms=Math.round((performance.now()-joinStart)*100)/100;
   if(chatKey!=='A'||!$('scopeNotice').hidden||!quote.isConnected||current.file?.name!=='A.txt')return verify(false);
   switchChatScope('');
   if(current.draft!=='Genel metin'||current.file)return verify(false);
   current.draft='';
   handle({type:'chatArchive',data:projectSnapshot});
   if(chatKey!=='A'||current.draft!=='A mesajı'||current.file)return verify(false);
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
   if(chats.length!==2||current.draft)return verify(false);
   recoveryReady=true;
   $('recoverDraft').checked=true;
   $('input').value='Kapanış taslağı';$('input').dispatchEvent(new Event('input'));
   handle({type:'close'});$('leave').click();
   if(!closingTicket||pendingSave||!$('leave').disabled)return verify(false);
   handle({type:'recovery',cmd:'remember',ticket:closingTicket,error:'Disk dolu'});
   if(!$('exit').open||$('discardExit').hidden||$('stay').disabled||closingTicket)return verify(false);
   $('stay').click();$('recoverDraft').checked=false;recoveryReady=false;
   const previous=current;
   current.draft='İkinci taslak';current.file={name:'özel.txt',text:'private'};
   const snapshot=chatSnapshot();
   if(snapshot.chats.length!==2||JSON.stringify(snapshot).includes('private'))return verify(false);
   current.file=null;current.draft='Yerel düzenleme';
   handle({type:'chatArchive',data:snapshot});
   if(chats.length!==3||current.draft!=='İkinci taslak'||current.file||previous.draft!=='Yerel düzenleme')return verify(false);
   handle({type:'chatArchive',data:snapshot});
   if(chats.length!==3)return verify(false);
   current.messages=[{role:'user',content:'Başlangıç'},{role:'assistant',content:'Uzun bir konuşmanın sonunda İstanbul'}];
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
   if($('opencode').options.length!==4||$('opencode').value!=='unknown')return verify(false);
   $('preferred').value='opencode';
   if($('preferred').value!=='opencode')return verify(false);
   toolResult({value:{agent:'opencode',preview:'Örnek devir'}});
   if(!$('copyHandoff'))return verify(false);
   $('opencode').dispatchEvent(new Event('input',{bubbles:true}));
   if($('copyHandoff'))return verify(false);
   $('preferred').value='auto';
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
   if(!liveTest){verify(true);return}
   if(!online||![...$('model').options].some(o=>o.value==='qwen3:8b'))return verify(false);
   $('model').value='qwen3:8b';
   $('input').value='Sadece Merhaba yaz.';
   $('input').dispatchEvent(new Event('input'));
   sentAt=performance.now();
   $('send').click();
   attempt=job.id;
  }else if(v?.type==='queue'&&v.id===attempt&&job&&v.wait_ms===null){
   if(!job.el.textContent.includes('bekleniyor'))return verify(false);
   if(cancelled)sawQueue=true;
  }else if(v?.type==='queue'&&v.id===attempt&&job&&Number.isSafeInteger(v.wait_ms)){
   if(job.waitMs!==v.wait_ms)return verify(false);
   timings[cancelled?'retry_queue_ms':'queue_ms']=v.wait_ms;
   if(deviceCancel&&!cancelled){
    cancelled=true;
    const start=performance.now();
    $('send').click();
    timings.cancel_ui_ms=Math.round(performance.now()-start);
    if(job||current.partial||current.messages.length||current.draft!=='Sadece Merhaba yaz.')return verify(false);
    sentAt=performance.now();
    $('send').click();
    if(!job||job.id===v.id)return verify(false);
    attempt=job.id;
   }
  }else if(v?.type==='chunk'&&v.id===attempt&&job?.text.trim()){
   const key=cancelled?'retry_first_ms':'first_ms';
   timings[key]??=Math.round(performance.now()-sentAt);
   if(!cancelTest||cancelled)return;
   cancelled=true;
   const start=performance.now();
   $('send').click();
   timings.cancel_ui_ms=Math.round(performance.now()-start);
   if(job||current.messages.length||!current.partial||!$('messages').querySelector('.partial')||
      current.draft!=='Sadece Merhaba yaz.'||performance.now()-start>1000)return verify(false);
   const snapshot=chatSnapshot();
   const archived=snapshot.chats[snapshot.active];
   if(archived.draft!==current.draft||archived.messages.length||'partial' in archived)return verify(false);
   if(!realCancel&&JSON.stringify(snapshot).includes(current.partial))return verify(false);
   sentAt=performance.now();
   $('send').click();
   if(!job||job.id===v.id)return verify(false);
   attempt=job.id;
   const beforeQueue=job.el.textContent;
   handle({type:'queue',id:v.id,wait_ms:null});
   handle({type:'queue',id:v.id,wait_ms:900});
   if(job.el.textContent!==beforeQueue||job.waitMs!==undefined)return verify(false);
   handle({type:'chunk',id:v.id,text:'stale'});
   if(job.text)return verify(false);
  }else if(v?.type==='done'&&v.id===attempt){
   timings.complete_ms=Math.round(performance.now()-sentAt);
   if(cancelTest&&!realCancel&&(!sawQueue||!(timings.retry_queue_ms>0)))return verify(false);
   if(timings.queue_ms==null||(!deviceCancel&&timings.first_ms==null)||
      (cancelTest&&(timings.retry_first_ms==null||timings.retry_queue_ms==null)))return verify(false);
   if(cancelTest&&(!cancelled||current.partial||!current.messages[1]?.content.trim()))return verify(false);
   if(cancelTest&&!realCancel&&current.messages[1].content!=='Tekrar başarılı')return verify(false);
   verify(!v.error&&current.messages.length===2&&!!$('messages').querySelector('.assistant')?.textContent.trim());
  }
 }catch{verify(false)}
};
