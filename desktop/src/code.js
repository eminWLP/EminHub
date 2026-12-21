// Source text lives only in the pending attachment. Never archive edit authority.
const proposals=new WeakMap();
let codePaths=[];
function codingMode(enabled){
 if(job||working||busy)return note('Önce geçerli işlemi tamamla.');
 current.coding=enabled;
 render();$('input').focus()
}
function codeView(){
 const on=!!current.coding;
 document.body.classList.toggle('coding',on);
 $('codeBar').hidden=!on;
 $('chatMode').ariaPressed=String(!on);
 $('workMode').ariaPressed=String(on);
 for(const b of $('prompts').children)b.hidden=Boolean(Number(b.dataset.work))!==on;
 $('input').placeholder=on?'İstediğini yaz veya önce bir proje klasörü seç…':'EminHub’a bir mesaj yaz…';
 $('codePath').hidden=!on||!chatKey||chatKey!==projectKey||!codePaths.length;
 $('codePath').value=current.file?.hash?current.file.name:'';
 for(const id of ['codeFolder','codePath','chatMode','workMode'])$(id).disabled=!!job||working;
}
$('bCode').onclick=()=>{studioBoard.chat();codingMode(true)};
$('chatMode').onclick=()=>codingMode(false);
$('workMode').onclick=()=>codingMode(true);
function codeRequest(action,data={}){
 if(job||working||busy)return;
 page='coding';working=true;codeView();
 send('tool',{action,projectKey,...data})
}
$('codeFolder').onclick=()=>codeRequest('folder');
$('codePath').onchange=()=>{
 const path=$('codePath').value;
 if(!path){current.file=null;render();return}
 codeRequest('codeRead',{path})
};
function codeResult(v,error){
 if(v?.projectKey){
  setProject(v);folder=v.folder;
  current.coding=true;
  note();
  if($('rememberProject').checked)remember();
  if(!codePaths.length)note('Uygun metin dosyası yok. Yeni kod için isteğini yaz.');
  else if(v.searchLimited)note('Dosya listesi sınırlı. Gerekirse daha küçük bir klasör seç.')
 }else if(v?.hash){
  current.file={...v,projectKey};note()
 }
 render();if(error)note(error);$('input').focus()
}
function codeActions(el,message){
 const blocks=el.querySelectorAll('.codeBlock pre');
 if(!blocks.length)return;
 const source=proposals.get(message);
 const fences=message?.content.split(/\r?\n/).filter(line=>line.trimStart().startsWith(String.fromCharCode(96).repeat(3)));
 if(!fences||fences.length!==blocks.length*2)return;
 for(const pre of blocks){
  const save=document.createElement('button');
  save.textContent='Yeni dosyaya kaydet';
  save.onclick=()=>{
   if(job||busy||working)return;
   busy=true;send('saveCode',{text:pre.textContent})
  };
  pre.previousElementSibling.append(save);
  if(!source||blocks.length!==1)continue;
  const review=document.createElement('button');
  review.textContent='Değişikliği incele';
  review.onclick=()=>{
   if(job||busy||working)return;
   if(source.projectKey!==projectKey||chatKey!==projectKey)return note('Önce aynı proje klasörünü seç.');
   page='review';working=true;
   for(const id of ['scopeNotice','findPanel','planPanel'])$(id).hidden=true;
   $('toolTitle').textContent='Değişikliği incele';
   $('toolInfo').textContent='Kaynak doğrulanıyor…';
   $('results').replaceChildren();$('tools').showModal();
   send('tool',{action:'codeReview',...source,to:pre.textContent})
  };
  pre.previousElementSibling.append(review)
 }
}
