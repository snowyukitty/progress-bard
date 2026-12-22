"""Generate label capacity observations. Run from root with optional browser path."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json, sys
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None, args=['--disable-gpu'])
    page=b.new_page(offline=True)
    page.goto(Path('index.html').absolute().as_uri())
    out=page.evaluate("""async()=>{
      await document.fonts.ready;
      const B=ProgressBard,cv=document.createElement('canvas'),rows=[];
      for(const n of [16,32,48,96,180,500]){
        const chapters=Array.from({length:n},(_,i)=>({...B.dense.chapters[i%16],start:i*1.5,id:'mark'+i}));
        for(const [w,h] of [[1920,1080],[1080,1920]])for(const compact of ['plain','auto','han','kanji','emoji']){
          const p={...B.dense,chapters,duration:1.5*n,compact};
          const result=B.render(cv,p,0,w,h),counts={};
          let over=0,dupes=0;
          result.plan.forEach((l,i)=>{
            counts[l.kind]=(counts[l.kind]||0)+1;
            if(l.width>l.budget+.00001)over++;
            if(i&&l.text&&l.text===result.plan[i-1].text)dupes++;
          });
          rows.push({n,w,h,compact,counts,over,dupes});
        }
      }
      return rows;
    }""")
    assert len(out)==60 and all(not row['over'] for row in out)
    print(json.dumps({'note':'Folio at 116%, evenly spaced copies of the sixteen demo cues. Widths measure fit, not comprehension.','browser':b.version,'rows':out},ensure_ascii=False,indent=2))
