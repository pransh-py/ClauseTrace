// Render a 9:16 instrument-only launch cut from the captured interface.
const fs=require('node:fs');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const {chromium}=require("playwright");
const input=process.env.CT_FOOTAGE||".local/footage", out="output/video";
const fps=24, duration=32;
fs.mkdirSync(out,{recursive:true});
const scenes=[
 [0,3.9,"before","DEAL ROOM  /  3 JUL 2014",["The deal closed.","Which files can move?"],"Four requests. One earlier disclosure.",0,610],
 [3.9,7.9,"excluded","01  /  VERIFY THE TRANSACTION",["Same company.","Different deal."],"Buying one plant cannot prove a six-plant sale.",275,344],
 [7.9,11.8,"proof","02  /  OPEN THE SOURCE",["Find the record","that proves closing."],"The SEC filing puts the sale on 3 July.",0,552],
 [11.8,16,"map","03  /  FOLLOW THE LINKS",["Two files move","to counsel."],"The lender never depended on closing.",0,517],
 [16,20.2,"riya","04  /  INSPECT THE HOLD",["Riya still needs","a reason to see it."],"Check the purpose against the original NDA.",0,312],
 [20.2,24.5,"prior","05  /  INVESTIGATE THE PAST",["Yesterday’s share","still needs review."],"A later filing cannot authorize a past share.",0,312],
 [24.5,28.6,"three","06  /  REHEARSE THE RELEASE",["Add purpose proof.","A third file moves."],"Save a scenario. File access stays unchanged.",0,360],
 [28.6,32,"","CLAUSETRACE",["Know what changed.","Show the source."],"Built with SelfGraph and HydraDB.",0,0]
];
const soundfile=input+"/notes.f32";
function score(){
  const sr=44100, buffer=new Float32Array(duration*sr);
  function note(t,f,length,amp){
    for(let i=0;i<sr*length;i++){
      const u=i/sr,n=Math.floor(sr*t)+i;
      if(n>=buffer.length)break;
      const wave=Math.sin(2*Math.PI*u*f)+.19*Math.sin(2*Math.PI*u*f*2.001)+.045*Math.sin(2*Math.PI*u*f*3.98);
      const env=Math.min(1,u/.016)*Math.exp(-4.6*u/length)*Math.min(1,(length-u)*9);
      buffer[n]+=wave*amp*env;
    }
  }
  const chords=[[146.83,220,329.63,369.99],[123.47,185,277.18,369.99],[98,196,246.94,329.63],[110,164.81,220,329.63]];
  scenes.forEach(([t],i)=>{
    const chord=chords[i==7?0:i%4];
    note(t,chord[0],3.4,.135);
    for(let j=0;j<6;j++) note(t+j*.51,chord[[1,3,2,1,2,3][j]]*(j===1?2:1),1.6,j%3?.047:.088);
    if(i)note(t+.17,880,.18,.021);
  });
  fs.writeFileSync(soundfile,Buffer.from(buffer.buffer));
}
(async()=>{
 score();
 const browser=await chromium.launch({channel:"chrome",headless:true});
 const page=await browser.newPage();
 const blobs=Object.fromEntries(scenes.filter(s=>s[2]).map(s=>[s[2],"data:image/png;base64,"+fs.readFileSync(input+"/"+s[2]+".png").toString('base64')]));
 blobs.mark="data:image/svg+xml;base64,"+fs.readFileSync('clausetrace/static/mark.svg').toString('base64');
 const fonts=['funnel-sans','funnel-display'].map(n=>'url(data:font/woff2;base64,'+fs.readFileSync("clausetrace/static/"+n+".woff2").toString('base64')+')');
 await page.evaluate(async({blobs,scenes,fonts,duration})=>{
  for(const [i,name] of ['FunnelSans','FunnelDisplay'].entries()){
    const font=new FontFace(name,fonts[i],{weight:'400 600'});
    await font.load();document.fonts.add(font);
  }
  const photos={};
  for(const [k,v] of Object.entries(blobs)){const img=new Image();img.src=v;await img.decode();photos[k]=img}
  const cv=document.createElement("canvas");cv.width=1080;cv.height=1920;
  const c=cv.getContext("2d",{alpha:false});
  const brass='#e3d756',white='#fffefa',deep='#181715';
  const ease=x=>1-Math.pow(1-Math.max(0,Math.min(1,x)),3);
  function type(str,x,y,size,family='FunnelSans',weight=500,color=white,max=466){
   c.fillStyle=color;c.font=weight+' '+size+'px '+family+', sans-serif';c.fillText(str,x,y,max);
  }
  function pill(x,y,w,h,r,color){
   c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=color;c.fill();
  }
  window.renderAt=t=>{
    c.resetTransform();c.scale(2,2);c.fillStyle=deep;c.fillRect(0,0,540,960);
    const idx=scenes.findLastIndex(s=>s[0]<=t);
    const [start,end,key,section,lines,description,sy,sh]=scenes[idx];
    const dt=t-start,phase=dt/(end-start),arrival=ease(dt/.46);
    c.drawImage(photos.mark,39,63,28,28);
    type('ClauseTrace',74,86,25,'FunnelDisplay',550);
    type("PUBLIC EXAMPLE",382,83,12,'FunnelSans',600,brass);
    pill(40,108,460,1,1,'#504f46');pill(40,107,460*t/duration,2.5,1,brass);
    c.save();c.globalAlpha=Math.min(1,arrival+.2);
    if(key){
     type(section,40,146,13,'FunnelSans',600,brass);
     lines.forEach((line,i)=>type(line,39,202+i*48+15*(1-arrival),47,'FunnelDisplay',500,i===0?white:brass));
     const img=photos[key],cropHeight=Math.min(sh*2,img.height-sy*2);
     const w=Math.min(460,475*img.width/cropHeight)*(0.97+.03*arrival+.012*phase);
     const h=w*cropHeight/img.width,left=(540-w)/2,top=290+(470-h)/2+(1-arrival)*28;
     c.save();
     c.shadowColor='#17130d88';c.shadowBlur=40;c.shadowOffsetY=21;
     pill(left,top,w,h,15,white);c.restore();
     c.save();c.beginPath();c.roundRect(left,top,w,h,14);c.clip();
     c.drawImage(img,0,sy*2,img.width,cropHeight,left,top,w,h);c.restore();
     type(description,39,814,19,'FunnelSans',510,white,460);
     type("Fictional requests  /  SEC exhibits",40,847,14,'FunnelSans',420,"#bebdb0");
    } else {
     c.drawImage(photos.mark,39,259,72,72);
     type("ClauseTrace",38,414,68,'FunnelDisplay',520,white);
     lines.forEach((line,i)=>type(line,39,500+i*50+18*(1-arrival),46,'FunnelDisplay',480,i===0?brass:white));
     type("Review the five requests.",40,656,23,'FunnelSans',520);
     type(description,40,812,17,'FunnelSans',430,brass);
    }
    c.restore();
    return cv.toDataURL('image/jpeg',.965).split(',')[1];
  }
 },{blobs,scenes,fonts,duration});
 const proc=spawn("ffmpeg",["-v","error","-y","-f","image2pipe","-framerate",String(fps),"-vcodec","mjpeg","-i","pipe:0","-f","f32le","-ar","44100","-ac","1","-i",soundfile,"-c:v","libx264","-preset","veryfast","-threads","2","-crf","17","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",out+"/ClauseTrace-launch.mp4"],{stdio:['pipe','ignore','inherit']});
 try{
  for(let i=0;i<fps*duration;i++){
   const bytes=Buffer.from(await page.evaluate(t=>window.renderAt(t),i/fps),"base64");
   if(!proc.stdin.write(bytes))await once(proc.stdin,"drain");
   if(i%96===0)console.log(i/fps);
  }
  proc.stdin.end();const [code]=await once(proc,"exit");if(code)throw Error("Encoding failed");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
