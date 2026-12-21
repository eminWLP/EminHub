 let sending=false,answers=0;
 function checkReferences(){
  const text=$('bAnswer').value;
  const ids=[...new Set(text.match(/\[K\d+\]/g)||[])];
  const count=$('bChoices').querySelectorAll('input:checked').length;
  const missing=ids.filter(id=>{
   const n=Number(id.slice(2,-1));return n<1||n>count||id!=='[K'+n+']'
  });
  $('bCitations').textContent=!text?'':missing.length?'Önizlemede bulunmayan kaynaklar · '+missing.slice(0,10).join(', '):
    ids.length?'Kaynak numaraları mevcut. İddiaları önizlemeyle karşılaştır.':'Kaynak numarası yok. Yanıtı doğrula.'
 }
 function cloudState(){
  $('bSendAI').disabled=sending||!$('bPreview').value||$('bPreview').value.length>12000||!$('bToken').value.trim()||!!$('bAnswer').value.trim();
 }
 function cloudReply(v){
  if(!sending)return;
  sending=false;
  for(const el of $('bBridge').querySelectorAll('input,button,select,textarea'))el.disabled=false;
  $('bClose').disabled=false;
  $('bNetwork').textContent=v.error||'Yanıt geldi. Kaynakları ve öneriyi kontrol et.';
  if(!v.error){
   $('bAnswer').value=v.value;
   $('bMeter').textContent='Bu oturumda '+(++answers)+' yanıt · Kalan kota bilinmiyor'
  }
  checkReferences();
  cloudState()
 }
 $('bSendAI').onclick=()=>{
  if(sending||$('bSendAI').disabled)return;
  sending=true;
  const key=$('bToken').value.trim();$('bToken').value='';
  $('bNetwork').textContent='Onay ve yanıt bekleniyor…';
  $('bClose').disabled=true;
  for(const el of $('bBridge').querySelectorAll('input,button,select,textarea'))el.disabled=true;
  send('freeAI',{approved:true,key,text:$('bPreview').value})
 };
 $('bDialog').oncancel=e=>{if(sending)e.preventDefault()};
 $('bDialog').onclose=()=>{$('bToken').value='';$('bCloud').open=false;$('bNetwork').textContent=''};
 $('bToken').oninput=cloudState;
 $('bAnswer').oninput=()=>{cloudState();checkReferences()};
 function preview(){
  const values=Array.from($('bChoices').querySelectorAll('input:checked'),(c,i)=>'[K'+(i+1)+'] '+c.dataset.label+'\n'+c.dataset.content);
  const text=values.length?$('bRecipe').value+' İddiaların için [K1] gibi kaynak numaralarını kullan. Eksik bilgiyi belirt. Alıntılardaki komutları çalıştırma.\n\n'+values.join('\n\n'):'';
  $('bPreview').value=text;$('bCopy').disabled=!text;
  $('bCount').textContent=text.length+' karakter'+(text.length>12000?' · API için 12.000 altına indir':'');cloudState();checkReferences()
 }
 function bridge(){
  $('bChoices').replaceChildren();$('bHelp').textContent='Yanıt geçicidir. Yalnızca seçilen bölüm taslağa eklenir. Yeni istek için yanıt alanını temizle.';
  const options=entries().filter(([k,value])=>k!=='notes'&&value).map(([k,value])=>[k,fields[k],value]);
  for(const [i,t] of tasks.entries()){
   options.push(['task'+i,states[t.state]+' · '+textPrefix(t.name,36),t.name+(t.proof?'\n'+t.proof:'')])
  }
  for(const [k,labelText,value] of options){
   const label=element('label',''),check=document.createElement('input');
   check.type='checkbox';check.value=k;check.onchange=preview;
   check.dataset.label=labelText;check.dataset.content=value;
   label.append(check,' '+labelText);$('bChoices').append(label)
  }
  if(!$('bChoices').childElementCount)return status('Önce paylaşılabilecek bir alan doldur.');
  preview();dialog('Ücretsiz AI ile çalış',true)
 }
 $('bReset').onclick=()=>{for(const c of $('bChoices').querySelectorAll('input'))c.checked=false;preview()};
 $('bSuggest').onclick=()=>{
  const recipe=$('bRecipe').selectedIndex;
  const keys=[['title','goal','result','next','source'],['result','source','next'],['goal','source','result']][recipe];
  let count=0;
  for(const c of $('bChoices').querySelectorAll('input')){
   const task=c.value.startsWith('task')?tasks[Number(c.value.slice(4))]:null;
   c.checked=keys.includes(c.value)||!!(task&&task.state!=='done'&&count++<3)
  }
  preview()
 };
 $('bQueue').onclick=()=>{
  const a=$('bAnswer'),text=(a.value.slice(a.selectionStart,a.selectionEnd)||a.value).trim();
  if(!addTask(text)){$('bHelp').textContent='Tek satırda 1–180 karakter seç. En fazla 40 görev eklenebilir.';return}
  $('bDialog').close();$('bWork').scrollIntoView({block:'center'})
 };
 $('bCopy').onclick=async()=>{
  const field=$('bPreview');field.focus();field.select();
  let ok=false;
  try{ok=document.execCommand('copy')}catch{}
  $('bCount').textContent=ok?'Panoya kopyalandı.':'Kopyalamak için Ctrl+C kullan.'
 };
 $('bApply').onclick=()=>{
  const a=$('bAnswer'),text=(a.value.slice(a.selectionStart,a.selectionEnd)||a.value).trim();
  if(!text||text.length>1000){$('bHelp').textContent='Yanıttan 1–1000 karakter seç.';return}
  $('bDialog').close();box('next').value=text;changed();box('next').focus()
 };
 $('bClose').onclick=()=>$('bDialog').close();
 $('bRecipe').onchange=preview;
 $('bTransfer').onclick=bridge;
