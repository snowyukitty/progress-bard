# Giving a short chapter a readable name

**Keep the clock exact. Give the viewer two distances at which to read.** A mark on the track helps someone anticipate the next subject. A steady title outside the track explains the current subject. Both belong to the same chapter ID. Only the mark has to fit inside the segment.

This design note combines source inspection, one local measurement and proposed experiments. The examples are editorial choices for particular films. They are not automatic translations or a list of features already shipped.

## What fits in two seconds

In [the dense fixture](../examples/dense.json), the opening lasts 2 seconds of 120. On a time-proportional track 1,800 pixels wide, that leaves 30 pixels. Reserve 3 pixels on each side and 24 remain.

| Candidate | Role | Graphemes | Advance in px | Painted box in px |
| --- | --- | ---: | ---: | ---: |
| 為什麼要做這個實驗 | Full question | 9 | 216 | 216 × 24 |
| 開場 | Short introduction | 2 | 48 | 47 × 25 |
| 序 | Prologue mark | 1 | 24 | 23 × 24 |
| 01 | Chapter number | 2 | 28.32 | 26 × 18 |
| 🧪 | Experiment motif | 1 | 30 | 28 × 28 |
| 👩🏽‍💻 | Joined emoji stress test | 1 | 30 | 26 × 28 |

**Only 序 fits this horizontal budget.** It tells us where we are in the story. Put the question itself above the track. At a phone viewing width of 390 pixels for a 1,920-pixel frame, a nominal 24-pixel character scales to just 4.9 pixels. A fit test alone says nothing about legibility. Try a clean tick and a larger, shared title there.

Measured in Chromium 138.0.7204.0 on Linux, Canvas 2D at device scale 1, language `zh-Hant-TW`, font `700 24px "Noto Sans CJK TC", "Noto Color Emoji"`. For each string, clear a 500 × 90 canvas, draw at (20, 48) on the alphabetic baseline, record `measureText().width` and bound pixels with alpha above zero. The two local font files had SHA-256 prefixes `faa5f3656a78` and `dac5c2765108`. Platform fallback, font files and scaling can change every measurement. No viewer study was run.

## Choose what to preserve

| Film | Candidate marks | Visual treatment | Failure to catch |
| --- | --- | --- | --- |
| A coastal journey in Traditional Chinese | 晨 · 雨 · 霧 · 暮 | A small ink seal rests on the active stop. One ring spreads on entering 雨. | 雨 and 霧 share a dense upper form. Compare them side by side at delivery size. |
| Japanese railway diary | 出発 → 発, 到着 → 着, 帰宅 → 帰 | A ticket notch touches each stop. Keep the station name in a fixed departure board. | A second arrival needs its station or ordinal to distinguish it. |
| Battery comparison | 充電 · 放電, or 充 · 放 after the pair is introduced | Use the same outline with an inward or outward arrow. Keep the measured value and unit together. | Both 電 and 🔋 erase the direction. |
| A repair tutorial | 🔍 · 🧰 · 🧪 | Draw a tool tray. Raise only the selected tool and pair it with a verb on entry. | A test tube can suggest chemistry. For a software test, try a small checklist instead. |
| A technical benchmark | CPU · GPU · SSD | Set the technical identifiers in a stable row. Underline the current device. | Replacing all three with a computer makes them indistinguishable. |

Author each language separately. Let a Chinese or Japanese mark carry meaning when the intended audience can read it. For a multilingual audience, teach the pairing on first use and keep a localized title available. Decorative symbols can stay silent. Preserve negation, direction, proper names, version differences and units wherever they distinguish neighboring chapters.

## Evidence behind the decisions

| Primary source | Finding and design consequence |
| --- | --- |
| [Wang, He and Legge, Journal of Vision, 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4083876/) | In a central-vision recognition task, greater pattern complexity reduced visual span, largely through crowding. Keep breathing room around dense characters. Their stimuli cannot set a universal label length. |
| [Sainio et al., Vision Research, 2007](https://pubmed.ncbi.nlm.nih.gov/17697693/) | Extra word spaces helped the hiragana-only condition, with no comparable benefit for mixed kanji and hiragana. Retain natural Japanese phrasing. This was sentence reading. |
| [Zhang et al., EMNLP, 2014](https://aclanthology.org/D14-1147/) and [Wakaki et al., MWE, 2009](https://aclanthology.org/W09-2909/) | Chinese abbreviation work accounts for semantic units and global constraints. Japanese results vary across types of expression. Generate several candidates, then compare them in context. These studies evaluated existing abbreviations, leaving the creation of new film symbols to editorial judgment. |
| [Czestochowska et al., 2022](https://arxiv.org/abs/2201.06302) | Only 16 of 1,289 emoji elicited complete agreement in a context-free, one-word task with US English speakers. Test the intended audience. A different word can still convey the same concept. |
| [McDougall, de Bruijn and Curry, 2000](https://pubmed.ncbi.nlm.nih.gov/11218339/) | Concreteness mattered for initial understanding and visual complexity continued to affect search. Simplify silhouettes before adding animation. |
| [Brehmer et al., Timelines Revisited](https://timelinesrevisited.github.io/) | The survey separates representation, scale and layout. A train diagram can preserve elapsed time. Equally spaced stations instead encode sequence and deserve a separate time cue. |

## Implementation references

1. **Draft before measuring.** Store the full title, authored short name, optional mark, locale and evidence independently. A useful source of suggestions is Unicode CLDR. Compare the [Traditional Chinese](https://github.com/unicode-org/cldr/blob/790c106bb0e437e5374ce452dc72ae274025bd39/common/annotations/zh_Hant.xml#L3365-L3366) and [Japanese](https://github.com/unicode-org/cldr/blob/790c106bb0e437e5374ce452dc72ae274025bd39/common/annotations/ja.xml#L3364-L3365) keywords for 🧪. Both associate it with experiments. The literal names refer to a test tube.
2. **Keep clusters intact.** Follow [UAX #29](https://www.unicode.org/reports/tr29/) and [UTS #51](https://www.unicode.org/reports/tr51/). Use [Intl.Segmenter](https://tc39.es/ecma402/#sec-intl-segmenter-objects) with grapheme granularity or a tested [fallback](https://github.com/cometkim/unicode-segmenter/blob/5d3c7380a85bf518cb9937427926c27a2159313d/src/grapheme.js#L236-L285). Splitting by code point still breaks joined emoji. If segmentation is unavailable, choose another complete label.
3. **Shape and measure the full run.** Select [locale-appropriate CJK faces](https://github.com/notofonts/noto-cjk/blob/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans/README.md#L19-L23), wait for fonts and check [Canvas advance and ink bounds](https://html.spec.whatwg.org/multipage/canvas.html#textmetrics). Verify emoji visually. A single cluster can render as several glyphs. For repeatable artwork, review [Noto Emoji’s separate font and image terms](https://github.com/googlefonts/noto-emoji/blob/3f09871afd5de7289104b2feb6192f5c196af32a/README.md#L28-L34).
4. **Plan the whole row once.** Reject overflow, lost distinctions and overlaps including strokes. Prefer meaningful unique candidates across neighbors. Break ties by stable ID. Use a tick when nothing fits. Recompute on font, output size or content changes. Keep animated decorations outside the reserved text area.
5. **Wrap only the expanded title.** Intersect [BudouX phrase suggestions](https://github.com/google/budoux/blob/7a2be7e9b8b525b988cba2f40b70b1f7f54fbfd0/javascript/src/parser.ts#L104-L134) with [UAX #14](https://www.unicode.org/reports/tr14/) opportunities and locale conventions in [CLREQ](https://www.w3.org/TR/clreq/) and [JLREQ](https://www.w3.org/TR/jlreq/). Keep opening brackets with what follows and closing brackets with what precedes.

## Acceptance exercise

Compare a numbered baseline, authored marks and a title-only fallback on identical footage. Include two consecutive subsecond cuts, a light-to-dark transition, a two-line subtitle, mixed `GPU 12 W`, decomposed `ガ`, `👩🏽‍💻` and `🇯🇵`. Pause one frame before, on and after each boundary. Verify identical chapter IDs, unbroken glyphs, stable baselines and a visible final title.

Then watch at normal speed on a phone. Ask a first-time viewer which topic is active, what comes next and which distinction they missed. Record confusions by pair. If a rapid run flashes unreadable titles, keep one parent heading through the run and preserve each cut on the track. Check grayscale and contrast on both sides of a moving fill. [WCAG color guidance](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html) and the [4.5∶1 normal-text reference](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) offer useful checks. The final composite and actual viewing conditions determine whether the result works.
