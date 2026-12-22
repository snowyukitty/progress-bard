"""Offline browser integration test. python tests/studio.py [path to chromium]"""
from playwright.sync_api import sync_playwright
import sys, tempfile, subprocess, json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw, tempfile.TemporaryDirectory() as d:
    b=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None,args=['--disable-gpu'])
    page=b.new_page(offline=True,accept_downloads=True)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((root/'index.html').as_uri())
    page.evaluate("""()=>{
      const F=ProgressBard,assert=(v,name)=>{if(!v)throw Error(name)};
      assert(F.seconds('1:02:03.450')===3723.45,'hours');
      assert(F.parse('00:00 開頭\\n00:01.5 測試',3)[1].start===1.5,'fraction');
      for(const s of ['00:02 a','0 a\\n0 b','0 a\\n2 b','0 a\\n1:92 b']){
        let rejected=false;try{F.parse(s,2)}catch(e){rejected=true}
        assert(rejected,'invalid timeline '+s)
      }
      const pc=document.createElement('canvas');
      for (const type of ['folio','signal','tide']){
        const p={...F.dense,type,compact:'emoji'};
        const get=t=>{const info=F.render(pc,p,t,960,540);assert(info.plan.every(row=>row.width<=row.budget+1e-5),'measured budget');return pc.toDataURL()};
        const a=get(4.5);get(9.123);get(.12);assert(get(4.5)===a,'seek mismatch');
        const previous=F.render(pc,p,4.5,960,540).plan[0].text;
        p.chapters=structuredClone(p.chapters);p.chapters[0].emoji='💡';
        assert(F.render(pc,p,4.5,960,540).plan[0].text!==previous,'stale layout')
      }
      const cv=document.createElement('canvas'),p={...F.demo,duration:10,chapters:[{start:0,title:'序'},{start:1,title:'這個章節標題特別長'},{start:1.11,title:'Fukuoka 福岡'}]};
      for(const layout of ['time','equal','text'])for(const type of Object.keys(F.styles))for(const position of ['top','bottom'])for(const [w,h] of [[640,360],[360,640]]){
        let prev=-1;
        for(const t of [0,.999,1,1.1,1.11,5,10]){
          const q=F.render(cv,{...p,layout,type,position},t,w,h);
          assert(q.active===(t<1?0:t<1.11?1:2),'active '+t);
          assert(Number.isFinite(q.head)&&q.head>=prev,'monotonic head '+t);prev=q.head;
          if(t===1){
            if(layout==='time')assert(Math.abs(q.head-w*.132)<.01,'width');
            if(layout==='equal')assert(Math.abs(q.head-w*(.04+.92/3))<.01,'equal width');
            const pix=cv.getContext('2d').getImageData(0,0,w,h).data;
            assert(pix[(Math.floor(h/2)*w+Math.floor(w/2))*4+3]===0,'center alpha');
            assert(pix.some((v,i)=>i%4===3&&v>0),'empty frame')
          }
        }
      }
    }""")
    # English titles open in auto: short words, emoji and numbers, never Hanzi by default
    assert 'Hanzi' not in page.text_content('#summary')
    page.click('#compact [value=han]')
    assert '16 Hanzi' in page.text_content('#summary')
    page.click('#compact [value=auto]')
    page.click('#denseStudy')
    assert '21–25' in page.text_content('#notice')
    page.evaluate('''()=>{
       const cv=document.createElement('canvas');
       for(const type of ['folio','tide','signal'])for(const [w,h] of [[1920,1080],[1080,1920]])for(const time of [0,1.6,7.9,8,9.999,10,90,95.999,96]){
         const r=ProgressBard.render(cv,{...bindingStudy,type},time,w,h),j=r.active-r.focus.first;
         if(!r.focus.localMarks[j]||r.focus.localMarks.some(s=>s.width>s.budget+.001))throw Error('Missing or overflowing focus mark')
       }
    }''')
    page.click('#resetDemo')
    page.click('#compact [value=emoji]')
    page.click('.row:first-child .mark')
    page.fill('#emoji','👩🏽‍💻')
    page.fill('#short','Sun')
    page.click('#applyMark')
    assert page.locator('.row:first-child .mark').text_content()=='👩🏽‍💻'
    page.click('#batch')
    page.fill('#raw',page.input_value('#raw').replace('First light at the harbor','Early light'))
    page.click('#apply')
    with page.expect_download() as dl:page.click('#save')
    marks=Path(d)/'marks.json'
    dl.value.save_as(marks)
    first=json.loads(marks.read_text(encoding='utf8'))['chapters'][0]
    assert first['emoji']=='👩🏽‍💻' and first['id']=='sea-01' and first['short']=='Sun'
    page.click('#resetDemo')
    page.click('#split');assert page.locator('.row').count()==17
    page.click('#undo');assert page.locator('.row').count()==16
    page.click('#batch');page.fill('#raw','WEBVTT\n\n00:00.000 --> 00:00.430\n進場\n\n00:00.500 --> 00:01.000\n最後看海')
    page.fill('#target','2');page.fill('#batchDuration','00:01');page.click('#draft')
    assert '最後' not in page.input_value('#raw') and '看海' in page.input_value('#raw')
    page.click('#apply');assert page.locator('.row').count()==2
    page.click('#gallery [value=cat]');page.click('#position [value=top]');page.select_option('#aspect','9:16')
    with page.expect_download() as dl:page.click('#save')
    project=Path(d)/'demo.json';dl.value.save_as(project)
    assert json.loads(project.read_text(encoding='utf8'))['position']=='top'
    page.click('#resetDemo');page.set_input_files('#projectFile',project);page.wait_for_function('document.querySelector("#count").textContent==="2"')
    page.click('#export');page.select_option('#res','720x1280');page.select_option('#fps','24')
    with page.expect_download() as dl:page.click('#mov')
    output=Path(d)/'movie.mov';dl.value.save_as(output)
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_streams',str(output)]))['streams'][0]
    assert (meta['codec_name'],meta['pix_fmt'],meta['width'],meta['height'],int(meta['nb_frames']))==('qtrle','argb',720,1280,24)
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(output),'-f','null','-'],check=True)
    page.keyboard.press('Escape')
    video=Path(d)/'video.webm'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=navy:s=640x360:r=24:d=2','-c:v','libvpx','-threads','2',str(video)],check=True)
    page.set_input_files('#source',video)
    page.wait_for_function('document.querySelector("#film").readyState>=1',timeout=7000)
    assert page.input_value('#duration')=='00:02'
    page.click('#play');page.wait_for_timeout(240);page.click('#play')
    assert page.evaluate('document.querySelector("#film").currentTime')>0
    for vw in [375,768,950,1440]:
        page.set_viewport_size({'width':vw,'height':860})
        assert page.evaluate("document.body.scrollWidth<=innerWidth"),vw
    assert not errors,errors
    print('PASS 1,092 renders, boundary/alpha, invalid input, chapter editing, VTT, JSON, browser MOV, video preview, 4 viewport widths')
