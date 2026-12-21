// Self-test-only media fixture for the embedded Studio WebView.
async function studioClip(c){
 const g=c.getContext('2d');
function draw(x){
 g.fillStyle='#132941';g.fillRect(0,0,640,360);
 const dot=(x,y,r,col)=>{g.fillStyle=col;g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill()};
 for(let i=0;i<76;i++)dot((i*139)%640,(i*i*19)%360,1,'#547290');
 g.font='bold 22px system-ui';g.fillStyle='#eefaff';g.fillText('O R B I T    /    01',36,52);
 g.fillRect(71,189,498,2);
 for(let i=-3;i<=3;i++)dot(320+i*83,190,i===3?22:8,i===3?'#a2f7d0':'#edf8ff');
 dot(320+x*83,190,16,'#ff965f');dot(320+x*83,190,8,'#132941');
}
async function renderClip(){
 const ctx=new AudioContext(),sink=ctx.createMediaStreamDestination(),stream=c.captureStream(25);
 await ctx.resume();stream.addTrack(sink.stream.getAudioTracks()[0]);
 const rec=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp8,opus'}),parts=[];
 rec.ondataavailable=e=>parts.push(e.data);
 const done=new Promise(resolve=>rec.onstop=resolve);
 const clock=ctx.createConstantSource();clock.offset.value=0;clock.connect(sink);clock.start();
 rec.start();
 for(let i=0;i<3;i++){
  const osc=ctx.createOscillator(),gain=ctx.createGain();
  gain.gain.value=.08;osc.frequency.value=330+i*110;osc.connect(gain).connect(sink);
  osc.start();osc.stop(ctx.currentTime+.18);
  for(let k=0;k<15;k++){draw(i+(k+1)/15);await new Promise(r=>setTimeout(r,40))}
 }
 rec.stop();await done;stream.getTracks().forEach(t=>t.stop());await ctx.close();
 const blob=new Blob(parts,{type:'video/webm'}),v=document.createElement('video');
 v.src=URL.createObjectURL(blob);v.muted=true;await v.play();
 const data=await new Promise(resolve=>{const r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.readAsDataURL(blob)});
 const audio=await new OfflineAudioContext(1,1,48000).decodeAudioData(await blob.arrayBuffer());
 const pcm=audio.getChannelData(0),pulses=[];
 let last=-48000;
 for(let i=0;i<pcm.length;i++){
  if(Math.abs(pcm[i])>.02){
   if(i-last>9600)pulses.push(i/48000);
   last=i;
  }
 }
 return {width:v.videoWidth,height:v.videoHeight,data,pulses,duration:audio.duration};
}
 return renderClip();
}
