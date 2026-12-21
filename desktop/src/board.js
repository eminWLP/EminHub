// The project journal is independent of local chat, selected research folders and vaults.
state.studioBoard=(()=>{
 const fields={title:'Proje',goal:'Hedef',result:'Son doğrulanmış sonuç',source:'Kaynak',next:'Sıradaki adım',notes:'Özel notlar'};
 const box=k=>$('b'+k[0].toUpperCase()+k.slice(1));
 const entries=()=>Object.keys(fields).map(k=>[k,box(k).value.trim()]);
 const status=text=>$('bStatus').textContent=text;
 const stamp=row=>'Sürüm '+row.rev+' · '+new Date(row.updated).toLocaleString('tr-TR');
 const tr=s=>s.toLocaleLowerCase('tr-TR');
 let rows=[],selected=null,pending='',dirty=false,loaded=false,local=false;
 const element=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e};
 const button=(label,fn)=>{const b=element('button',label);b.type='button';b.onclick=fn;return b};
 /*TASKS*/
 function request(action,record){
  if(pending)return;
  pending=action;$('bFields').disabled=true;
  status(action==='save'?'Kaydediliyor…':'Okunuyor…');
  send('board',{action,record})
 }
 function list(){
  const q=tr($('bQuery').value.trim()),projects=$('bProjects');
  projects.replaceChildren();
  for(const row of rows.filter(r=>Object.keys(fields).some(k=>tr(r[k]).includes(q))||r.tasks?.some(t=>tr(t.name+' '+t.proof).includes(q)))){
   const b=button(row.title,()=>choose(row));
   b.title=stamp(row);b.setAttribute('aria-current',String(row.id===selected?.id));
   projects.append(b)
  }
  if(!projects.childElementCount)projects.append(element('p',q?'Sonuç yok.':'İlk projeni oluştur.'))
 }
 function pageView(id){
  for(const panel of ['bHome','bTaskList','bForm'])$(panel).hidden=panel!==id;
  $('bToday').setAttribute('aria-current',String(id==='bHome'));
  $('bTasks').setAttribute('aria-current',String(id==='bTaskList'));
  document.querySelector('.bScroll').scrollTop=0
 }
 function home(){
  if(pending||!loaded)return;
  pageView('bHome');
  const recent=rows[0],draft=dirty||!!$('bAnswer').value;
  const active=draft?snapshot():recent;
  $('bHello').textContent=active?'Bugün':'Hoş geldin';
  $('bLead').textContent=draft?'KAYDEDİLMEMİŞ ÇALIŞMA':recent?'SON PROJE':'İLK PROJEN';
  $('bFocus').textContent=active?active.title||'Adsız taslak':'Ne üzerinde çalışıyorsun?';
  $('bSummary').textContent=active?textPrefix(active.next||active.goal||'Sıradaki adımı belirle.',220):
   'Bir hedef yaz, ilk görevini belirle. Daha sonra kaldığın yerden devam et.';
  $('bContinue').textContent=active?'Çalışmaya dön →':'Proje oluştur →';
  $('bContinue').onclick=()=>{if(draft)showForm();else choose(recent);if(!active)box('title').focus()};
  const view=$('bOverview');view.replaceChildren();
  if(!active){
   view.append(element('h2','Başka bir yerden başla'),
    button('Tek proje yedeğinden aç',()=>$('bRestore').click()),
    button('Defter yedeğinden geri yükle',()=>$('bBook').click()),
    button('İkinci beyindeki notlara bak',()=>$('bVault').click()));
   return
  }
  if(active.result)view.append(element('h2','Son doğrulanmış sonuç'),element('p',textPrefix(active.result,350)));
  const open=rows.flatMap(row=>(row.tasks||[]).filter(t=>t.state!=='done').map(t=>({row,t})));
  view.append(element('h2','Açık görevler · '+open.length));
  for(const {t,row} of open.slice(0,4)){
   const link=button(t.name,()=>choose(row));
   link.append(element('small',row.title+' · '+states[t.state]));view.append(link)
  }
  if(!open.length)view.append(element('p','Kayıtlı açık görev yok.'));
  view.append(button('Tüm görevleri gör →',steps))
 }
 function showForm(){
  pageView('bForm');
  document.querySelector('.bScroll').scrollTop=0
 }
 function choose(row,force=false){
  if(pending||!loaded)return;
  if(!force&&(dirty||$('bAnswer').value)){
   if(row&&row.id===selected?.id){showForm();return}
   return discard(()=>choose(row,true))
  }
  const clear=dirty&&recover.checked;
  selected=row;dirty=false;showForm();
  if(clear)flush();
  for(const k of Object.keys(fields))box(k).value=row?.[k]||'';
  loadTasks(row);
  $('bPrivate').open=false;$('bHistory').disabled=!row;
  $('bVersion').textContent=row?stamp(row):'Yeni çalışma';
  $('bAnswer').value='';$('bPreview').value='';$('bChoices').replaceChildren();
  status(row?'':'İlk adım için bir proje adı yeterli.');list()
 }
 function dialog(title,bridge=false){
  $('bHeading').textContent=title;
  $('bVersions').replaceChildren();$('bBridge').hidden=!bridge;
  $('bDialog').showModal()
 }
 function discard(fn){
  dialog('Kaydedilmemiş değişiklikler var');
  $('bVersions').append(element('p','Devam edersen bu taslak kaybolacak.'),
    button('Değişiklikleri bırak ve devam et',()=>{$('bDialog').close();fn()}))
 }
 function changed(){
  if(recover.checked&&!recover.disabled){clearTimeout(timer);timer=setTimeout(flush,500)}
  dirty=true;status('Kaydedilmedi · Ctrl+S ile yeni sürüm kaydet.')
 }
 function versions(items){
  dialog('Son 30 sürüm');
  for(const row of items){
   const group=element('details','');
   group.append(element('summary',stamp(row)+' · '+row.title),
     element('pre',Object.entries(fields).map(([k,label])=>label+'\n'+row[k]).concat((row.tasks||[]).map(t=>states[t.state]+' · '+t.name+'\n'+t.proof)).join('\n\n')));
   group.append(button('Bu sürümü taslağa al',()=>{
    $('bDialog').close();
    for(const k of Object.keys(fields))box(k).value=row[k];loadTasks(row);
    changed()
   }));
   $('bVersions').append(group)
  }
 }
 function reply(v){
  if(v.action==='draft')return draftReply(v);
  if(v.action!==pending)return;
  pending='';$('bFields').disabled=false;
  if(v.error){$('bFields').disabled=!loaded;status(v.error);return}
  if(v.action==='bookBackup'||v.action==='bookRestore'){
   if(!v.value)return status('İşlem iptal edildi.');
   if(v.action==='bookRestore')return request('list');
   status(v.value.count+' sürüm doğrulandı · '+v.value.folder);return
  }
  if(v.action==='backup'){status(v.value?'Yedek kaydedildi ve doğrulandı.':'Yedekleme iptal edildi.');return}
  if(v.action==='restore'){
   if(!v.value){status('İçe aktarma iptal edildi.');return}
   choose(null,true);
   for(const k of Object.keys(fields))box(k).value=v.value[k];loadTasks(v.value);
   changed();status('Yedek doğrulandı. İncele ve yeni proje olarak kaydet.');return
  }
  if(v.action==='history'){status('');versions(v.value);return}
  if(v.action==='list'){loaded=true;rows=v.value.rows;recover.disabled=revision===null;
   if(resume)restoreDraft();else {choose(rows[0],true);home()}
   if(v.value.damaged)status(v.value.damaged+' proje okunamadı. Eski sürümler diskte korunur. Varsa proje yedeğini içe aktar.');
   return}
  const saved=v.value;
  rows=[saved,...rows.filter(r=>r.id!==saved.id)];$('bQuery').value='';
  choose(saved,true);status('Kaydedildi · '+stamp(saved))
 }
 function steps(){
  if(pending)return;
  pageView('bTaskList');
  const list=$('bSteps');list.replaceChildren();
  $('bFilters').replaceChildren();
  const items=rows.flatMap(row=>[
   ...(row.next?[{name:row.next,state:'next'}]:[]),...(row.tasks||[])
  ].map(task=>({task,row})));
  const match=(s,t)=>s==='open'?t.state!=='done':s===t.state;
  for(const [s,label] of Object.entries({open:'Tüm açıklar',next:'Sıradaki',...states})){
   const count=items.filter(i=>match(s,i.task)).length;
   const tab=button(label+' '+count,()=>{filter=s;steps()});
   tab.setAttribute('aria-pressed',String(filter===s));$('bFilters').append(tab)
  }
  for(const {row,task} of items.filter(i=>match(filter,i.task))){
   list.append(button(row.title+' · '+(states[task.state]||'Sıradaki')+'\n'+task.name,()=>choose(row)))
  }
  if(!list.childElementCount)list.append(element('p','Kaydedilmiş açık adım yok.'))
 }
 /*BRIDGE*/
 $('bBook').onclick=()=>{
  if(pending)return;
  dialog('Defter yedekleri');
  $('bVersions').append(element('p','Kayıtlı projelerin tüm sürümleri ve özel notlar düz metin olarak yeni klasöre kopyalanır. Taslaklar, sohbetler ve ikinci beyin kasası dahil edilmez.'),
   button('Yedek için üst klasör seç',()=>{$('bDialog').close();request('bookBackup')}),
   element('p','Geri yükleme yalnızca StudioProjects klasörü henüz oluşturulmamışsa çalışır. Mevcut defter korunur.'));
  if(!rows.length&&!dirty&&!$('bAnswer').value){
   $('bVersions').append(button('Yedeği doğrula ve geri yükle',()=>{$('bDialog').close();request('bookRestore')}))
  }
 };
 $('bBackup').onclick=()=>{
  if($('bTaskName').value.trim())return status('Yedeklemeden önce yeni görevi Ekle ile listeye al.');
  if(!box('title').value.trim())return status('Önce bir proje adı gir.');
  dialog('Projenin bu sürümünü yedekle');
  $('bVersions').append(element('p','Özel notlar dahil ekrandaki tüm alanlar düz metin olarak kaydedilir. Önceki sürümler ve AI yanıtı dahil edilmez.'),
   button('Yeni dosya seç',()=>{$('bDialog').close();request('backup',snapshot())}))
 };
 $('bRestore').onclick=()=>dirty||$('bAnswer').value?discard(()=>request('restore')):request('restore');
 $('bForm').oninput=changed;
 $('bForm').onsubmit=e=>{
  e.preventDefault();
  if($('bTaskName').value.trim())$('bAddTask').click();
  if($('bTaskName').value.trim())return;
  const blank=tasks.findIndex(t=>!t.name.trim());
  if(blank!==-1){
   $('bWork').open=true;$('bWorkRows').children[blank].querySelector('input[data-task-name]').focus();
   return status('Görev adı boş olamaz.')
  }
  const missing=tasks.findIndex(t=>t.state==='done'&&!t.proof.trim());
  if(missing!==-1){
   $('bWork').open=true;$('bWorkRows').children[missing].querySelector('input[data-proof]').focus();
   return status('Tamamlanan görev için sonuç veya test kanıtı gir.')
  }
  const data=snapshot();
  if(!data.title)return status('Bir proje adı gir.');
  if(selected)Object.assign(data,{id:selected.id,rev:selected.rev,hash:selected.hash});
  request('save',data)
 };
 $('bHistory').onclick=()=>{
  const open=()=>request('history',{id:selected.id});
  if(dirty)return status('Geçmişi açmadan önce taslağını kaydet.');
  open()
 };
 $('bQuery').oninput=list;
 $('bToday').onclick=home;
 $('bTasks').onclick=steps;
 $('bNew').onclick=()=>{choose(null);if(!$('bDialog').open)box('title').focus()};
 $('bRefresh').onclick=()=>dirty||$('bAnswer').value?discard(()=>request('list')):request('list');
 $('bDate').textContent=new Date().toLocaleDateString('tr-TR',{weekday:'long',day:'numeric',month:'long'});
 for(const [id,target] of Object.entries({bFiles:'research',bVault:'brain',bSettings:'settings',bTheme:'palette'})){
  $(id).onclick=()=>$(target).click()
 }
 function chat(){
  $('board').hidden=true;
  if(!local){local=true;load()}
  $('input').focus()
 }
 $('bChat').onclick=()=>{chat();codingMode(false)};
 $('boardHome').onclick=()=>{
  $('board').hidden=false;
  if(!loaded&&!pending&&!writing)state.studioBoard.start();
  $('bToday').focus()
 };
 function key(e){
  if($('board').hidden)return false;
  if(e.ctrlKey){
   const action={s:'bSave',n:'bNew',k:'bQuery'}[e.key.toLowerCase()];
   if(action){e.preventDefault();if(action==='bQuery')$(action).focus();else if(action!=='bSave'||!$('bForm').hidden)$(action).click()}
  }
  return true
 }
 function cite(quote,origin='tools'){
  if(!loaded||pending)return;
  if($('bForm').hidden&&!dirty&&!$('bAnswer').value)choose(rows[0]);
  const text=[box('source').value,quote].filter(Boolean).join('\n');
  if(text.length>1500){$(origin==='tools'?'toolInfo':'vMsg').textContent='Kaynak alanında yeterli yer yok. Önce metni kısalt.';return}
  $(origin).close();showForm();box('source').value=text;changed();box('source').focus()
 }
 return {reply,key,chat,cite,cloudReply,start:()=>{revision=null;loaded=false;dirty=false;send('board',{action:'draft'})},dirty:()=>dirty||!!$('bAnswer').value,pending:()=>!!pending||sending,protecting:()=>!!timer||writing,flushDraft}
})();
document.addEventListener('DOMContentLoaded',()=>{
 if(document.body.dataset.start==='board')state.studioBoard.start();
 else state.studioBoard.chat();
},{once:true});
