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
const basename=dry?'Rehearsal':'ClauseTrace-Review';
const filename=ext=>path.join(dir,basename+ext);
const input=process.env.CT_PUBLIC_PAIR||'.local/nda-examples/logicbio-alexion';
const files=manifest.documents.map(({file,text_sha256},i)=>{
  const buffer=fs.readFileSync(path.join(input,file));
  assert.equal(createHash('sha256').update(buffer).digest('hex'),text_sha256);
  return {name:i?'First amendment.txt':'LogicBio and Alexion.txt',mimeType:'text/plain',buffer};
});
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,Math.max(0,ms)));
const viewport={width:1440,height:810};
const fps=30;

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
  await session.send('Page.startScreencast',{format:'jpeg',quality:96,maxWidth:1920,maxHeight:1080,everyNthFrame:1});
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
      if(dry){
        await page.waitForTimeout(340);
        await page.screenshot({path:path.join(dir,name+'.png'),scale:'css'});
      }
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    };
    let x=1440,y=805;
    const ease=t=>t*t*(3-2*t);
    async function move(tx,ty,ms=1020){
      const n=dry?1:Math.round(ms/17), t=performance.now();
      for(let i=1;i<=n;i++){
        const k=ease(i/n);
        await page.mouse.move(x+(tx-x)*k,y+(ty-y)*k-14*Math.sin(k*Math.PI));
        if(!dry)await sleep(t+ms*i/n-performance.now());
      }
      x=tx;y=ty;
    }
    async function scroll(pixels,ms=1450){
      const n=dry?1:Math.round(ms/18), t=performance.now();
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
    async function point(selector,ms=1100){
      const r=await find(selector).boundingBox();
      assert(r,selector);
      await move(r.x+r.width*.67,r.y+r.height*.78,ms);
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
      await find('.directText').waitFor();
      assert.match(await find('.directText').textContent(),expected);
      assert.equal(await find('#cutoff').inputValue(),name==='Earlier'?'2022-07-21':'2022-07-22');
      assert.equal(await find('#changeList').isVisible(),false);
      mark(name+' answer');
      await move(1315,430,770);
      await snap(name);
    }
    mark('Opening');
    await snap('Intro');
    await at(28.5);
    await click('#architecture');
    await find('#how').waitFor();
    mark('Architecture');
    await move(1352,621);
    await snap('Architecture');
    await at(34);
    await point('.stages li:first-child svg');
    await at(38);
    await point('.stages li:nth-child(2) svg');
    await at(42);
    await point('.graphStore svg');
    await at(46);
    await point('.queryIn');
    await at(49);
    await point('.stages li:nth-child(4) svg');
    await at(53);
    await point('.stages li:last-child svg');
    await at(58);
    await click('#returnHome');
    await find('#choose').waitFor();
    mark('Back to upload');
    await at(62);
    await select('#choose',0);
    await snap('Original');
    await at(74);
    await move(1102,506);
    await scroll(215,2250);
    await at(84);
    await select('#add',1);
    await snap('Amendment');
    await at(99);
    await click('#previewTabs button:first-child');
    await rest(3200);
    await click('#previewTabs button:last-child');
    await at(110);
    await click('#start');
    await find('#reviewView').waitFor({timeout:85000});
    mark('Comparison');
    await move(1330,674);
    const changes=await page.locator('.revisionPair strong').allTextContents();
    assert.match(changes.join(' ').replace(/\s+/g,' '),/five \(5\) years three \(3\) years/);
    await snap('Compare');
    await at(119);
    await point('.revisionPair button:first-child');
    await rest(2900);
    await point('.revisionPair button:last-child',1400);
    await move(1338,658);
    const q='how long do confidentiality obligations survive termination?';
    await at(134);
    await ask('As of July 21, 2022, '+q,/five \(5\)\s+years/,1,'4.2','Earlier');
    await rest(9200);
    await at(170);
    await point('.directText mark');
    await rest(2600);
    await point('.boundLinks summary');
    await rest(2400);
    await move(1338,658);
    await at(185);
    await ask('As of July 22, 2022, '+q,/three \(3\)\s+years/,2,'4.2','Later');
    await rest(8500);
    await at(211);
    const route='.boundLinks .sourcePath';
    assert.equal(await page.locator(route+' button').count(),3);
    await point(route+' li:first-child button');
    await rest(1800);
    await click(route+' li:nth-child(2) button');
    await find('#sourceViewer[open]').waitFor();
    assert.match(await find('#sourceText').innerText(),/replaced in its entirety/);
    mark('Replacement instruction');
    await move(1250,605);
    await snap('Instruction');
    await at(227);
    await click('#closeSource');
    await rest(1500);
    await point(route+' li:last-child button');
    await at(237);
    await ask('When does the agreement end?',/July\s+22, 2024/,2,'4.1','End date');
    await rest(7300);
    await at(258);
    await point('.answerBody mark',1200);
    await move(1338,640);
    await at(269);
    await ask('Do we have to destroy electronic backup files?',/automatic or routine archiving/i,1,'3.6','Backups');
    await rest(7800);
    await at(291);
    await point('.boundLinks summary');
    await move(1348,620);
    await at(306);
    await ask('Which court has jurisdiction?',/Chancery/,2,'6.4','Jurisdiction');
    assert.match(await find('#timeline [aria-pressed=true]').textContent(),/6\.4/);
    await rest(8500);
    await at(328);
    await click(route+' li:last-child button');
    await find('#sourceViewer[open]').waitFor();
    assert.match(await find('#sourceText').innerText(),/Chancery/);
    mark('Court source');
    await move(1356,628);
    await snap('CourtSource');
    await at(344);
    await click('#closeSource');
    await at(349);
    await click('#backToChanges');
    await find('#changeList').waitFor();
    mark('Return to changes');
    await move(1341,645);
    await at(360);
    await click('#end');
    await page.getByText('Review ended.',{exact:true}).waitFor();
    mark('Review closed');
    assert.equal(await find('#base').inputValue(),'');
    assert.equal(await find('#reading').innerText(),'');
    await at(371);
    await click('#demo');
    await find('.scores').waitFor();
    await page.evaluate(()=>document.fonts.ready);
    assert.equal(await page.locator('.uploadStudy').count(),0);
    assert(!/free-form questions|independent research/i.test(await find('main').innerText()));
    mark('ContractNLI accuracy');
    await move(1309,546);
    await snap('Results');
    await at(396);
    await frame('.score-table',22);
    mark('ContractNLI latency and cost');
    await snap('Latency');
    await at(429);
    await frame('.scores',360);
    await move(1390,760);
    mark('Final comparison');
    await snap('Final');
    await at(453);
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
