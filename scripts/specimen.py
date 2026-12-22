"""Export an exact, pixel-aligned comparison of finished overlays. Optional argument is Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys, base64
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None,args=['--disable-gpu'])
    page=b.new_page(offline=True)
    page.goto(Path('index.html').absolute().as_uri())
    image=page.evaluate("""async()=>{
      await document.fonts.ready;
      const F=ProgressBard,frame=document.createElement('canvas'),canvas=document.createElement('canvas')
      canvas.width=1920;canvas.height=1310
      const g=canvas.getContext('2d')
      g.fillStyle='#1b2526';g.fillRect(0,0,1920,1310)
      function title(s,x,y,f,c){g.fillStyle=c;g.font=f;g.fillText(s,x,y)}
      title('Progress Bard',77,102,'bold 66px Georgia,serif','#fff6e2')
      title('A FIELD GUIDE TO COMPACT LABELS',1234,90,'28px monospace','#edb889')
      const treatments=[
        [F.dense,'folio','han','01    FOLIO','Traditional Chinese','16 chapters'],
        [F.dense,'tide','kanji','02    TIDE','Japanese','16 chapters'],
        [F.dense,'signal','emoji','03    SIGNAL','Emoji with fallback','16 chapters'],
        [bindingStudy,'folio','han','04    FOCUS','The active group expands','48 chapters']
      ]
      treatments.forEach(([p,type,compact,n,d,qty],i)=>{
        const y=154+i*284
        g.fillStyle='#405052';g.fillRect(77,y,1766,2)
        title(n,77,y+55,'bold 27px monospace','#edb889')
        title(d,398,y+55,'30px Arial,sans-serif','#fff5da')
        title(qty,1629,y+55,'25px monospace','#c2d5d0')
        F.render(frame,{...p,type,compact},i===3?45.1:10.2,1920,1080)
        g.drawImage(frame,0,825,1920,203,0,y+64,1920,203)
      })
      return canvas.toDataURL().split(',')[1]
    }""")
    out=Path('out/compact-labels.png')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(base64.b64decode(image))
