# Progress Bard · From film evidence to authored motion

One question should survive every implementation change. **If we gave the same chapter list to two radically different edits, what would an attentive designer change, and why?** Store the timecoded observation, the choice it led to, the executable behavior, and a rendered comparison. The articles and source files below inform experiments. The reproducible local test below compares the former baseline and the current heuristic.

## 1 · Separate finding a boundary from naming a chapter

**One reproduced failure.** The inherited v0.1 engine looks for cut candidates close to evenly spaced targets. With three chapters over 120 seconds, the first target is 40 s and its search radius is 19.2 s. A clear topic change at 12 s cannot win. This synthetic zh-Hant fixture returned **0, 39, 75** instead of the intended **0, 12, 75**. The difference is 27 seconds, even though the transcript contains an explicit transition. This is a regression case, not a population estimate.

Run from the project root with Node in module mode. The current version searches across the transcript with a duration penalty, keeping at most four high-scoring cues per time bucket on long inputs. It returns **0, 12, 75** on this fixture. The regression test lives in `tests/labels.mjs`. This improvement is limited to the tested input.

```js
import C from './progress-bard.mjs'
const starts = [0,3,5,9,12,16,20,25,31,39,45,52,64,72,75,79,83,91,95,99,105,110,116]
const titles = '今天先看鏡頭|焦段影響視野|把鏡頭放上腳架|固定焦距|接下來，改變光圈|光圈優先模式|光圈和光線|光圈和景深|光圈數值|如何控制光圈|縮小光圈|光圈與散景|光圈的樣片|光圈測試的結果|最後，我們來看快門|快門時間|快門越快越清楚|慢速快門與水流|快門的設定|快門與影像風格|快門的練習|快門與腳架|以上就是快門測試'.split('|')
const cues = starts.map((start,i) => ({start,end:start+1.5,title:titles[i]}))
console.log(C.suggest(cues,120,3).map(c => c.start))
```

| Research and code | Transfer to Progress Bard | Failure to test |
|---|---|---|
| [VidChapters-7M, NeurIPS 2023](https://arxiv.org/abs/2309.13952) separates joint chaptering, titling given boundaries, and localizing a supplied title. The [speech baseline](https://github.com/antoyang/VidChapters/blob/fa3900c6508d53ea9d490a07f079703b163c78ea/zs_speechvcg.py#L156-L190) recovers times through text containment. | Assign immutable cue IDs before segmentation. Evaluate labels on fixed human boundaries before testing joint generation. | Two occurrences of the same phrase can point to different moments. Never reconstruct an edit from a substring alone. |
| [Chapter-Llama, CVPR 2025](https://arxiv.org/abs/2504.00072) selects frames using speech and interleaves visual and transcript evidence. Its [window evaluator](https://github.com/lucas-ventura/chapter-llama/blob/d19a77efcf583f63771de052267fdeea016510e9/src/test/vidchapters_window.py#L84-L144) advances from predicted timestamps. | Combine speech-guided samples with periodic and shot-based coverage. Carry global cue IDs across windows. Require forward progress and account for the final cue. | A silent reveal can be the most important cut. A repeated last prediction can stall a window. |
| [ARC-Chapter](https://arxiv.org/abs/2511.14349) models bilingual Chinese and English chapters at several levels of detail. Its GRACE metric handles differences in grouping. The [repository](https://github.com/TencentARC/ARC-Chapter/blob/fdf5f1e50812e15ad262f32d32133acb4fae7be3/README.md#L72-L103) describes modality-dependent prompts. | Derive an editorial title, compact label and evidence span separately. Ask whether the compact label still distinguishes adjacent chapters. Measure actual glyph bounds. | A concise Chinese label can reverse a negation or lose a proper noun. Bilingual claims do not establish Traditional Chinese or Japanese editorial quality. |

**Proposed trial.** Compare the inherited method with unrestricted cue candidates scored for local change, pauses and visual evidence. Try dynamic programming with a soft duration preference, locked cuts and a penalty for splitting a sentence. Also test transcript-only, visual-only and combined evidence. Score one-to-one internal boundary matches at ±1 s and ±5 s, excluding the trivial start. Report missing topics, unsupported titles, editorial corrections and alternate acceptable groupings separately. Keep uncertain cuts editable.

## 2 · Protect the image over time

[PySceneDetect’s adaptive detector](https://github.com/Breakthrough/PySceneDetect/blob/30337dd07c3ae399def2d685e3bff3c5c26518b8/scenedetect/detectors/adaptive_detector.py#L102-L146) compares a frame difference to nearby changes. [Detector documentation](https://www.scenedetect.com/docs/latest/api/detectors.html) distinguishes fast cuts and fades. Use shots for composition sampling. A rapid montage can express one idea, and an uninterrupted lecture can contain many chapters.

[SmartOverlays, WACV 2020](https://openaccess.thecvf.com/content_WACV_2020/papers/Hegde_SmartOverlays_A_Visual_Saliency_Driven_Label_Placement_for_Intelligent_Human-Computer_WACV_2020_paper.pdf) considers saliency, occlusion and temporal stability for object labels. A persistent overlay has different priorities. Reserve user masks, subtitle regions and critical graphics first. Evaluate the full moving silhouette including detached labels, shadows and character poses. Treat saliency as fallible advice.

**Proposed trial.** Compare a fixed position, the best position per frame and a shot-level sequence with a switch penalty. Prefer one stable anchor whenever viable. When every position conflicts, try a simpler mark or a quiet interval and record the reason. Measure protected-region overlap in pixel-seconds, worst single-frame overlap, anchor changes per minute and legibility at phone size. Sampling alone cannot certify the intervening frames.

## 3 · Let the agent author behavior and let the host test it

- [Motion Canvas sequence](https://github.com/motion-canvas/motion-canvas/blob/7b91435c301d530351dcf5ebb91dd139c002e405/packages/core/src/flow/sequence.ts#L25-L35) and [tween](https://github.com/motion-canvas/motion-canvas/blob/7b91435c301d530351dcf5ebb91dd139c002e405/packages/core/src/tweening/tween.ts#L6-L29) illustrate readable choreography. Offer the author similar expressive control over original geometry and timing. Compile temporal dependencies to an independently seekable representation or deterministic checkpoints. Generator state alone does not guarantee random access.
- [MoVer, SIGGRAPH 2025](https://arxiv.org/abs/2502.13372) pairs animation synthesis with executable checks and corrective feedback. Its [keyframe test](https://github.com/jama1017/MoVer/blob/b7f78946c7544b303905aa96ed9b85a0a817d20c/tests/test_svgpt_keyframes.py#L32-L64) demonstrates precise translation checks. For Canvas, compare renderer traces with decoded pixels. Independently verify locked cuts, readable labels, excluded areas and timing. A passing geometry test cannot judge taste.
- [MotionGraphicsBench](https://arxiv.org/abs/2611.10592) tests motion applied to supplied SVG elements. Its [release](https://huggingface.co/datasets/figma-ai/motion-graphics-bench) distinguishes benchmark data and code terms. Borrow the testing method. Use original fixtures. Static-element animation tests leave the central challenge of inventing a film-specific composition open.

**Decisive trial.** Freeze the host and disable preset dispatch. Give the authorized author two unseen edits with matching titles and times. Render their independently authored programs on both films. Ask blind reviewers to pair the treatments with the films and explain their choices. Include a restrained control. Watch a quiet interval and a complete transition, then reopen offline and compare random access against sequential rendering. Record swapped outputs, rejected attempts and failure reasons. Keep creative authorship separate from runtime trust. No model access, host commands or arbitrary project code should be needed to replay an approved commission.

These references were reviewed as publications, documentation and selected source files. No third-party models or research repositories were run. Check code, assets, datasets and checkpoints separately before reuse.
