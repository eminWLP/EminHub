let page='',folder='';
let projectKey=null,projectPath='',vaultKey=null;
const vaultDrafts=new Map(),editDrafts=new Map();
function updateScopeNotice(){
 const show=projectKey&&chatKey!==projectKey&&['research','handoff'].includes(page);
 $('scopeNotice').hidden=!show;
 $('scopeMessage').textContent=show?'Sohbetin farklı bir alanda. Seçili klasör: '+projectPath:'';
}
$('joinProject').onclick=()=>{
 if(state.working||state.busy||state.job||!projectKey||chatKey===projectKey)return;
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
 if(projectKey!==v.projectKey||v.rows){
  codePaths=(v.rows||[]).map(row=>row.path).filter(Boolean);
  $('codePath').replaceChildren(new Option('Dosya seç (isteğe bağlı)',''),...codePaths.map(path=>new Option(path,path)))
 }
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
 if(state.working||state.busy||state.job){$('prefState').textContent='Devam eden işlem var.';return}
 state.working=true;page='preferences';$('prefState').textContent='İşleniyor…';send('tool',{action:id,model:$('model').value})
};
function runTool(action){
 if(state.working)return;
 if(['handoffSave','handoffReview'].includes(action)&&(!chatKey||chatKey!==projectKey)){
  $('toolInfo').textContent='Dosyalarda ara bölümünde bir proje seç ve ilgili sohbet alanına geç.';return;
 }
 clearSearchHits();
 state.working=true;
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
 state.working=false;
 if(page==='coding')return codeResult(v,error);
 if(page==='vault')return vaultResult(v,error);
 if(page==='preferences'){
  $('prefState').textContent=error||v?.info||'';
  if(v?.selectModel){
   const option=[...$('model').options].find(o=>o.value===v.selectModel||o.value===v.selectModel+':latest');
   if(!option){$('prefState').textContent='Profildeki model şu anda kullanılamıyor.';return}
   $('model').value=option.value;state.current.model=option.value;$('prefState').textContent='Model seçildi · '+option.value;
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
 if(v.checkpoint)return showCheckpoint(v);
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
 if(v.preview)return showHandoff(v);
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
   if(!$('board').hidden&&page==='research')return state.studioBoard.cite(label+'\n'+textPrefix(text,500));
   if(page==='research'&&projectKey&&chatKey!==projectKey){$('toolInfo').textContent='Alıntı eklemek için Proje sohbetine geç düğmesini kullan.';return}
   const quote=label+'\n'+textPrefix(text,500);
   if(state.current.draft.length+quote.length+2>8192){$('toolInfo').textContent='Taslak sınırını aşan alıntı eklenmedi.';return}
   $('tools').close();state.current.draft+='\n\n'+quote;render();if($('recoverDraft').checked)remember();$('input').focus()
  };
  $('results').append(b);
 }
}
for(const key of ['research','memory','handoff'])$(key).onclick=()=>{
 if(state.job||state.busy||state.working)return note('Önce geçerli işlemi tamamla.');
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
$('tools').oncancel=e=>{if(state.working)e.preventDefault()};
$('dismiss').onclick=()=>$('tools').close();
for(const [id,action] of Object.entries({useDefault:'default',backup:'backup',addNote:'add',labPlan:'labPlan',plan:'plan'}))$(id).onclick=()=>runTool(action);

function clearDecisionReview(){
 const panel=$('decisionReview');panel.replaceChildren();panel.hidden=true;
}
$('vEditor').addEventListener('input',clearDecisionReview);
function showCheckpoint(v){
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
 $('results').append(pre,load)
}
function showHandoff(v){
 $('results').textContent=v.preview;if(!v.agent)return;
 if(['codex','antigravity','lab'].includes(v.agent))$('results').append(copyAction(v.preview,'İncelediğim metni kopyala'));
 const draft=document.createElement('button');draft.textContent='Oturum kaydı hazırla';
 draft.onclick=()=>{
  const target=chatKey||null;
  if(target&&target!==projectKey){$('toolInfo').textContent='Önce bu projenin klasörünü yeniden seç.';return}
  if(vaultDrafts.has(target)||(vaultKey===target&&['vTitle','vBody','vSource','vNext'].some(k=>$(k).value))){$('toolInfo').textContent='Önce kasadaki taslağı tamamla.';return}
  $('tools').close();openVault(target);$('vKind').value='session';$('vTitle').value='Görev devri · '+v.agent;
  $('vBody').value=v.preview;vMode(true)
 };$('results').append(draft)
}
