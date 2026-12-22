"""Unit tests and a complete local round trip using an invented silent fixture."""
from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib
import io
import json
import sys
import os
import subprocess
import unittest
from bard import HERE, main, sample_plan, cues, get_job, load
import score
from score import Score

PROJECT = {"duration":2,"chapters":[
    {"start":0,"title":"Gap","short":"G","han":"門","kanji":"門","emoji":"🚪"},
    {"start":1,"title":"After","short":"A","han":"後","kanji":"後","emoji":"🌳"}]}
TIDE = load(HERE/"tide.json")
DOT = {"draw":"box","x":"p*800","y":0,"w":100,"h":30}
SCENE = {"version":1,"layers":[DOT]}


class Programs(unittest.TestCase):
    def test_rejects_invalid_operations(self):
        for expression in ["open(1)", "().__class__", "t.__dict__", "3**999", "exec(1)", "nan",
                           "math.cos(t)", "abs(3,5)", "True", "s", "[q]", "a"*600]:
            with self.subTest(expression), self.assertRaises(ValueError):
                Score(PROJECT,{"version":1,"layers":[dict(DOT,x=expression)]})
        for layer in [dict(DOT,each=5001),dict(DOT,let={"pi":2}),dict(DOT,url="bad"),
                      dict(draw="curve",each=500,samples=300,x="s",y="s")]:
            with self.assertRaises(ValueError):
                Score(PROJECT,{"version":1,"layers":[layer]})
        with self.assertRaisesRegex(ValueError,"layer 1"):
            Score(PROJECT,{"version":1,"layers":[dict(DOT,x="1/(t-1)")]}).frame(1,640,360)

    def test_seek_and_boundary(self):
        score = Score(PROJECT,TIDE)
        for size in [(480,270),(270,480)]:
            late,k,_=score.frame(1,*size)
            self.assertEqual(k,1)
            early,k,_=score.frame(.999,*size)
            self.assertEqual(k,0)
            self.assertNotEqual(early.tobytes(),late.tobytes())
            score.frame(0,*size)
            self.assertEqual(late.tobytes(),score.frame(1,*size)[0].tobytes())
            self.assertEqual(late.getchannel("A").getextrema(),(0,255))
        self.assertEqual(score.frame(2,480,270)[1],1)
        with self.assertRaises(ValueError):
            Score(dict(PROJECT,chapters=[{"start":.1,"title":"bad"}]),TIDE)

    def test_samples_and_captions(self):
        times=[x["time"] for x in sample_plan(PROJECT,12,6)]
        self.assertIn(1,times)
        self.assertIn(round(1-2/12,6),times)
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"clip.vtt"
            f.write_text("WEBVTT\n\n00:00.100 --> 00:00.400 align:start\nFirst\nline\n")
            self.assertEqual(cues(f),[dict(start=.1,end=.4,text="First line")])

    def test_whole_graphemes(self):
        class Count:
            getlength = staticmethod(len)
        old = score._regex
        try:
            for engine in (old, None):
                score._regex = engine
                for glyph in ("🇯🇵", "e\u0301", "👩🏽‍💻", "🏔️", "か\u3099"):
                    title = "A"+glyph+"BCD"
                    self.assertIn(score.fit_label(title, Count, len(glyph)+1), ("A…", ""))
                    self.assertEqual(score.fit_label(title, Count, len(glyph)+2),
                                     "A"+glyph+"…" if engine else "")
                self.assertEqual(score.fit_label("江上明月", Count, 3), "江上…")
        finally:
            score._regex = old

    def test_movie_roundtrip(self):
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            film, project = root/"source.mov", root/"chapters.json"
            job, output, review = root/"job", root/"master.mov", root/"inspection"
            subtitles = root/"voice.srt"
            subtitles.write_text("1\n00:00:00,500 --> 00:00:01,000\nStill.\n")
            project.write_text(json.dumps(PROJECT),encoding="utf8")
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=12:duration=2",
                         "-an","-c:v","mpeg4",str(film)],check=True)
            def invoke(*args):
                main(list(map(str,args)))
            invoke("prepare",film,project,"-o",job,"--captions",subtitles,"--samples",6)
            self.assertTrue((job/"source-01.png").exists())
            self.assertEqual(load(job/"captions.json")[0]["text"],"Still.")
            invoke("review",job,HERE/"tide.json","-o",review)
            self.assertTrue((review/"mattes-01.png").exists())
            self.assertTrue((review/"gray-01.png").exists())
            self.assertEqual(len(load(review/"audit.json")["samples"]),6)
            # No film access for normal offline export.
            renamed = film.rename(root/"hidden.mov")
            scene = review/"scene.json"
            invoke("render",job,scene,"-o",output)
            raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(output),"-pix_fmt","rgba","-f","rawvideo","-"])
            _,score=get_job(job,scene,None,0)
            stride=320*180*4
            self.assertEqual(len(raw),stride*24)
            for i in [21,0,12,11,23,4]:
                img,_,_=score.frame(i/12,320,180)
                self.assertEqual(raw[i*stride:(i+1)*stride],img.tobytes())
            invoke("render",job,scene,"-o",root/"proof.mp4","--video",renamed,"--at",.5,"--length",1)
            with self.assertRaisesRegex(ValueError,"fresh output"):
                invoke("render",job,scene,"-o",output)
            (job/"project.json").write_text("{}")
            with self.assertRaisesRegex(ValueError,"project changed"):
                invoke("review",job,scene,"-o",root/"invalid")
            self.assertFalse((root/"invalid").exists())


V2 = {"version":2,"band":200,
      "controls":{"motion":{"type":"number","label":"Motion","value":1,"min":0,"max":1},
                  "marks":{"type":"choice","label":"Marks","value":"short","options":["short","emoji","number"]},
                  "place":{"type":"choice","label":"Edge","value":"bottom","options":["bottom","top"]},
                  "ink":{"type":"color","label":"Ink","value":"#FF0000"}},
      "edge":"@place",
      "layers":[{"draw":"box","x":0,"y":0,"w":1000,"h":200,"color":"@ink"},
                {"draw":"box","x":"100+400*motion","y":20,"w":100,"h":100,"color":"#0000FF","opacity":0.5},
                {"draw":"text","field":"@marks","x":500,"y":150,"size":60,"color":"#FFFFFF"}]}


def variant(**controls):
    scene = json.loads(json.dumps(V2))
    for k,v in controls.items():
        scene["controls"][k]["value"] = v
    return scene


class Version2(unittest.TestCase):
    def test_controls_change_pixels_without_formulas(self):
        base,_,_ = Score(PROJECT,V2).frame(.5,400,300)
        self.assertEqual(base.getpixel((5,295))[:3],(255,0,0))
        self.assertEqual(Score(PROJECT,variant(ink="#00FF00")).frame(.5,400,300)[0].getpixel((5,295))[:3],(0,255,0))
        top,_,_ = Score(PROJECT,variant(place="top")).frame(.5,400,300)
        self.assertEqual(top.getpixel((5,5))[3],255)
        self.assertEqual(top.getpixel((5,295))[3],0)
        still,_,_ = Score(PROJECT,variant(motion=0)).frame(.5,400,300)
        self.assertNotEqual(still.tobytes(),base.tobytes())
        self.assertNotEqual(Score(PROJECT,variant(marks="number")).frame(.5,400,300)[0].tobytes(),base.tobytes())

    def test_marks_blend_inside_a_layer(self):
        layer = {"draw":"box","each":2,"x":"100*i","y":0,"w":200,"h":100,"color":["#FF0000","#0000FF"],
                 "opacity":"1-0.5*i"}
        for version, alpha in ((1,128),(2,255)):
            img,_,_ = Score(PROJECT,{"version":version,"edge":"top","band":100,"layers":[layer]}).frame(.5,1000,500)
            r,g,b,a = img.getpixel((150,50))
            self.assertEqual(a,alpha)  # v1 punches through, v2 blends blue over red
            if version == 2:
                self.assertTrue(r > 100 and b > 100)

    def test_reserve_opacity_and_reduced_motion(self):
        scene = dict(V2,reserve=[{"x":0,"y":.9,"w":.5,"h":.1,"label":"logo"}],opacity=.5)
        img,_,_ = Score(PROJECT,scene).frame(.5,400,300)
        self.assertEqual(img.getpixel((50,295))[3],0)
        self.assertEqual(img.getpixel((350,295))[3],128)
        quiet = Score(PROJECT,dict(V2,reducedMotion=True))
        self.assertEqual(quiet.quiet,1)
        for bad in [dict(V2,reserve=[{"x":.8,"y":0,"w":.5,"h":.1}]), dict(V2,opacity=2),
                    dict(V2,controls={"t":{"type":"number","value":0,"min":0,"max":1}}),
                    dict(V2,edge="@marks"), {**V2,"version":1}, dict(V2,layers=[dict(V2["layers"][0],color="@motion")])]:
            with self.subTest(bad=str(bad)[:80]), self.assertRaises(ValueError):
                Score(PROJECT,bad)

    def test_colour_emoji_only_where_asked(self):
        if score.emoji_file() is None:
            self.skipTest("no colour emoji font on this machine")
        emoji = variant(marks="emoji")
        img,_,_ = Score(PROJECT,emoji).frame(.5,400,300)
        colours = {img.getpixel((x,y))[:3] for x in range(150,250) for y in range(240,300)}
        self.assertGreater(len(colours),20)
        v1 = {"version":1,"layers":[{"draw":"text","field":"emoji","x":500,"y":75,"size":60}]}
        self.assertIsNone(Score(PROJECT,v1).emoji)
        self.assertEqual([r for r in score.runs("Bake 🔥 → ok")], [("Bake ",False),("🔥",True),(" → ok",False)])

    def test_deliver_and_desk(self):
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            film, project, job = root/"source.mp4", root/"chapters.json", root/"job"
            project.write_text(json.dumps(PROJECT),encoding="utf8")
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=12:duration=2",
                            "-an","-c:v","libx264","-pix_fmt","yuv420p",str(film)],check=True)
            main(["prepare",str(film),str(project),"-o",str(job),"--samples","6"])
            scene = root/"take.json"
            scene.write_text(json.dumps(V2),encoding="utf8")
            # This take names chapters but is not a progress bar: delivery refuses it unless told otherwise.
            with self.assertRaises(SystemExit):
                main(["deliver",str(job),str(scene),"-o",str(root/"refused")])
            refused = load(root/"refused"/"receipt.json")
            self.assertFalse(refused["passed"])
            self.assertFalse(refused["progress_contract"]["passed"])
            main(["deliver",str(job),str(scene),"-o",str(root/"out"),"--video",str(film),"--allow-non-bar"])
            receipt = load(root/"out"/"receipt.json")
            self.assertTrue(receipt["passed"])
            self.assertTrue(receipt["non_bar_allowed_by_operator"])
            main(["deliver",str(job),str(HERE/"baseline"/"edge-rail.json"),"-o",str(root/"bar")])
            bar = load(root/"bar"/"receipt.json")
            self.assertTrue(bar["passed"] and bar["progress_contract"]["passed"])
            self.assertFalse(bar["non_bar_allowed_by_operator"])
            self.assertEqual(receipt["master"]["frames"],24)
            self.assertTrue(all(r["decoded_matches_render"] for r in receipt["frame_checks"]))
            self.assertIn(11,[r["frame"] for r in receipt["frame_checks"]])
            self.assertTrue((root/"out"/"proof.mp4").exists())
            main(["desk",str(job),str(scene),str(HERE/"tide.json"),"-o",str(root/"desk.html"),"--video",str(film)])
            page = (root/"desk.html").read_text(encoding="utf8")
            self.assertIn("BardScene",page)
            self.assertIn('"label": "take"',page.replace('"label":"take"','"label": "take"'))
            self.assertNotIn("/*@DATA@*/",page)


class Edges(unittest.TestCase):
    def test_clear_space_beside_an_edge_is_clear(self):
        scene = {"version": 2, "band": 100, "layers": [
            {"draw": "box", "x": 0, "y": 0, "w": 370, "h": 100, "color": "#FFFFFF", "opacity": 0.82}]}
        img, _, _ = Score(PROJECT, scene).frame(.5, 1280, 720)
        a = img.getchannel("A")
        self.assertEqual(max(a.crop((474, 0, 1280, 720)).tobytes()), 0)     # no ringing echo outside
        self.assertEqual(max(a.crop((0, 0, 472, 720)).tobytes()), 209)      # no overshoot on the rim


class Console(unittest.TestCase):
    def test_cjk_path_on_a_legacy_code_page(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"審查 レビュー"
            env = dict(os.environ, PYTHONIOENCODING="cp1252")
            r = subprocess.run([sys.executable, str(HERE/"bard.py"), "review", str(HERE.parent/"examples"/"commission-job"),
                                str(HERE/"spans.json"), "-o", str(out)], capture_output=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf8", "replace"))
            self.assertIn("審查 レビュー", r.stdout.decode("utf8"))


if __name__=="__main__":
    unittest.main(verbosity=2)
