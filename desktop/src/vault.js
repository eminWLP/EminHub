function vMode(edit){
 clearDecisionReview();
 $('vEditor').hidden=!edit;$('vList').hidden=edit;
 $('vNew').hidden=edit;$('vPull').hidden=edit||vaultKey!==(chatKey||null);
 $('vMsg').textContent='';
 (edit?$('vTitle'):$('vQuery')).focus();
}
function vaultCall(action,extra={}){
 if(state.working)return;
 state.working=true;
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
 if(state.job||state.busy||state.working)return note('Önce geçerli işlemi tamamla.');
 switchVaultScope(key);
 if(filter){$('vQuery').value='';$('vFilter').value=filter}
 page='vault';$('vault').showModal();vMode(false);vaultCall('vault');
}
$('brain').onclick=()=>openVault(null);
$('projectVault').onclick=()=>{if(projectKey&&!state.working){$('tools').close();openVault(projectKey)}};
$('vault').oncancel=e=>{if(state.working)e.preventDefault()};
$('vaultClose').onclick=()=>$('vault').close();
$('vNew').onclick=()=>vMode(true);
$('vBack').onclick=()=>vMode(false);
$('vSearch').onclick=$('vFilter').onchange=()=>vaultCall('vault');
document.querySelectorAll('[data-resume]').forEach(el=>el.onclick=()=>{
 if(chatKey&&chatKey!==projectKey)return note('Önce Dosyalarda ara üzerinden proje klasörünü yeniden seç.');
 openVault(chatKey||null,el.dataset.resume)
});
$('bundle').onclick=()=>{
 const scope=Object.fromEntries(['withVault','withNotes','withBoard','withRecovery','withChats','withSettings'].map(id=>[id,$(id).checked]));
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
$('vPull').onclick=()=>prepareRecord(state.current.messages.findLast(m=>m.role==='assistant'),'session');
function prepareRecord(last,kind){
 if(!last)return $('vMsg').textContent='Önce bir sohbet yanıtı oluştur.';
 if(['vBody','vTitle','vNext','vSource'].some(k=>$(k).value)){vMode(true);$('vMsg').textContent='Mevcut taslağın korundu.';return}
 $('vKind').value=kind;$('vBody').value=textPrefix(last.content,16000);
 $('vTitle').value=textPrefix(state.current.messages[0]?.content||'Oturum',100);
 $('vSource').value='EminHub · '+(state.current.model||'Yerel sohbet');vMode(true);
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
   child('button','Proje kaynağına ilk 500 karakteri ekle').onclick=()=>state.studioBoard.cite(row.path+'\n'+textPrefix(row.body,500),'vault')
  }else child('button','Kaynağıyla taslağa ekle').onclick=()=>{
   if(vaultKey&&chatKey!==vaultKey){$('vMsg').textContent='Önce bu projenin sohbet alanına geç.';return}
   const text=state.current.draft+'\n\nKaynak: '+row.path+'\n'+row.body;
   if(text.length>8192){$('vMsg').textContent='Taslak 8192 karakteri aşıyor. Gerekli bölümü kopyala.';return}
   $('vault').close();state.current.draft=text;render();if($('recoverDraft').checked)remember();$('input').focus()
  };
  if(row.kind==='task'&&!row.done)child('button','Tamamlandı olarak işaretle').onclick=()=>vaultCall('complete',{path:row.path,hash:row.hash});
  rows.append(details)
 }
}
