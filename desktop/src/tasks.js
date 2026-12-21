 const states={todo:'Bekliyor',doing:'Çalışılıyor',blocked:'Engelli',review:'İncelemede',done:'Tamamlandı'};
 let tasks=[],filter='open';
 const snapshot=()=>({...Object.fromEntries(entries()),tasks});
 function progress(){
  const count=tasks.filter(t=>t.state==='done').length;
  $('bProgress').textContent=tasks.length?'Görevler · '+count+' / '+tasks.length+' tamamlandı':'Görev ekle';
 }
 function renderTasks(){
  const host=$('bWorkRows');host.replaceChildren();progress();
  for(const task of tasks){
   const row=element('div',''),select=element('select',''),input=element('input','');
   row.className='bWorkRow';
   const title=element('input','');
   title.dataset.taskName='';title.maxLength=180;title.value=task.name;title.setAttribute('aria-label','Görev adı');
   title.oninput=()=>{task.name=title.value;changed()};
   input.dataset.proof='';
   for(const [value,label] of Object.entries(states))select.add(new Option(label,value));
   select.value=task.state;select.setAttribute('aria-label',task.name+' durumu');
   select.onchange=()=>{task.state=select.value;progress();changed()};
   input.maxLength=400;input.placeholder='Sonuç veya test kanıtı';input.value=task.proof;
   input.setAttribute('aria-label',task.name+' kanıtı');
   input.oninput=()=>{task.proof=input.value;changed()};
   row.append(title,select,input,button('Sıraya al',()=>{
    if(box('next').value.trim()&&box('next').value!==task.name){
     dialog('Sıradaki adımı değiştir');
     $('bVersions').append(element('p',box('next').value),button('Yerine bu görevi koy',()=>{
      $('bDialog').close();box('next').value=task.name;changed()
     }));return
    }
    box('next').value=task.name;changed()
   }));
   row.append(button('Listeden çıkar',()=>{
    dialog('Görevi taslaktan çıkar');
    $('bVersions').append(element('p',task.name),button('Çıkar',()=>{
     $('bDialog').close();tasks=tasks.filter(t=>t!==task);renderTasks();changed()
    }))
   }));
   host.append(row)
  }
 }
 function loadTasks(record){
  tasks=(record?.tasks||[]).map(t=>({...t}));$('bTaskName').value='';
  $('bWork').open=!!tasks.length;renderTasks()
 }
 function addTask(name){
  if(!name||name.length>180||tasks.length>=40||/[\r\n]/.test(name))return false;
  tasks.push({name,state:'todo',proof:''});renderTasks();changed();$('bWork').open=true;return true
 }
 $('bAddTask').onclick=()=>{
  if(addTask($('bTaskName').value.trim()))$('bTaskName').value='';
  else status('Bir görev adı gir. Proje başına en fazla 40 görev eklenebilir.')
 };
 $('bTaskName').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();$('bAddTask').click()}};
 const recover=$('bRecover'),protection=$('bProtection');
 let revision=null,writing=false,queued=false,timer=null,resume=null;
 const draftWaiters=[];
 function flushDraft(){
  if(timer)flush();
  if(!writing)return Promise.resolve(true);
  return new Promise(resolve=>draftWaiters.push(resolve))
 }
 function flush(){
  clearTimeout(timer);timer=null;
  if(revision===null)return;
  if(writing){queued=true;return}
  writing=true;protection.textContent='Güncelleniyor…';
  const draft=dirty&&recover.checked?Object.fromEntries(Object.keys(fields).map(k=>[k,box(k).value])):null;
  if(draft)Object.assign(draft,{tasks,entry:$('bTaskName').value});
  if(draft&&selected)Object.assign(draft,{id:selected.id,rev:selected.rev,hash:selected.hash});
  send('board',{action:'draft',revision,enabled:recover.checked,draft})
 }
 recover.onchange=flush;
 function draftReply(v){
  const initial=revision===null;
  writing=false;
  if(v.error){
   protection.textContent=v.error+' Önceki kopya kalmış olabilir.';
   recover.disabled=true;revision=null;queued=false;
  }else{
   revision=v.value.revision;
   if(initial){resume=v.value.draft;recover.checked=v.value.enabled}
   protection.textContent=v.value.enabled?'Windows hesabıyla korunuyor':'Kapalı';
   if(queued){queued=false;flush()}
  }
  if(!writing)for(const resolve of draftWaiters.splice(0))resolve(!v.error);
  if(initial)request('list')
 }
 function restoreDraft(){
  const d=resume;resume=null;
  const row=rows.find(r=>r.id===d.id&&r.rev===d.rev&&r.hash===d.hash);
  choose(row,true);
  for(const k of Object.keys(fields))box(k).value=d[k];
  loadTasks(d);$('bTaskName').value=d.entry||'';if(d.entry)$('bWork').open=true;
  dirty=true;
  status(row?'Taslak kurtarıldı. İncele ve kaydet.':'Taslak ayrı bir proje olarak kurtarıldı. İncele ve kaydet.')
 }
