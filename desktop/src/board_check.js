// WebView2 acceptance check with an isolated temporary root.
(()=>{
 const receive=window.receive;
 let stage=0;
 const check=ok=>{if(!ok)throw Error('check')};
 window.receive=v=>{
  try{
   check(!compactTest||innerWidth<=800);
   receive(v);
   if(v?.type==='freeAI'){
    check(v.error==='Deneme · ağ kapalı'&&!$('bToken').value&&!$('bClose').disabled);
    $('bClose').click();$('bCode').click();
    check($('board').hidden&&!$('codeBar').hidden&&document.activeElement===$('input'));
    check(document.body.scrollWidth<=innerWidth);
    return send('checked',{ok:true,timings:{stage}})
   }
   if(v?.type!=='board')return;
   if(v.action==='draft'&&stage===0){check(!v.value.enabled);return}
   check(!v.error);
   switch(++stage){
    case 1:
     check(!v.value.rows.length&&!v.value.damaged&&!$('bHome').hidden);
     check($('bCode').offsetWidth>0&&!$('makeKind'));
     $('bContinue').click();check($('bTitle').getBoundingClientRect().width>0);
     $('bBook').click();check($('bVersions').querySelectorAll('button').length===2);$('bClose').click();
     $('bTitle').value='Örnek';
     $('bNext').value='İlk adım';
     $('bNotes').value='GİZLİ';
     $('bTaskName').value='Görev A';$('bAddTask').click();
     $('bWorkRows').querySelector('select').value='done';
     $('bWorkRows').querySelector('select').dispatchEvent(new Event('change'));
     $('bSave').click();check(!state.studioBoard.pending());
     const evidence=$('bWorkRows').querySelector('input[data-proof]');
     evidence.value='Kanıt';evidence.dispatchEvent(new Event('input',{bubbles:true}));
     $('bSave').click();break;
    case 2:
     check(v.value.tasks[0].proof==='Kanıt');
     $('bBook').click();check($('bVersions').querySelectorAll('button').length===1);$('bClose').click();
     $('bWorkRows').querySelector('input[data-task-name]').value='Düzenlendi';
     $('bWorkRows').querySelector('input[data-task-name]').dispatchEvent(new Event('input',{bubbles:true}));
     $('bTransfer').click();
     check(!$('bPreview').value);
     $('bSuggest').click();check($('bPreview').value.includes('İlk adım')&&!$('bPreview').value.includes('GİZLİ'));
     $('bReset').click();
     $('bChoices').querySelectorAll('input').forEach(c=>c.click());
     check($('bPreview').value.includes('İlk adım')&&!$('bPreview').value.includes('GİZLİ'));
     $('bRecipe').selectedIndex=1;$('bRecipe').dispatchEvent(new Event('change'));
     check($('bPreview').value.includes('Hata raporu'));
     $('bAnswer').value='[K99]';$('bAnswer').dispatchEvent(new Event('input'));
     check($('bCitations').textContent.includes('K99'));
     $('bAnswer').value='Yeni adım';$('bApply').click();
     check($('bNext').value==='Yeni adım'&&state.studioBoard.dirty());
     $('bSave').click();break;
    case 3:
     check(v.value.tasks[0].name==='Düzenlendi');
     $('bRefresh').click();break;
    case 4:
     check(!$('bHome').hidden&&$('bHome').textContent.includes('Yeni adım')&&!$('bHome').textContent.includes('GİZLİ'));
     check($('bHome').scrollWidth<=$('bHome').clientWidth+1);
     $('bContinue').click();
     check($('bNext').value==='Yeni adım'&&$('bNotes').value==='GİZLİ');
     $('bTasks').click();check($('bSteps').textContent.includes('Yeni adım'));
     $('bSteps').firstChild.click();$('bHistory').click();break;
    case 5:
     check($('bVersions').childElementCount===2);
     $('bVersions').lastChild.querySelector('button').click();
     check($('bNext').value==='İlk adım');
     $('bSave').click();break;
    case 6:
     check(v.value.rev===3&&v.value.next==='İlk adım');
     $('bRecover').click();break;
    case 7:
     check(v.value.enabled);
     $('bNotes').value='Özel bilgi';$('bNotes').dispatchEvent(new Event('input',{bubbles:true}));break;
    case 8:
     check(v.value.revision===2);$('bNotes').value='';state.studioBoard.start();break;
    case 9:
     check(v.value.draft.notes==='Özel bilgi');break;
    case 10:
     check($('bNotes').value==='Özel bilgi'&&state.studioBoard.dirty()&&$('bRecover').checked);
     $('bRecover').click();break;
    case 11:
     check(!v.value.enabled);
     $('bTransfer').click();$('bSuggest').click();
     $('bToken').value='synthetic';$('bToken').dispatchEvent(new Event('input'));
     $('bSendAI').click();break;
   }
  }catch(e){
   const failure=e.stack?.split('\n')[e.message==='check'?2:1]?.match(/(\d+:\d+)\)?$/)?.[1];
   send('checked',{ok:false,timings:{stage,failure}})
  }
 }
})();
