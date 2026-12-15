'use strict';

const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const manifest=require('../tests/fixtures/nda_examples.json').examples.find(x=>x.id==='logicbio-alexion');
const site=new URL(process.env.CT_SITE||'http://127.0.0.1:8047/');
assert(['localhost','127.0.0.1'].includes(site.hostname));
const dry=process.argv.includes('--rehearse');
const dir=process.env.CT_FOOTAGE||'output/video';
const basename=dry?'Rehearsal':'ClauseTrace-Walkthrough';
const filename=ext=>path.join(dir,basename+ext);
const input=process.env.CT_PUBLIC_PAIR||'.local/nda-examples/logicbio-alexion';
const files=manifest.documents.map(({file,text_sha256},i)=>{
  const buffer=fs.readFileSync(path.join(input,file));
  assert.equal(createHash('sha256').update(buffer).digest('hex'),text_sha256);
  return {name:i?'First amendment.txt':'LogicBio and Alexion.txt',mimeType:'text/plain',buffer};
});
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,Math.max(0,ms)));
const viewport={width:1440,height:810};
const fps=24;

async function capture(context,page){
  const session=await context.newCDPSession(page);
  const ff=spawn('ffmpeg',['-nostdin','-loglevel','error','-n','-f','image2pipe','-framerate',String(fps),
    '-vcodec','mjpeg','-i','pipe:0','-an','-vf','scale=1920:1080:flags=lanczos:out_color_matrix=bt709,format=yuv420p',
    '-c:v','libx264','-threads','4','-preset','veryfast','-crf','15','-colorspace','bt709',
    '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',filename('.partial.mp4')],
    {stdio:['pipe','ignore','inherit']});
  let frame,frames=0,updates=0,failed;
  ff.stdin.on('error',e=>{failed=e});
  const finished=once(ff,'close');
  ff.on('exit',code=>{if(code)failed=new Error('Encoder exited with status '+code)});
  session.on('Page.screencastFrame',e=>{
    frame=Buffer.from(e.data,'base64');
    updates++;
    session.send('Page.screencastFrameAck',{sessionId:e.sessionId}).catch(()=>{});
  });
  await session.send('Page.startScreencast',{format:'jpeg',quality:97,maxWidth:1920,maxHeight:1080,everyNthFrame:1});
  for(let i=0;i<200&&!frame;i++)await sleep(25);
  assert(frame,'No live browser frames');
  const start=performance.now();
  const seconds=()=>(performance.now()-start)/1000;
  // Chrome emits frames only on paint. Keep the wall clock running while the screen is still.
  const pump=()=>{
    const target=Math.floor(seconds()*fps);
    while(frames<target&&!ff.stdin.writableNeedDrain&&!failed){
      frames++;
      ff.stdin.write(frame);
    }
  };
  const timer=setInterval(pump,10);
  return {
    seconds,
    async stop(){
      clearInterval(timer);
      await session.send('Page.stopScreencast');
      ff.stdin.end();
      const [code]=await finished;
      if(failed)throw failed;
      assert.equal(code,0);
      console.log({frames,updates,seconds:frames/fps});
      assert(updates>50&&frames>0);
    }
  };
}

function showPointer(){
  document.addEventListener('DOMContentLoaded',()=>{
    const ns='http://www.w3.org/2000/svg';
    const cursor=document.createElementNS(ns,'svg');
    cursor.setAttribute('width','25');
    cursor.setAttribute('height','30');
    cursor.setAttribute('aria-hidden','true');
    const arrow=document.createElementNS(ns,'path');
    arrow.setAttribute('d','M2 2 3 24 9 18 14 28 18 26 13 16 22 16Z');
    arrow.setAttribute('fill','#14241f');
    arrow.setAttribute('stroke','#fff');
    arrow.setAttribute('stroke-linejoin','round');
    arrow.setAttribute('stroke-width','1.7');
    cursor.append(arrow);
    Object.assign(cursor.style,{position:'fixed',left:'0',top:'0',pointerEvents:'none',zIndex:'2147483647',
      filter:'drop-shadow(0 1px 1.5px #0004)',transform:'translate(-40px,-40px)'});
    document.body.append(cursor);
    window.addEventListener('mousemove',e=>cursor.style.transform='translate('+(e.clientX-2)+'px,'+(e.clientY-2)+'px)');
    window.addEventListener('mousedown',()=>cursor.style.scale='.87');
    window.addEventListener('mouseup',()=>cursor.style.scale='1');
  });
}

async function run(){
  fs.mkdirSync(dir,{recursive:true});
  if(!dry)assert(!fs.existsSync(filename('.mp4'))&&!fs.existsSync(filename('.partial.mp4')),'Use a new CT_FOOTAGE directory');
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-timer-throttling','--disable-renderer-backgrounding']});
  let recorder,page,complete=false;
  try{
    const context=await browser.newContext({viewport,deviceScaleFactor:4/3,locale:'en-GB',timezoneId:'Asia/Kolkata'});
    await context.addInitScript(showPointer);
    page=await context.newPage();
    const errors=[];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+new URL(r.url()).pathname)});
    await page.goto(new URL('/agreements',site).href,{waitUntil:'networkidle'});
    const find=s=>page.locator(s).first();
    await find('#choose').waitFor();
    await page.evaluate(()=>document.fonts.ready);
    await sleep(700);
    const started=performance.now();
    recorder=dry?{seconds:()=>(performance.now()-started)/1000}:await capture(context,page);
    const log=[];
    const mark=label=>{
      const time=Number(recorder.seconds().toFixed(2));
      log.push({time,label});
      console.log(time,label);
      fs.writeFileSync(filename('.json'),JSON.stringify(log,null,2)+'\n');
    };
    const at=async seconds=>sleep(dry?130:(seconds-recorder.seconds())*1000);
    const rest=ms=>sleep(dry?90:ms);
    const snap=async name=>{
      if(dry)await page.screenshot({path:path.join(dir,name+'.png'),scale:'css'});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    };
    let x=1440,y=805;
    const ease=t=>t*t*(3-2*t);
    async function move(tx,ty,ms=1020){
      const n=dry?1:Math.round(ms/24), t=performance.now();
      for(let i=1;i<=n;i++){
        const k=ease(i/n);
        await page.mouse.move(x+(tx-x)*k,y+(ty-y)*k-14*Math.sin(k*Math.PI));
        if(!dry)await sleep(t+ms*i/n-performance.now());
      }
      x=tx;y=ty;
    }
    async function scroll(pixels,ms=1450){
      const n=dry?1:Math.round(ms/30), t=performance.now();
      let last=0;
      for(let i=1;i<=n;i++){
        const pos=Math.round(pixels*ease(i/n));
        if(pos!==last)await page.mouse.wheel(0,pos-last);
        last=pos;
        if(!dry)await sleep(t+ms*i/n-performance.now());
      }
      await sleep(245);
    }
    async function frame(selector,top=90){
      await move(1386,580,720);
      const box=await find(selector).boundingBox();
      assert(box,selector);
      await scroll(box.y-top);
    }
    async function click(selector){
      const target=find(selector);
      await target.waitFor();
      const box=await target.boundingBox();
      assert(box,selector);
      const tx=box.x+Math.min(box.width*.47,149),ty=box.y+box.height*.52;
      assert(ty>0&&ty<viewport.height,selector+' outside viewport at '+ty);
      await move(tx,ty);
      assert(await target.evaluate((node,p)=>node.contains(document.elementFromPoint(p.x,p.y)),{x:tx,y:ty}),selector);
      await rest(400);
      await page.mouse.down();await rest(120);await page.mouse.up();
    }
    async function select(selector,i){
      const [picker]=await Promise.all([page.waitForEvent('filechooser'),click(selector)]);
      await rest(850);
      await picker.setFiles(files[i]);
      await page.waitForFunction(word=>document.querySelector('#previewBody').innerText.includes(word),i?'FIRST AMENDMENT':'CONFIDENTIALITY AGREEMENT');
      mark(i?'Amendment selected':'NDA selected');
      await move(1330,650,1060);
    }
    async function ask(question,expected,file,section,name){
      await click('#question');
      await page.keyboard.press('ControlOrMeta+a');
      await page.keyboard.press('Backspace');
      await rest(330);
      mark(name+' question');
      await page.keyboard.type(question,{delay:dry?4:70});
      await rest(1500);
      const [response]=await Promise.all([
        page.waitForResponse(r=>r.url().endsWith('/api/agreements')&&r.request().method()==='POST',{timeout:135000}),
        click('#ask button[type=submit]')
      ]);
      assert(response.ok());
      const data=await response.json();
      assert.equal(data.selection,'grounded');
      assert.match(data.answer,expected);
      const first=data.citations[0].sources[0];
      assert.equal(first.file,file);
      assert.equal(first.section,section);
      await page.waitForFunction(words=>document.querySelector('.directText')?.innerText.includes(words),name==='Earlier'?'five (5)':name==='Later'?'three (3)':'Chancery');
      mark(name+' answer');
      await move(1315,430,770);
      await snap(name);
    }
    mark('Opening');
    await snap('Intro');
    await at(58);
    await select('#choose',0);
    await snap('Original');
    await at(71);
    await move(1102,506);
    await scroll(215,2250);
    await at(81);
    await select('#add',1);
    await snap('Amendment');
    await at(96);
    await click('#previewTabs button:first-child');
    await rest(3200);
    await click('#previewTabs button:last-child');
    await at(106);
    await click('#start');
    await find('#reviewView').waitFor({timeout:85000});
    mark('Comparison');
    await move(1330,674);
    const changes=await page.locator('.revisionPair strong').allTextContents();
    assert.match(changes.join(' ').replace(/\s+/g,' '),/five \(5\) years three \(3\) years/);
    await snap('Compare');
    await at(119);
    await move(781,477);
    await rest(2100);
    await move(1249,477,1410);
    const q='how long do confidentiality obligations survive termination?';
    await at(130);
    await ask('As of July 21, 2022, '+q,/five \(5\)\s+years/,1,'4.2','Earlier');
    await rest(7200);
    await at(171);
    await frame('.directAnswer',65);
    await click('.boundLinks summary');
    mark('Original source');
    await rest(470);
    await frame('.boundLinks',280);
    await snap('OriginalSource');
    await at(189);
    await click('.boundLinks summary');
    await frame('#ask',190);
    await at(197);
    await ask('As of July 22, 2022, '+q,/three \(3\)\s+years/,2,'4.2','Later');
    await rest(8800);
    await at(224);
    await frame('.directAnswer',52);
    await click('.boundLinks summary');
    mark('Amended source');
    await frame('.boundLinks',387);
    await snap('AmendedSource');
    const pathButtons=page.locator('.boundLinks .sourcePath button');
    assert.equal(await pathButtons.count(),3);
    await rest(1300);
    for(const step of await pathButtons.all()){
      const b=await step.boundingBox();
      await move(b.x+b.width*.57,b.y+b.height*.76,870);
      await rest(850);
    }
    await move(1370,585);
    await at(240);
    await click('.boundLinks summary');
    await frame('#ask',190);
    await at(248);
    await ask('Which court has jurisdiction?',/Chancery/,2,'6.4','Jurisdiction');
    assert.match(await find('#timeline [aria-pressed=true]').innerText(),/6\.4/);
    await rest(6500);
    await at(269);
    await frame('.directAnswer',65);
    await click('.boundLinks summary');
    mark('Court source');
    await frame('.boundLinks',280);
    await snap('CourtSource');
    await at(285);
    await click('.boundLinks summary');
    await frame('#ask',190);
    await at(294);
    await click('#end');
    await page.getByText('Review ended.',{exact:true}).waitFor();
    mark('Review closed');
    assert.equal(await find('#base').inputValue(),'');
    assert.equal(await find('#reading').innerText(),'');
    await at(305);
    await click('#demo');
    await find('.scores').waitFor();
    await page.evaluate(()=>document.fonts.ready);
    mark('Official accuracy');
    await move(1309,546);
    await snap('Results');
    await at(329);
    await frame('.score-table',22);
    mark('Per-question measurements');
    await snap('Latency');
    await at(350);
    await frame('.uploadStudy',65);
    mark('Separate upload study');
    await snap('Study');
    await at(373);
    await frame('.scores',360);
    await move(1390,760);
    await at(389);
    assert.deepEqual(errors,[]);
    mark('End');
    complete=true;
  }finally{
    try{
      if(recorder?.stop)await recorder.stop();
    }finally{
      if(page&&!page.isClosed()&&await page.locator('#end').isVisible()){
        await page.click('#end').catch(()=>{});
        await page.getByText('Review ended.',{exact:true}).waitFor({timeout:8000}).catch(()=>{});
      }
      await browser.close();
    }
  }
  if(complete&&!dry)fs.renameSync(filename('.partial.mp4'),filename('.mp4'));
}
run().catch(e=>{console.error(e.message);process.exitCode=1});
