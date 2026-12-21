// HTML field limits count UTF-16 code units. Never send half a pair to Rust.
function textPrefix(text,limit){
 if(text.length<=limit)return text;
 const end=text.charCodeAt(limit-1);
 return text.slice(0,end>=0xd800&&end<=0xdbff?limit-1:limit);
}
let chats=[],seq=0;
const chatScopes=new Map(),handoffFields=['goal','done','remaining','check','taskPaths','kind','preferred','labId'];
let chatKey='';
function registerScope(key,label){
 const existing=[...$('scope').options].find(o=>o.value===key);
 if(existing)existing.text=label;else $('scope').add(new Option(label,key));
 $('scopeBar').hidden=false;
}
function switchChatScope(key){
 if(state.job||state.busy||state.working){$('scope').value=chatKey;note('Önce geçerli işlemi tamamla.');return}
 if(key===chatKey)return;
 const handoff=Object.fromEntries(handoffFields.map(id=>[id,$(id).value]));
 chatScopes.set(chatKey,{chats,current:state.current,handoff});
 const restored=chatScopes.get(key);
 chatScopes.delete(key);chatKey=key;$('scope').value=key;
 $('withChats').checked=false;
 $('shareable').checked=false;$('urgent').checked=false;
 for(const id of handoffFields)$(id).value=restored?.handoff[id]??({kind:'local',preferred:'auto'}[id]||'');
 $('search').value='';chats=restored?.chats||[];
 if(restored)switchTo(restored.current);else create();
}
function otherScopeCount(){
 return [...chatScopes.values()].filter(s=>s.chats.some(c=>c.draft||c.file||c.messages.length)||handoffFields.slice(0,5).some(k=>s.handoff[k])).length;
}
$('scope').onchange=()=>switchChatScope($('scope').value);
$('scopeVault').onclick=()=>{
 if(chatKey&&chatKey!==projectKey)return note('Bu kasaya dönmek için Dosyalarda ara bölümünden aynı proje klasörünü seç.');
 openVault(chatKey||null)
};
function note(msg=''){$('notice').textContent=msg;$('notice').hidden=!msg}
function size(){const el=$('input');$('hint').textContent=el.value.length>6000?el.value.length+' / 8192':'Enter ile gönder';el.style.height='auto';el.style.height=el.scrollHeight+'px'}
function list(){
 const query=$('search').value.trim().toLocaleLowerCase('tr');
 $('history').replaceChildren();
 for(const chat of chats){
  const title=chat.messages[0]?.content||chat.draft||'Yeni sohbet';
  let preview=title;
  if(query){
   const match=[...chat.messages.map(m=>m.content),chat.draft].find(s=>s.toLocaleLowerCase('tr').includes(query));
   if(!match)continue;
   const start=Math.max(0,match.toLocaleLowerCase('tr').indexOf(query)-12);
   preview=(start?'…':'')+match.slice(start,start+70);
  }
  const b=document.createElement('button');b.innerHTML=icon('chat')+'<span></span>';
  b.firstChild.setAttribute('width','17');b.firstChild.style.flexShrink=0;
  b.lastChild.textContent=textPrefix(preview,70);b.title=textPrefix(title,160);b.classList.toggle('active',chat===state.current);
  b.onclick=()=>switchTo(chat);$('history').append(b);
 }
 if(!$('history').children.length)$('history').textContent='Sohbet bulunamadı.';
}
function copyAction(text,label){
 const b=document.createElement('button');b.textContent=label;
 b.onclick=async()=>{
  try{
   if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(text);
   else {
    const area=document.createElement('textarea');area.value=text;area.className='clipboard-fallback';
    document.body.append(area);area.select();let ok;
    try{ok=document.execCommand('copy')}finally{area.remove()}
    if(!ok)throw Error()
   }
   b.textContent='Kopyalandı';setTimeout(()=>b.textContent=label,1500)
  }catch{note('Panoya erişilemedi. Metni seçip Ctrl+C kullanabilirsin.')}
 };
 return b
}
function formatted(el,text){
 // Use only text nodes for model output. Links and HTML remain inert.
 if(text.length>80000||text.split('\n',1201).length>1200){el.textContent=text;return}
 const fence=String.fromCharCode(96).repeat(3);
 let lines=[],language=null;
 const block=()=>{
  const box=document.createElement('div'),pre=document.createElement('pre'),head=document.createElement('div');
  box.className='codeBlock';pre.textContent=lines.join('\n');
  head.append(language||'Kod',copyAction(pre.textContent,'Kodu kopyala'));
  box.append(head,pre);el.append(box);language=null;lines=[]
 };
 for(const line of text.split(/\r?\n/)){
  if(line.trimStart().startsWith(fence)){
   if(language===null)language=line.trim().slice(3,35);else block();
   continue
  }
  if(language!==null){lines.push(line);continue}
  const heading=line.match(/^#{1,4}\s+(.+)/);
  const row=document.createElement(heading?'h3':'div');
  const content=heading?heading[1]:line.replace(/^[-*] /,'• ');
  if(!content)row.className='space';
  for(const part of content.split(/(\*\*[^*]+\*\*|\x60[^\x60]+\x60)/g)){
   if(part.length>4&&part.startsWith('**')&&part.endsWith('**')){
    const strong=document.createElement('strong');strong.textContent=part.slice(2,-2);row.append(strong)
   }else if(part.length>2&&part.startsWith('\x60')&&part.endsWith('\x60')){
    const code=document.createElement('code');code.textContent=part.slice(1,-1);row.append(code)
   }else row.append(part)
  }
  el.append(row)
 }
 if(language!==null)block()
}
function article(role,text,complete=false,message){
 const el=document.createElement('article');el.className=role;
 if(role==='assistant'&&complete){
  formatted(el,text);
  if(state.current.coding)codeActions(el,message);
  const bar=document.createElement('div'),save=document.createElement('button');bar.className='responseTools';
  save.textContent='Not taslağı oluştur';
  save.onclick=()=>{
   if(state.job||state.working||state.busy)return note('İşlem bitince tekrar dene.');
   if(chatKey&&chatKey!==projectKey)return note('Kaydetmek için bu projenin klasörünü yeniden seç.');
   openVault(chatKey||null);prepareRecord({content:text},'note')
  };
  bar.append(copyAction(text,'Kopyala'),save);el.append(bar)
 }else el.textContent=text;
 $('messages').append(el);return el
}
function bottom(){$('center').scrollTop=$('center').scrollHeight}
const MESSAGE_PAGE=40;
let messagePageEnd=0;
function drawMessagePage(){
 const m=$('messages'),rows=state.current.messages,start=Math.max(0,messagePageEnd-MESSAGE_PAGE);
 m.replaceChildren();
 const pageButton=(label,end)=>{
  const button=document.createElement('button');button.textContent=label;button.className='messagePage';
  button.onclick=()=>{messagePageEnd=end;drawMessagePage();$('center').scrollTop=0};
  m.append(button)
 };
 if(start)pageButton('Önceki mesajlar',start);
 rows.slice(start,messagePageEnd).forEach(x=>article(x.role,x.content,true,x));
 if(messagePageEnd<rows.length)pageButton('Sonraki mesajlar',Math.min(rows.length,messagePageEnd+MESSAGE_PAGE));
 if(!state.job&&state.current.partial){
  const box=article('partial',state.current.partial),bar=document.createElement('div');
  const dismiss=document.createElement('button');
  bar.className='responseTools';dismiss.textContent='Kapat';
  dismiss.onclick=()=>{state.current.partial='';render()};
  bar.append(copyAction(state.current.partial,'Yarım yanıtı kopyala'),dismiss);box.append(bar);
 }
}
function render(){
 const m=$('messages');
 const empty=!state.current.messages.length&&!state.job&&!state.current.partial;
 $('welcome').hidden=!empty;m.hidden=empty;
 codeView();
 messagePageEnd=state.current.messages.length;drawMessagePage();
 $('input').value=state.current.draft;size();
 $('file').hidden=!state.current.file;$('file').textContent=state.current.file?state.current.file.name+'  ×':'';
 $('send').innerHTML=icon(state.job?'stop':'up');$('send').title=state.job?'Durdur':'Gönder';
 for(const name of ['input','model','attach','fast','open','new','file','refresh','save','export','retry','saveChats','loadChats'])$(name).disabled=!!state.job;
 list();bottom();
}
function switchTo(chat){
 if(state.job||state.busy)return note('Önce geçerli işlemi tamamla.');
 state.current=chat;note();if(narrow.matches)document.body.classList.add('fold');
 if(state.current.model){
  if([...$('model').options].some(o=>o.value===state.current.model))$('model').value=state.current.model;
  else note('Önceki model mevcut değil. Göndermeden önce seçili modeli kontrol et.');
 }
 render();$('input').focus();
 if($('recoverDraft').checked)remember();
}
function create(data={}){
 if(state.job||state.busy)return;
 const chat={coding:!!state.current?.coding,messages:data.messages||[],model:data.model,draft:'',file:null};
 chats.unshift(chat);$('search').value='';switchTo(chat);
}
$('new').onclick=()=>{if(state.current.messages.length||state.current.draft||state.current.file)create();else $('input').focus()};
$('search').oninput=list;
$('input').oninput=()=>{state.current.draft=$('input').value;size();if(!state.current.messages.length||$('search').value)list()};
$('file').onclick=()=>{state.current.file=null;render()};
$('fast').onclick=()=>{$('fast').ariaPressed=String($('fast').ariaPressed!=='true')};
$('model').onchange=()=>{state.current.model=$('model').value;note()};
document.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>{
 const input=$('input'),text=b.dataset.prompt+state.current.draft;
 if(text.length>input.maxLength)return note('Taslak uzun. Önce biraz kısalt.');
 input.value=text;input.dispatchEvent(new Event('input'));input.focus()
});
function load(){
 if(state.job)return;
 $('status').textContent='Bağlanıyor…';$('status').className='';state.online=false;send('models');
}
$('retry').onclick=()=>{$('prefs').close();load()};$('refresh').onclick=load;
$('start').onclick=()=>{$('start').disabled=true;note('Yerel Ollama bekleniyor…');send('start')};
$('stay').onclick=()=>$('exit').close();
$('leave').onclick=exitAfterSave;
$('discardExit').onclick=()=>send('exit');
$('exit').oncancel=e=>{if(state.closingTicket)e.preventDefault()};
function chatSnapshot(){
 const rows=chats.filter(c=>c.messages.length||c.draft);
 return {...(chatKey?{version:2,scope:chatKey}:{version:1}),active:Math.max(0,rows.indexOf(state.current)),
  chats:rows.map(({messages,model,draft})=>({messages,model:model||'',draft}))};
}
function mergeSnapshot(data){
 const target=data.scope||'';
 if(target!==chatKey){
  if(target&&![...$('scope').options].some(o=>o.value===target))registerScope(target,'Arşiv · '+target.slice(0,8));
  switchChatScope(target);
  if(target!==chatKey)return note('Arşivi açmadan önce devam eden işlemi bitir.');
 }
 const key=c=>JSON.stringify([c.model||'',c.draft,c.messages.map(m=>[m.role,m.content])]);
 const known=new Map(chats.filter(c=>!c.file).map(c=>[key(c),c]));
 const added=[];
 let selected;
 data.chats.forEach((row,i)=>{
  const id=key(row);
  if(!known.has(id)){
   const chat={...row,file:null};
   known.set(id,chat);added.push(chat);
  }
  if(i===data.active)selected=known.get(id);
 });
 if(chats.length===1&&!state.current.messages.length&&!state.current.draft&&!state.current.file)chats=[];
 chats.unshift(...added);$('search').value='';switchTo(selected);
 note(added.length+' sohbet eklendi. '+(data.chats.length-added.length)+' aynı kayıt atlandı. '+$('notice').textContent);
}
$('saveChats').onclick=()=>{
 if(state.job||state.busy)return;
 const data=chatSnapshot();
 if(!data.chats.length)return note('Kaydedilecek sohbet veya taslak yok. Dosya ekleri arşive alınmaz.');
 state.busy=true;send('saveChats',{data});
};
$('loadChats').onclick=()=>{
 if(state.job||state.busy)return;
 state.busy=true;send('loadChats');
};
$('archiveBeforeExit').onclick=()=>{
 $('exit').close();$('saveChats').click();
};
for(const cmd of ['open','attach','save','export'])$(cmd).onclick=()=>{
 if(state.busy||state.job)return;
 const writing=cmd==='save'||cmd==='export';
 if(writing&&!state.current.messages.length)return note('Önce bir sohbet başlat.');
 state.busy=true;send(cmd,writing?{session:{version:1,model:state.current.model||$('model').value,messages:state.current.messages}}:{});
};
function finish(err){
 if(!state.job)return;
 if(!err){
  const reply={role:'assistant',content:state.job.text};
  state.current.messages.push({role:'user',content:state.current.draft},reply);
  if(state.current.coding&&state.current.file?.hash){
   const {name:path,hash,projectKey}=state.current.file;
   proposals.set(reply,{path,hash,projectKey})
  }
  state.current.draft='';state.current.file=null;state.current.partial='';
 }else if(state.job.text.trim())state.current.partial=state.job.text;
 state.job=null;render();if($('recoverDraft').checked)remember();note(err);$('input').focus();
}
function submit(){
 if(state.job){send('stop');finish('Yanıt durduruldu. Taslağın korundu.');return}
 if(state.busy||state.working)return;
 if(!state.online)return note('Yerel model seçmek için modelleri yenile.');
 if(!state.current.draft.trim())return $('input').focus();
 if(state.current.file?.hash&&(state.current.file.projectKey!==projectKey||chatKey!==projectKey))return note('Kaynak klasörünü yeniden seç.');
 const model=$('model').value;state.current.model=model;note();
 state.job={id:++seq,text:''};render();article('user',state.current.draft+(state.current.file?'\nEk: '+state.current.file.name:''));
 state.job.el=article('assistant','Yanıt hazırlanıyor…');state.job.el.classList.add('thinking');bottom();
 send('send',{id:state.job.id,model,coding:!!state.current.coding,fast:$('fast').ariaPressed==='true',history:state.current.messages,draft:state.current.draft,file:state.current.file});
}
$('send').onclick=submit;
$('input').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey&&($('enter').checked||e.ctrlKey)){e.preventDefault();submit()}};
document.onkeydown=e=>{
 if($('taskDialog').open||$('bDialog').open)return;
 if($('prefs').open||$('tools').open||$('vault').open||$('exit').open)return;
 if(state.studioBoard.key(e))return;
 if(e.ctrlKey&&e.key.toLowerCase()==='k'){e.preventDefault();$('brain').click()}
 if(e.ctrlKey&&e.key.toLowerCase()==='n'){e.preventDefault();$('new').click()}
 if(e.ctrlKey&&e.key.toLowerCase()==='s'){e.preventDefault();$(e.shiftKey?'saveChats':'save').click()}
 if(e.key==='Escape'){if(state.job)submit();$('menu').hidden=true}
};
let pendingSave,saveTicket=0,confirmedTicket=0;
function exitAfterSave(){
 if(state.closingTicket)return;
 if(!state.recoveryReady||(!pendingSave&&confirmedTicket===saveTicket))return send('exit');
 if(!$('exit').open)$('exit').showModal();
 $('exitStatus').textContent='Yerel kayıt tamamlanıyor…';
 $('discardExit').hidden=true;
 for(const id of ['stay','leave','archiveBeforeExit'])$(id).disabled=true;
 remember();state.closingTicket=saveTicket;
}
function remember(){
 if(!state.recoveryReady)return;
 clearTimeout(pendingSave);pendingSave=null;
 send('remember',{ticket:++saveTicket,enabled:$('recoverDraft').checked,remember:$('rememberVault').checked,rememberProject:$('rememberProject').checked,draftScope:chatKey,draft:$('recoverDraft').checked?state.current.draft:'',dark:$('theme').checked,fast:$('fast').ariaPressed==='true'})
}
for(const id of ['recoverDraft','rememberVault','rememberProject','theme'])$(id).addEventListener('change',remember);
$('fast').addEventListener('click',remember);
$('input').addEventListener('input',()=>{if($('recoverDraft').checked){clearTimeout(pendingSave);pendingSave=setTimeout(remember,400)}});
