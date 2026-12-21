+++
Title: BinDiff considered harmful, long live BinDiff
Slug: modern-bindiff
Date: 2026-12-17
Author: Mahmoud
Tags: reverse engineering, ida pro, bindiff, python, cython
Classification: blog
Bindiffviz: true
Excerpt: I wanted to keep using IDA while BinDiff was running. I ended up debugging a matcher that got the right answer by looking for a call that didn't exist.
Cover: orbits-green
+++

One of my favorite things about IDA is that I can spend an entire afternoon figuring out what a function does, hit `N`, type in a name and save myself an entire afternoon the next time I run across it.

Provided, of course, I'm looking at the same binary.

For everything else there's [BinDiff](https://github.com/google/bindiff). Give it two versions of a program and it'll try to match up the functions in both. Among other things, this lets you take the names and comments from your old IDA database and apply them to the new one. If you've ever had to do this by hand you'll appreciate just how much work this saves you.

The name is usually the least interesting thing in my IDB. Suppose there's a comment next to a call that says "This is the second attempt. The first one happens before we read the config file." Good luck getting that out of a symbol server.

Now somebody ships a new build. The call has moved, the function containing it has grown a basic block and there are still two calls to the same routine. I'd like my comment next to the right one.

That's why BinDiff is one of the first things I want installed with IDA. It can match the function, the blocks inside the function and the individual instructions inside those blocks. That last bit is what gives my comment somewhere to go. It's also why I'm rather fussy about what constitutes a match.

Here are a few of the names I could port over if I limited myself to functions that matched *perfectly*.

```text
This database          Other binary      Similarity
InternetCloseHandle    _fprintf              1.00
_cexit                 _free                 1.00
strlen                 _printf               1.00
```

I particularly like `strlen`.

These are from [BinDiff-NG](https://github.com/mahmoudimus/bindiff-ng), my fork of BinDiff. I've made it considerably easier to do this to yourself.

## The I in IDA

A while back, [writing about Cython](/blog/2025/08/ida-pro-and-cython-super-charging-the-work-horse-of-reverse-engineering/), I made a big deal about the fact that the I in IDA stands for *Interactive*. I like being able to poke around in a disassembly, write a little bit of Python in the console, follow a couple of cross references and generally go off on a tangent.

I have two IDBs for successive builds of the same program. I've spent a fair amount of time naming functions in the old one. I open the new one, point BinDiff at the old one and remember there's a cross reference I wanted to follow.

While BinDiff compares the two databases, IDA gives me exactly one thing to click.

<figure style="text-align:center">
  <img src="/media/images/bindiff-wait.png" width="184" height="86" alt="Performing diff... Cancel">
</figure>



<figure data-gif>
  <a href="https://giphy.com/gifs/pFZTlrO0MV6LoWSDXd"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="https://media.giphy.com/media/pFZTlrO0MV6LoWSDXd/giphy_s.gif">
    <img loading="lazy" referrerpolicy="no-referrer" src="https://media.giphy.com/media/pFZTlrO0MV6LoWSDXd/giphy.gif" style="max-width:100%;height:auto" alt="Mr. Bean checks his watch in an empty field.">
  </picture></a>
  <figcaption><a href="https://giphy.com/gifs/pFZTlrO0MV6LoWSDXd">Mr. Bean on GIPHY</a></figcaption>
</figure>

What irritated me about this was that by the time [that dialog comes up](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/main_plugin.cc#L442), BinExport has already finished exporting both databases. BinDiff is reading two files off disk and comparing them. What does it need my copy of IDA for?

Now suppose I have Tuesday's build open and I want to compare it with Monday's, then Friday's, then the last release. How many times should I have to export Tuesday?

Christian Blichmann described the problem in [BinDiff #17](https://github.com/google/bindiff/issues/17) back in 2023.

> Diffing multiple times with the same primary from a disassembler is inefficient, as the export process needs to [be] repeated each time

He also pointed out that the standalone UI and the IDA plugin had separate implementations of much the same functionality, with subtle differences in behavior. His proposal was to start a local gRPC server on demand and keep the exports in memory. I particularly like the idea of asking it for a single graph.

I wanted to see how far I could get without running a server.

So I moved the comparison into a worker process. The progress indicator lives in a dock in IDA. I can close it, carry on working, come back and look at the results. I can even cancel partway through matching and look at the matches I have so far.

<figure data-gif>
  <a href="/media/images/bindiff-progress.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-progress.png">
    <img src="/media/images/bindiff-progress.gif" width="850" height="80" style="max-width:100%;height:auto" alt="The BinDiff-NG progress bar and Cancel button inside the workbench.">
  </picture></a>
  <figcaption>BinDiff-NG 8.5.1 progress widget, running outside IDA with simulated progress.</figcaption>
</figure>

I spent considerably more time on what happens when it finishes.

Say I'm interested in functions that have had a conditional added or removed. I'd like to start with the ones that are otherwise pretty similar. If you've used BinDiff, you'll recognize most of what I need in the [18 columns of the matched functions chooser](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/matched_functions_chooser.cc#L119-L144). There's even a visual cue for similarity.

```cpp
attrs->color = GetMatchColor(match.similarity);
```

`strlen` and `_printf` would get the same color as two identical copies of `strlen`.

I can open a visual diff for each candidate. The [plugin talks over TCP](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/visual_diff.cc#L112-L133) to the Java application, starting it if necessary, and I get both graphs side by side. That's great once I've found the function I want to spend half an hour looking at. Getting from a few hundred functions down to the five worth opening is ...less than optimal.

Blichmann filed [another proposal the same day](https://github.com/google/bindiff/issues/16). The Java UI depends on a proprietary graph library. He suggested rendering the graphs with web technologies so you could embed one in a disassembler or open it in a browser. I liked that idea enough to go off and do it.

There's a nice example of what maintaining a separate UI entails in [#22](https://github.com/google/bindiff/issues/22). A user couldn't read some of the characters in the UI. Changing the font in the config file worked. The follow-up was entirely reasonable. Could I please change the font in the settings dialog?

## Show me the ones I’m going to regret

Here's what I ended up with. I took the two builds of [insider](https://github.com/mahmoudimus/bindiff-ng/tree/v8.2.0/fixtures/insider) in the test suite, one compiled with GCC and the other with LCC. Of the 108 matches, 79 had a change to the control flow graph. I typed this into the search box in the new plugin.

```text
changed:graph sim:>=0.9
```

Apparently my idea of "pretty similar" was a little optimistic.

<figure data-gif>
  <a href="/media/images/bindiff-search.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-search.png">
    <img src="/media/images/bindiff-search.gif" width="1060" height="233" style="max-width: 100%; height: auto" alt="The table goes from 108 matches to 79 changed graphs. A similarity floor of 0.9 leaves none. Lowering it to 0.7 reveals five.">
  </picture></a>
  <figcaption>The same two files throughout. I changed a 9 to a 7.</figcaption>
</figure>

Changing `0.9` to `0.7` gets me five functions, including `_xor` and `_MD5Transform`. With **Follow selection** on, I can arrow down those five rows and IDA follows along. For this I only draw [the graph on the IDA side](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/panels.py#L651-L710) and color the basic blocks according to what matched. To see what BinDiff managed to match by name I can replace the whole query with `found-by:name`.

## The expensive part was importing the names

One of the more remarkable [reports in the issue tracker](https://github.com/google/bindiff/issues/39) puts the comparison at 25 minutes. The user gave up on importing 3,000 names and symbols after a day.

I don't know what happened on that machine. I do know that somebody debugging [a slow import in BinDiff 7](https://github.com/google/bindiff/issues/3) **BinDiffed BinDiff** against BinExport. They imported a few symbols, saved the diff, restarted IDA and imported the same number again. After reopening the diff, the plugin was reading the BinExport files once *per symbol*.

[The explanation](https://github.com/google/bindiff/issues/3#issuecomment-1729444186) is that a BinExport v2 file is one big protocol buffer. You have to parse the whole thing. There's quite a difference between doing that twice and doing it twice per name.

Saving a diff and coming back to it later is exactly what I'd do after a 25 minute wait. In [#69](https://github.com/google/bindiff/issues/69) someone reopened the same IDB they'd started with, loaded the saved results and got a warning that the primary file hash didn't match. They continued and saw different matches.

Then there's the question of what I actually want to import. [#32](https://github.com/google/bindiff/issues/32) asks for function names without comments. [#13](https://github.com/google/bindiff/issues/13) reports that local and global variable names didn't come across in BinDiff 7. And if I decide to delete a bunch of bad matches first, the expected behavior in [another BinDiff 7 report](https://github.com/google/bindiff/issues/14) is, in its entirety,

> Not crash IDA

I haven't reproduced all of these reports, and some date back to BinDiff 7. The question I wanted the import dialog to answer was much simpler.

*Which of my names am I about to overwrite?*

There's no column for that in a BinDiff database. I might have renamed a function in IDA five minutes ago, while the diff was running. The answer also depends on the import settings. I ended up running the importer up to the point where it would actually change something and making the result searchable.

Watch the button at the bottom right as I narrow this down to `_cexit`.

<figure data-gif>
  <a href="/media/images/bindiff-review.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-review.png">
    <img src="/media/images/bindiff-review.gif" width="1060" height="308" style="max-width: 100%; height: auto" alt="Filtering with sim:1 leaves 17 potential replacements. Review selects them. Adding _cexit narrows the list to a single proposed rename to _free.">
  </picture></a>
  <figcaption>Import preview on the sample data, using the plugin’s Qt widgets outside IDA.</figcaption>
</figure>

At the default thresholds, 16 names would fill in blanks and 18 would replace existing names. If I insist on a similarity of 1.00 (`sim:1`), I'm left with 17 replacements and **none** of the blanks.

## How much of this have we actually fixed?

I went back through the reports above and tried a small experiment with [BinDiff-NG 8.5.1](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.5.1). The bit of [#3](https://github.com/google/bindiff/issues/3) that bothered me was that the cost of importing a name depended on whether or not you'd gone home for the evening.

I compared the two `insider` exports, saved the result, closed it and opened it again. Then I asked the plugin to plan a comment import for each match *separately*. I put a counter on [the function that reads the comments out of the second export](https://github.com/mahmoudimus/bindiff-ng/blob/v8.5.1/python/ida_plugin/controller.py#L216-L231).

```text
105 plans, 1 comment read
105 original, 105 reopened, 102 remaining
```

The second line is another test. I selected three matches, removed them in one go, saved and reopened the file. I checked every address pair both times. [Here's the script](/media/files/bindiff-reopen.py). Run it from the 8.5.1 checkout with the wheel installed. There are 105 matches in this run with 8.5.1. The 8.2.0 comparison earlier in the post gave me 108.

**Fixed in the new import path.** Function names come straight out of the results database. The [comment reader caches its answer](https://github.com/mahmoudimus/bindiff-ng/blob/v8.5.1/python/ida_plugin/controller.py#L478-L489) for the current export. That's the repeated read I wanted to get rid of in #3. I haven’t reproduced the day-long import of 3,000 names in [#39](https://github.com/google/bindiff/issues/39). A counter in Python can't tell me how long IDA will spend applying those edits.

That script never restarts IDA. [#69](https://github.com/google/bindiff/issues/69) does. In 8.6.0, **Open result** checks the primary input hash. If it doesn't match, or the plugin can't verify it, the default answer to “open it anyway?” is **No**. I can also select several rows and **Unmatch** them. I'd still like a regression test that [deletes them in the live chooser](https://github.com/google/bindiff/issues/14), saves, restarts IDA and checks every surviving pair.

**Things you can do today, with a few qualifications**

* [Repeated exports (#17)](https://github.com/google/bindiff/issues/17). Export Tuesday once and reuse the file from Python. There's also an [optional service](https://github.com/mahmoudimus/bindiff-ng/blob/v8.5.1/python/bindiff/server.py) that stores exports by content hash and caches completed comparisons. Comparing Tuesday with a different build still takes a new diff. The IDA workbench still exports the open IDB.
* [Graphs (#16)](https://github.com/google/bindiff/issues/16). As of 8.6.0 I can open both graphs in a browser and follow the selection back into IDA. In 8.7.0 I can [change the font (#22)](https://github.com/google/bindiff/issues/22) in the browser. The Java UI is unchanged.
* [Variable names (#13)](https://github.com/google/bindiff/issues/13). I can carry over stack names when the instruction and operand line up. For globals, [**Review global names**](https://github.com/mahmoudimus/bindiff-ng/blob/v8.6.0/python/ida_plugin/README.md) asks me about each rename. It takes two distinct matched instructions pointing at the same destination before I even get asked. Those renames aren't covered by the function name undo history.
* [Missing exports (#52)](https://github.com/google/bindiff/issues/52). The plugin can help install BinExport. I haven't established why the Envoy export failed, so I wouldn't promise that installing it again would help.
* [Names without comments (#32)](https://github.com/google/bindiff/issues/32). I spent a paragraph in the first version of this post explaining why this ought to be a checkbox. It's a checkbox. Look for **Function names only** under **Ready to port**. I can also right-click a function and choose **Port function names only**.

## Where did the jump go?

I gave the browser the [same two Insider exports](https://github.com/mahmoudimus/bindiff-ng/tree/v8.6.0/fixtures/insider). GCC on the left, LCC on the right. Take a look at the second block on the left.

<figure>
  <a href="/media/images/bindiff-insider-graphs.png"><img src="/media/images/bindiff-insider-graphs.png" width="1450" height="890" loading="lazy" style="max-width: 100%; height: auto" alt="GCC and LCC control flow graphs with an unpaired jump at 0x401398 on the GCC side"></a>
  <figcaption>The little red box at 0x401398 is the entire block.</figcaption>
</figure>

It's one instruction. <code>jmp 0x4015b4</code>. I can spend a perfectly enjoyable afternoon following one of these things and forget what I opened IDA for in the first place.

What caught my eye was the line above the graph. BinDiff calls this a 75.9% similarity match, gives it 86% confidence and tells me it matched 55 blocks. I used to label that second number “Block coverage” in the plugin.

There are 60 blocks on the left and 56 on the right. I'll let you divide 55 by either of those numbers and see if you can get 86%.

<figure>
  <a href="/media/images/bindiff-insider-inspector.png"><img src="/media/images/bindiff-insider-inspector.png" width="1450" height="890" loading="lazy" style="max-width: 100%; height: auto" alt="Match inspector for _simplify_path showing six block algorithms and 46 matches from the first one"></a>
  <figcaption>I changed the label.</figcaption>
</figure>

Call reference matching paired <code>sub_401384</code> with <code>_simplify_path</code>. Six different algorithms then matched blocks inside those functions. One of them, the top-down edge MD index, got 46 of the 55. Those steps have weights, and the weights go into the confidence calculation. I wanted to know who'd done the work, so now I can click **Match inspector** and ask.

To try it, install the [8.7.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.7.0) and run

```sh
bindiff-ng serve --port 8710
```

Open [the workbench](http://127.0.0.1:8710/), pick <code>insider_gcc.BinExport</code> and <code>insider_lcc.BinExport</code>, click **Compare** and search for <code>_simplify_path</code>. The wheel includes the web UI. The comparison runs locally in C++.

I can also turn on **Sync IDA** at both ends. Click a match in the browser and IDA jumps there. Follow a cross reference in IDA and, if the destination has a match, the browser follows me. I finally got to follow my cross references.

## Why this one? There were 451 others.

I installed [8.7.0](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.7.0), gave the browser a much bigger pair of exports and searched for <code>140007070</code>. One hit. Lovely. Then I read the small print.

<figure>
  <a href="/media/images/bindiff-87-browser.png"><img src="/media/images/bindiff-87-browser.png" width="1259" height="605" loading="lazy" style="max-width: 100%; height: auto" alt="BinDiff-NG browser inspector pairs sub_140007070 with sub_14007A86B and lists 451 eligible alternatives on the secondary side"></a>
  <figcaption>One search result. Four hundred and fifty-one other functions it could have been.</figcaption>
</figure>

If you'd like to follow along, use the two [benchmark exports](https://github.com/mahmoudimus/bindiff-ng/tree/v8.7.0/fixtures/benchmark) starting with <code>730ba8</code> and <code>739a40</code>, in that order. I opened the same pair in IDA and clicked **Match evidence and review history**.

<figure>
  <a href="/media/images/bindiff-87-ida.png"><img src="/media/images/bindiff-87-ida.png" width="2280" height="700" loading="lazy" style="max-width: 100%; height: auto" alt="IDA 9.4 shows seven agreeing neighbours for both the selected function and the rejected candidate at 0x14007a7ca"></a>
  <figcaption>Seven neighbours agree. Unfortunately, seven neighbours also agree with the first guy we turned down.</figcaption>
</figure>

Where did the 0.3375 come from?

The [neighbour matcher](https://github.com/mahmoudimus/bindiff-ng/blob/v8.7.0/match/function_neighbour_assignment.cc#L363-L389) looks at the functions that call mine and the functions mine calls. For each neighbour BinDiff has already matched, it looks up the corresponding function on the other side. If that's a neighbour of the candidate, the candidate gets a vote. Calling the same function fifty times still gets you one vote.

I went back to the exports and counted instructions. My function had 108. The two candidates had 160 and 205. Here's the output of [the little script I used](/media/files/bindiff-seven.py).

```text
451 rejected partners
0x14007a86b  7 + 0.5 * 108/160 = 7.3375
0x14007a7ca  7 + 0.5 * 108/205 = 7.2634
```

We divide the shorter length by the longer one and give you half a vote at most. That way six neighbours and a perfect size match can never beat seven neighbours. In this case the entire difference between first and second place was how close each function came to 108 instructions.

There's one wrinkle. Two functions can't both have the same partner. This group was big enough to trip [the 256-function cutoff](https://github.com/mahmoudimus/bindiff-ng/blob/v8.7.0/match/function_neighbour_assignment.cc#L416-L438), so BinDiff considered pairs in descending score order. I checked the other end of the match, too. The best competing bid for <code>0x14007a86b</code> was 7.2548. Neither end had been spoken for when we got to 7.3375.

Now look at the 62 matched instructions in the screenshot. I'd have happily told you those were part of the reason we picked that function. We picked the function **first**. Then we went looking for matching blocks inside it.

Would I port the name? I'd go have a look at <code>0x14007a7ca</code> first.

### What survives closing the window

The bit I wanted to be able to do the following morning was this.

```python
from bindiff import BinDiffDatabase

with BinDiffDatabase.open("comparison.BinDiff") as db:
    pair = db.find_match(primary=0x140007070)
    details = db.match_details(pair.id)
    print(dict(details["facts"])["algorithm"])
    # function: call graph neighbour assignment
```

I added [five optional tables](https://github.com/mahmoudimus/bindiff-ng/blob/v8.7.0/README.md#why-did-those-functions-match) to the SQLite file. <code>match_evidence</code> and <code>match_candidates</code> are where those numbers came from. So far I've instrumented neighbour assignment and code similarity. The latter uses a Dice score. Comparing it to 7.3375 would be an interesting way of ensuring it always loses.

The trace stops at 262,144 decisions. You can check <code>candidates_truncated</code> in <code>diff_provenance</code>, along with the engine version, input hashes, matching settings and the order I ran the algorithms in. Both exporter versions say <code>unknown</code> on this run. The original files don't say which version wrote them. A sidecar can supply that now.

If I collected prototypes, stack frame information, imports or other features in a sidecar, <code>function_metadata</code> keeps them with the result. Worth remembering before you send somebody a diff. In particular, removing a match doesn't make the names a secret again.

I tried confirming a pair, undoing it and downloading the result. The pair was back to its original state. <code>review_history</code> said <code>confirm</code>, then <code>undo:confirm</code>. A fairly accurate account of my contribution. The browser keeps the data it needs for undo locally.

I also opened the new files with the old Python reader and compared the function, block and instruction rows against the previous build. Across Insider, libssl and this benchmark, all 10,920 function pairs stayed put. Older files open in 8.7.0, too. I can't tell you who came second in a race I didn't record.

## What else came over?

I went looking for a faster way to match edges. [Vector 35](https://github.com/Vector35/google_bindiff/commit/55282a44be2c5e092bc001a7aab77e7fd4c4dc86) and [PR #95](https://github.com/google/bindiff/pull/95) had both done work on this. I ended up using one index for both. The part I had to be careful about was the order I got the edges back in. If the first match gets to keep a function, “the same edges, only faster” can give you a different diff.

[oriori1703](https://github.com/oriori1703/bindiff/commit/93f27a33f26c440bec6e107437c877752cf36e3d) had also done a fair bit of work on matching callees, string references and position-independent code. I [kept the extra matching steps optional](https://github.com/mahmoudimus/bindiff-ng/blob/v8.6.0/docs/callee-matching.md). Later on I'll show you what happened when I switched on one that matched precisely zero functions.

A few things on the [upstream issue list](https://github.com/google/bindiff/issues) were particularly annoying while I was doing this.

* [#9](https://github.com/google/bindiff/issues/9). I used to need a match to see the graph that would help me decide whether to make the match. In **Review & unmatched** I can now pick just one function on either side and open its flow graph.
* [#40](https://github.com/google/bindiff/issues/40) and [#41](https://github.com/google/bindiff/issues/41). Double-click a block to read its first instructions. **Hide NOPs** takes the padding out of paired blocks. If the remaining instructions agree, the highlighting goes away. The saved diff stays put.
* [#53](https://github.com/google/bindiff/issues/53). A block can continue at a lower address. I checked both the native reader and the browser with ranges in descending address order. They already followed the export order. Those are regression tests now.
* [#96](https://github.com/google/bindiff/issues/96). I built a synthetic call graph with 1.26 million functions and 9.9 million edges. With the edge index built, looking up the edges for each function took 1.318 seconds **in total**. That's the part I timed. I haven't diffed two iOS applications that size in a second and a half.
* [#82](https://github.com/google/bindiff/issues/82) is still a question mark. The native and Python readers now object before trying to load a single export larger than 2,147,483,647 bytes. The reporter had **two smaller files** and got the error at the end. Our writer inserts rows into SQLite. I haven't reproduced that failure.

## Six bytes of evidence

Here's the disassembly of two of the functions at the top of this post. This is all of it.

```text
; GCC, _cexit
00405C20  FF 25 E0 A2 40 00    jmp dword ptr [0040A2E0h]

; LCC, _free
00404B6C  FF 25 24 83 40 00    jmp dword ptr [00408324h]
```

They're import thunks. In both cases the entire function consists of an indirect jump through a slot in the import address table. It'd be awfully handy to know *what's in the slot*.

As far as [the similarity calculation](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L523-L558) is concerned, we matched one basic block out of one and one instruction out of one on both sides. There's a special case for that. Return 1.0.

<figure data-gif>
  <a href="https://giphy.com/gifs/9mtE009hcWPOesk8C4"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="https://media.giphy.com/media/9mtE009hcWPOesk8C4/giphy_s.gif">
    <img loading="lazy" referrerpolicy="no-referrer" src="https://media.giphy.com/media/9mtE009hcWPOesk8C4/giphy.gif" style="max-width:100%;height:auto" alt="Pam comparing the pictures in The Office. They are the same picture.">
  </picture></a>
  <figcaption><a href="https://giphy.com/gifs/9mtE009hcWPOesk8C4">Tokkingheads on GIPHY</a></figcaption>
</figure>

At this point I could have gone through the other 16 rows in the UI. I have a long history of spending far more time automating this sort of thing than it would take me to click 16 times.

## import bindiff

I wrapped the C++ engine in [Cython](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/core.pyx). If you already have the two `.BinExport` files you can do the whole comparison from a Python interpreter on a machine that doesn't even have IDA installed.

That little qualification about already having the files matters. In [#52](https://github.com/google/bindiff/issues/52) a user comparing two builds of Envoy got as far as “Exporting the secondary database failed.” Running the command line tool separately still didn't produce the file. [Blichmann suggested trying BinExport directly inside IDA](https://github.com/google/bindiff/issues/52#issuecomment-2572611523). That's also where I'd start. Once I have Tuesday's export I can use it for all three comparisons, for as long as I'm happy with Tuesday's names and comments.

I used the [8.2.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.2.0) and ran this from the root of the checkout.

```python
from collections import Counter
import bindiff

status = bindiff.diff("fixtures/insider/insider_gcc.BinExport",
                      "fixtures/insider/insider_lcc.BinExport",
                      "insider.BinDiff")
assert status == 0

with bindiff.BinDiffDatabase.open("insider.BinDiff") as db:
    print(Counter((m.algorithm, m.instructions)
                  for m in db if m.similarity == 1))
    pair = db.find_match(primary=0x405c20)
    print(pair.name_primary, pair.name_secondary)
    print(pair.algorithm)
    print(pair.similarity, pair.confidence)
```

```text
Counter({('function: address sequence', 1): 17})
_cexit _free
function: address sequence
1.0 0.6224593312018547
```

All 17 are single instruction matches. The same algorithm picked every one of them.

**Address sequence** [orders the remaining candidates](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_address_sequence.cc) by instruction count and address order and tries to pair them up by position. Think about what happens to a row of six-byte import thunks when you sort them by size.

## 62% of a jump

In [#89](https://github.com/google/bindiff/issues/89) someone had worked out that the first four numbers in a line of BinDiff's text output were the two addresses, similarity and confidence. What were the next four?

[The answer](https://github.com/google/bindiff/issues/89#issuecomment-4440384841) includes the C++ that writes the line. Two MD indices, followed by two flags indicating whether each side is a library function. I managed to do one better. I put a label on the number and got it wrong.

The [text writer](https://github.com/mahmoudimus/bindiff-ng/blob/v8.5.1/log_writer.cc#L109) still emits those fields in order. I'd like a header on that file. Until then [#89](https://github.com/google/bindiff/issues/89) is still a perfectly reasonable question.

Take a look at the last frame of the match inspector. This is the version I wrote before I tried the little Python snippet above.

<figure data-gif>
  <a href="/media/images/bindiff-inspector.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-cexit.png">
    <img src="/media/images/bindiff-inspector.gif" width="479" height="633" style="max-width: 100%; height: auto" alt="The inspector switches from _xor to _MD5Transform to _free. The last pair has similarity 1.00, block coverage 0.62 and one matched block out of one.">
  </picture></a>
  <figcaption>The last pair has one matched block out of one. The inspector says 0.62.</figcaption>
</figure>

I appear to have matched 62% of a basic block. This is a fairly impressive feat given that there's only one instruction in it.

The Python binding calls that number `confidence`. Somewhere between the binding and the Qt widget [I decided to call it block coverage](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/inspection.py#L65). You can see exactly how much coverage we have a few lines further down, where it says **Matched blocks 1 of 1 / 1**.

I was curious where the `0.6224593312018547` came from. Address sequence picked the functions. Its [configured weight](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json#L84-L85) is 0.4. MD index matching (top down) picked the basic blocks. Its weight is 0.7. BinDiff [counts the contributions of each algorithm](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L426-L446) and feeds the weighted average through a sigmoid. With one contribution apiece the arithmetic is pretty simple.

```python
from math import exp
print(1 / (1 + exp(-10 * ((0.4 + 0.7) / 2 - 0.5))))
# 0.6224593312018547
```

It occurred to me that if I wanted to be a little more confident that `_cexit` was `_free` I could just edit a JSON file.

Changing 0.4 to 0.8 got me to 0.924142.

I ran the comparison at every tenth from zero to one. Drag the slider down to zero, then go one more tick to the left. Keep an eye on the *bottom* line.

<figure data-bindiff-jump style="margin: 1.5em 0; padding: 1em; border: 1px solid currentColor; border-radius: .6em; font-variant-numeric: tabular-nums">
  <label style="display: block">Address sequence weight <strong data-weight>0.4</strong>
    <input type="range" min="0" max="11" step="1" value="5" disabled style="display: block; margin: 1em 0 .3em; width: 100%">
  </label>
  <div style="display: flex; justify-content: space-between; font-size: .85em"><span>Off</span><span>1.0</span></div>
  <div aria-live="polite" style="margin-top: 1em">
    <strong>_cexit ↔ _free</strong><br>
    <span data-pair>1 of 1 blocks matched · similarity 1.00</span><br>
    Confidence <strong data-score>0.622459</strong>
    <div data-counts style="border-top: 1px solid currentColor; margin-top: .8em; padding-top: .8em">108 pairs · 86 of 99 known pairs recovered</div>
  </div>
</figure>

A weight of zero still lets address sequence pick the functions. The weight is used *after* it's picked them. **Off** removes it from the list of matching steps.

I expected that to cost me 18 matches, the number credited to address sequence. I lost 20 and gained nine. If you grab a function early on, nobody else gets to match it. You also give the next algorithm a pair of functions whose callers and callees it can go off and investigate.

The nice thing about this particular example is that somebody went to the trouble of checking in a [file of 99 known pairs](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/fixtures/insider/insider_gcc_vs_insider_lcc.truth) alongside the binaries. With address sequence on I recovered 86. With it off I recovered 91.

One of those nine new pairs gave me a useful name for `sub_401B3C`, `_cmd_logstart`. It came from a [pass I added at the end of the diff](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.h). It scores the remaining candidates using the callers and callees we've already matched, then solves an assignment problem so two functions competing for the same partner get considered together. With address sequence enabled, that pass never got a shot at this pair.

The file doesn't say anything about `_cexit` and `_free`. And if you're tempted to turn off address sequence permanently, one of the two remaining matches with a similarity of 1.00 pairs `strlen` and `_strdup_0`.

## A call at instruction 65535

Having established what a weight of zero does, I went looking for an example in [upstream BinDiff's configuration](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/bindiff.json#L86-L93).

```json
{
  "name": "function: call sequence matching(sequence)",
  "confidence": 0
}
```

Note the word *call*. This is a different algorithm. We'd dropped this variant of call sequence matching from the defaults in BinDiff-NG. I put it back just before the assignment pass, left its weight at zero and restored address sequence to 0.4.

```text
                                Pairs    Found in the file of 99
BinDiff-NG 8.2.0                  108             86
With the extra step at zero       116             88
```

That's a net gain of two. I picked up `_cmd_logstart`, `_cmd_download` and `_StartLog` and lost `_cmd_system`. Oddly enough the *exact* matcher found `_StartLog`.

I added some logging to [the call sequence matcher](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_call_sequence.cc#L43-L74) and built the CLI. I checked it against the wheel first. All 116 pairs agreed, right down to the algorithm credited for each.

Here's what it had to work with when it got to `_getcd`. I've filled in the names from the file of known pairs.

```text
GCC        Call position     LCC        Call position     Name
00401B3C   (65535,65535)     004038BB   (65535,65535)     _cmd_logstart
00401E5E   (65535,65535)     00403B79   (65535,65535)     _cmd_download
```

65535 is `0xffff`, which is a pretty good indication that I should go read the source.

It's [the value returned for a missing call](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.cc#L692-L714). Here's the direction of one of those calls.

```text
_cmd_logstart  --->  _getcd
```

We're inside `_getcd`, looking for the instruction that calls `_cmd_logstart`. We could be here a while.

[BinDiff walks the call graph in both directions](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L271-L306). Given a matched function it tries to pair up its callees and then its callers. The call position lookup only makes sense going down. Going up, every one of those lookups failed.

So how did I get two perfectly good matches out of this? The candidates came out of [a set ordered by address](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.h#L264-L270). With all four positions tied, the sequence matcher numbered the callers on each side starting at zero. GCC and LCC happened to lay them out in the same order.

And once `_cmd_logstart` matched, the exact matcher had a *real* call to work with. Both versions call `_StartLog` at `(1, 5)`.

I ran it again with one change. I made the sequence matcher sit out `_getcd` alone. All three of those pairs disappeared. `_cmd_system` was still missing.

The next entry in the log explained `_cmd_system`. At `_exit` we had two callers left on the GCC side and eight on the LCC side, all at `(65535,65535)`. Pairing them in address order gave me this.

```text
GCC caller         LCC caller
_cmd_logstop       _cmd_pwd
_cmd_system        _cmd_info
```

`_cmd_system` was fifth on the LCC side. We'd run out of GCC three functions ago.

Of the nine new pairs, three agree with the file, five contradict a known pair and one I can't grade. I also lost one correct pair. That +2 looked a lot better before I looked at the diff.

I'd already disabled the sequence variant. Unfortunately, the *exact* and *topology* variants use the same lookup.

Here's a smaller test. Compare the GCC build with itself, seed the diff with `_StartLog` and enable just one of the three algorithms at a time.

```text
_cmd_logstart  →  _StartLog  →  0x405f60
                  ^^^^^^^^^
                  you are here
```

There's an instruction in `_StartLog` that calls `0x405f60`. There isn't one that calls `_cmd_logstart`. All three algorithms happily matched both.

I restricted call position matching to the walk down the graph and excluded missing positions before numbering the candidates. For each algorithm I tested the outgoing call, the incoming call and two missing positions. Six of the nine tests failed before the change. All nine passed afterwards.

I ran all four test cases with answer keys (1,098 known pairs), ten times each with name matching disabled. I expected to be able to throw away nine copies of the results.

```text
Name matching off          Right       Wrong
8.2.0                        661         213
Fixed                    650–652     195–197
```

That range in the second row is a problem. Nine times I got 403 right on libssl. Once I got 405. Same files, same executable, same options.

## Two functions that kept trading places

I saved a 403 run and a 405 run. Both had 534 matches. The entire diff fits in two lines.

```text
                            403          405
SSL_CTX_add_client_CA       0x2e060      0x2e100
SSL_add_client_CA           0x2e100      0x2e060
```

These two had traded places in the assignment pass I'd added. I dumped the scores going into the solver and put the names back in for readability.

```text
                          SSL_add_client_CA   SSL_CTX_add_client_CA
SSL_CTX_add_client_CA     4.455357142857143   4.455357142857143
SSL_add_client_CA         4.455357142857143   4.455357142857143
```

That's the full precision of the scores. Swap the rows and you have exactly the same matrix. Swap the functions attached to the rows and you've just lost two matches.

I'd carefully [sorted the columns](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L344-L377) by address. For the [rows](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L115-L134) I'd used the iteration order of a hash table.

My first regression test compared the files eight times and passed against the broken code. Starting a fresh process for each comparison got libssl to fail on the third try. `insider` failed on the second. I'd missed that one entirely because the number of correct answers stayed the same.

I sorted both axes by function address and ran each of the four fixtures ten times with each combination of name matching and sequence matching. This time I compared every address pair, including the ones missing from the answer key.

All ten runs agreed for each of the 16 configurations. With names and sequence off I got 403 on libssl ten times in a row. I'd made the two functions reliably wrong.

## The operand I threw away

There's an example in [BinDiff #12](https://github.com/google/bindiff/issues/12) that I wish I'd seen sooner. These two instructions were in blocks BinDiff colored green.

```asm
movups b16 ds:[r8+rcx-16],   b16 xmm0
movups b16 ds:[r8+rcx+0x18], b16 xmm0
```

I'd be quite happy to see those two blocks paired up. I'd also quite like to know that the store moved. [Blichmann suggested a separate pass](https://github.com/google/bindiff/issues/12#issuecomment-1729464790) to mark changed operands after matching the blocks.

We still owe the user in [#12](https://github.com/google/bindiff/issues/12) that yellow block. The [change classifier](https://github.com/mahmoudimus/bindiff-ng/blob/v8.5.1/change_classifier.cc#L199) still has a TODO for operands. The `changed:operands` filter can only show flags the engine actually set.

In libssl I had the converse problem. The offsets had stayed put and I needed them to decide which functions to pair.

Both functions call `X509_get_subject_name`, `X509_NAME_dup`, `sk_push`, `sk_new_null` and `X509_NAME_free`. Neither has a caller in either export. Looking at the disassembly, though, I'd be surprised if you had any trouble matching them.

```nasm
; GCC 4.3.3
mov eax, [esi + 0xa0]    ; SSL_CTX_add_client_CA
mov eax, [esi + 0xec]    ; SSL_add_client_CA

; GCC 3.4.6 (in address order)
mov eax, [ebx + 0xec]
mov eax, [ebx + 0xa0]
```

<figure data-gif>
  <a href="/media/images/bindiff-offsets.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-offsets.png">
    <img src="/media/images/bindiff-offsets.gif" width="960" height="312" style="max-width:100%;height:auto" alt="Address order swaps the two functions. Following 0xa0 and 0xec instead crosses the rows and recovers both names.">
  </picture></a>
  <figcaption>The two libssl builds in address order. Each function uses its field offset three times.</figcaption>
</figure>

Each function uses its offset three times. `SSL_CTX_add_client_CA` uses `0xa0` in both builds. `SSL_add_client_CA` uses `0xec`. BinExport had gone to the trouble of [writing out the expression tree for each operand](https://github.com/google/binexport/blob/main/binexport2.proto#L171-L191). By the time I got to my assignment solver I'd managed to reduce all four of those instructions to [`mov`](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.cc#L306-L317).

I kept one more number per function. If I see the same positive offset in two different instructions of the form `[register + constant]`, I keep it if it fits in 16 bits. If I see a second distinct qualifying offset I throw the whole thing out. I skip common stack and frame registers, relocations and named constants. I'm quite happy for two compilers to disagree about where to put a local variable.

I only use that number when I've got the same number of candidates on both sides and every entry in the matrix is equal. The offsets have to pair everybody up exactly once. If they can't, we're back to address order.

I had the distinct advantage of having looked up both answers before I wrote the test. So I changed the operands in temporary copies of the exports. I left the instruction bytes, function names and addresses alone.

```text
Left offsets   Right offsets   Partner for 0x30cd0
0xa0  0xec     0xec  0xa0      0x2e100
0x30  0x58     0x58  0x30      0x2e100
0x30  0x58     0x30  0x58      0x2e060
0x30  0x58     0x30  0x30      0x2e060
0x30  0x58     0x58  0x00      0x2e060
```

The last row is worth a look. Even though `0x58` occurs on both sides, the other field is missing. The whole group falls back to address order.

Back to the unmodified files. With name matching off, libssl went from 403 right and 131 wrong to 405 right and 129 wrong. Still 534 matches. This time the test checks both addresses against the answer key.

```text
All four fixtures       Before          After
                       Right  Wrong    Right  Wrong
Defaults                1077      8     1077      8
Defaults + sequence     1077      9     1077      9
Names off                650    197      652    195
Names off + sequence     647    206      649    204
```

I compared the actual lists from all 188 successful runs with the ones I'd saved before the change. The only two functions that changed partners were these two, and only with name matching off. All six big comparisons produced the same pairs as before. One self-comparison export, `fixtures/self-diff/insider.BinExport`, failed to parse.

I'd be a little careful extrapolating from two functions in the same version of the same library. Change the layout of either structure and those offsets can move. Swap two fields and I've just shown you exactly how to fool it.

## The algorithm that matched nothing

I ran the two Mydoom exports in 8.4.0 through **Default** and **Experimental** (which adds three algorithms).

Both returned 245 matches. I nearly closed the window.

```text
                Pairs    In the answer key    Partner for 0x401cf0
Default           245                  239                0x404db0
Experimental      245                  240                0x406d70
```

The [answer key](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/fixtures/mydoom/Mydoom-vc_orig_vs_Mydoom-vc_optz.truth) has `0x406d70`. I expected to see one of the three new algorithms credited with finding it. Both runs credited `function: address sequence`, which had been there all along.

<figure>
  <a href="/media/images/bindiff-algorithms.png"><img src="/media/images/bindiff-algorithms.png" width="1150" height="790" style="max-width: 100%; height: auto" alt="BinDiff's algorithm settings in IDA showing the matching order, pairs, time and calls for each step."></a>
  <figcaption>I can sort by time to see where the run went. The priority column tells me the order the algorithms actually ran in.</figcaption>
</figure>

To play with the order of the algorithms I switched to the [8.4.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.4.0). The presets and the stats in that dialog are available from Python, so I could script the experiment.

```python
from bindiff import BinDiffDatabase
from bindiff.headless import run_headless
from bindiff.matching import preset_config
from ida_plugin.diff_runner import worker_arguments

def compare(primary, secondary, output, config):
    args = worker_arguments(primary, secondary, output, matching_config=config)
    result = run_headless(args, timeout=3600)
    if not result.ok:
        raise RuntimeError(result.message)
    with BinDiffDatabase.open(str(output)) as db:
        return db.algorithm_statistics()

stats = compare("fixtures/mydoom/Mydoom-vc_orig.BinExport",
                "fixtures/mydoom/Mydoom-vc_optz.BinExport",
                "experimental.BinDiff", preset_config("Experimental"))
print(stats["function: code similarity"])
```

```text
{'matches': 0, 'share': 0.0, 'time': 0.085551, 'calls': 86}
```

86 calls, about 86 microseconds of its own time, no matches. The timer pauses when the algorithm calls another matcher.

I took the default list and added just `function: code similarity`. For the second run I moved it down one row.

```text
Code similarity    Pairs it got credit for    Calls to address sequence    In the answer key
Before                                   0                          126                  240
After                                    0                           45                  239
```

I checked every address pair. Put code similarity before address sequence and I get Experimental. Put it after and I get Default.

There's a small detail I should probably mention here. Both binaries are 32-bit x86. In 8.4.0 [code similarity needs a position-independent hash](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L49-L53) and [we only generate those for AArch64](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/position_independent.h#L62-L98).

Mydoom is 32-bit x86. In 8.4.0, [code similarity requires a position-independent hash](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L49-L53) that [we only generate for AArch64](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/position_independent.h#L62-L98). It literally *cannot* match anything in an x86 binary.

### The callers of GetProcessHeap

I added a print statement [on the way out of the matcher](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L232-L253). BinDiff had already paired up `HeapFree` and `GetProcessHeap` by name. It could now [work backwards from each one](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/differ.cc#L310-L328) and try to match the functions that call it.

Code similarity gets the two lists of callers and passes whatever it couldn't match to the next algorithm. On x86 that's the entire list. I numbered the handoffs and grepped for `0x401cf0`. The numbers in parentheses are instruction counts.

```text
                          Original          Optimized
19. HeapFree              0x401cf0 (21)     0x403770 (95)
                                            0x406d70 (20)

20. GetProcessHeap        0x404c80 (80)     0x403770 (95)
                          0x401cf0 (21)     0x406d70 (20)
```

In group 19 I'd have picked the 21 and the 20. Address sequence [sorts each list by size](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_address_sequence.cc#L46-L70) and compares the entries in order. It tries 21 against 95, the [graph shape check](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/call_graph.cc#L415-L428) fails and we've run out of functions on the left.

In group 20, 80 and 95 fail the same check. Now 21 and 20 are both second, their MD indices agree and we have a match. The entire contribution of the 80-instruction function was to stand in line.

Without that handoff, address sequence [starts with the whole program](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/differ.cc#L269-L288). At this point there were 16 eligible functions left on one side and 20 on the other. `0x401cf0` was thirteenth. Thirteenth on the right was `0x404db0` with 39 instructions. The function I wanted was sixteenth.

All three functions have the same MD index, `0.32858757874882794`. The [extra check on the instructions](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/call_graph.cc#L415-L423) got `-1` for “unavailable” and let both candidates through in their respective runs. By the time the default run got around to looking at callers of `GetProcessHeap`, `0x401cf0` was taken.

I changed one line in the trace to skip a single handoff and ran the same two files again.

```text
Skip nothing            0x401cf0 → 0x406d70
Skip only number 19     0x401cf0 → 0x406d70
Skip only number 20     0x401cf0 → 0x404db0
```

This put a bit of a damper on my plans to prune the list of matching algorithms based on the profiler.

I added two Python tests. One checks that code similarity gets zero pairs in both positions and that address sequence gets called more often in the first. The other checks the complete sets of pairs against the defaults and who got credit for the one that moved. Reversing the order broke both tests.

The C++ test is a little ridiculous. I made a program with one function on each side and passed both lists to the matcher. Then I made copies of the lists and passed those in. It ignored the originals and forwarded the copies to address sequence, which matched them.

Here's how it knows it's looking at a subgroup.

```cpp
const bool handed_a_group =
    &flow_graphs_1 != &context.primary_flow_graphs_;
```

It's comparing the addresses of the containers. You can make a subgroup of the entire program by copying it.

Across 30 combinations of inputs and settings, putting code similarity before address sequence changed 16 diffs. Putting it after reproduced the default pairs all 30 times. With names off, the four labeled fixtures went from 652 correct and 195 wrong to 661 correct and 183 wrong. On the six larger comparisons with the other defaults, 3,478 pairs disappeared and 3,373 appeared. I have no answer key for those.

## Counting the assists

I added a **Downstream** column to the dialog. The first query I ran was `matches:0 downstream:>0`.

<figure>
  <a href="/media/images/bindiff-downstream.png"><img src="/media/images/bindiff-downstream.png" width="1270" height="840" style="max-width: 100%; height: auto" alt="The Matching algorithms dialog in IDA filtered to six function steps with zero direct matches and positive downstream counts. Code similarity shows five downstream."></a>
  <figcaption>Six function matchers and one basic block matcher survived the filter. I'd been picking on one of them.</figcaption>
</figure>

On Mydoom, address sequence found five pairs while code similarity was on the call stack. They're counted under **Matches** for address sequence and **Downstream** for code similarity. One function changed partners.

On GCC vs. LCC I got 17 downstream matches. Removing the step gave me exactly the same 105 pairs. All 17 would have been found anyway.

I wanted to try passing those little groups around without having to enable an AArch64 matcher on an x86 binary. That's now a separate matching step. In **Default**, search for `name:subgroup` and check **function: subgroup forwarding**. It goes just above address sequence. You can move it above any other step you'd like to try on smaller groups.

<figure data-gif>
  <a href="/media/images/bindiff-forwarding.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-forwarding.png">
    <img src="/media/images/bindiff-forwarding.gif" width="1150" height="790" style="max-width:100%;height:auto" alt="Default with subgroup forwarding enabled above address sequence, then Experimental with Forward unmatched subgroups switched off.">
  </picture></a>
  <figcaption>BinDiff-NG 8.5.1. Default with subgroup forwarding, then Experimental with forwarding disabled.</figcaption>
</figure>

Here's the Python equivalent using `compare` from earlier. I rebuilt the extension for this experiment. You can use the [8.5.1 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.5.1). These controls didn't exist in 8.4.0.

```python
from bindiff.matching import SUBGROUP_FORWARDING, preset_config

config = preset_config("Default")
steps = config["function_matching"]
i = next(i for i, s in enumerate(steps) if s["name"] == "function: address sequence")
steps.insert(i, {"name": SUBGROUP_FORWARDING, "confidence": 0.0})
stats = compare("fixtures/mydoom/Mydoom-vc_orig.BinExport",
                "fixtures/mydoom/Mydoom-vc_optz.BinExport",
                "forward.BinDiff", config)
row = stats[SUBGROUP_FORWARDING]
print(row["matches"], row["downstream"])
```

```text
0 5
```

There's a checkbox below the table for the opposite experiment. Leave code similarity in place and uncheck **Forward unmatched subgroups**. In Python that's `step["forward_subgroups"] = False` on the code similarity entry. Leave the key out and you get the old behavior.

I wrote a test asserting that disabling forwarding on x86 would give me the default results.

```text
Mydoom                                  Pairs    In the answer key
Default                                   245                  239
Add code similarity                       245                  240
Add code similarity, forwarding off       242                  236
Add just the forwarding step              245                  240
```

I'd forgotten that code similarity can *receive* a group too. Remove the algorithm and the previous step can pass the group straight to address sequence. Leave it in with forwarding disabled and the group stops there. My test was off by three pairs.

I ran the same four experiments on the other fixtures. Here's how many of the 1,098 known pairs I recovered. The last three columns each add one step just before address sequence.

```text
                         Default    Similarity    Similarity    Forwarding
                                    + forward     alone         alone
Names on                   1,077         1,078         1,074         1,078
Names on  + call seq.      1,077         1,077         1,074         1,077
Names off                    652           661           565           661
Names off + call seq.        649           657           564           657
```

I went looking for the missing 96 in that third row. In libssl alone I went from 413 correct pairs to 318. Mydoom lost four more. Insider picked up two and minievil picked up one.

The two columns with identical numbers also had identical address pairs. That held for every one of the 30 comparisons, including the six big ones with both settings of the call sequence switch. I checked the default and combined runs against my saved 8.4.0 results too. Every pair lined up. All the readable fixtures here are x86. I'd expect the two columns to part company on AArch64, where code similarity has some actual code to compare.

On the six big comparisons with the other settings at their defaults I got 14,884 downstream matches. The total went from 37,450 to 37,345. I can count how often a matcher had a hand in a pair. I still have to run the experiment twice to find out what would've happened without it.

## The second time I run BinDiff

There's a reason I'm so fussy about a handful of bad matches. Suppose we've matched two basic blocks containing these calls.

```text
Old build              New build
call parse_header      call sub_4100
call log_error         call sub_5800
```

I'd probably open `sub_4100` and see if it parses a header. [BinDiff pairs the targets in order](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/match/call_graph.cc#L206-L235) if they're available. It then matches basic blocks inside those functions and calls the same routine again.

If `parse_header` is 300 instructions long and `sub_4100` is twelve, I'd like to account for the other 288 instructions before we start naming the children. In [BinDiff-NG](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/call_graph.cc#L213-L229) we skip this pairing if the shorter function has less than half as many instructions as the longer one. If either count is unknown we let it through.

Of course, both of our import thunks are exactly the same length.

Suppose I go back to the list of 17 replacements, select `_cexit` and click **Port name**. The next time I export the two databases there's a function called `_free` in each of them. Here's the [first function matcher in the config](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json).

```text
function: name hash matching
```

I can now get a match by name confirming that I was right to copy the name over in the first place.

This is why I wanted **Compare again** to [remember which pairs I verified, matched by hand or ported through](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/rediff.py). I can use those pairs as starting points for the next diff and still see which ones I've had a hand in. That's been in the plugin since [8.2.0](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.2.0).

Six months from now, when I see `_free`, I'd quite like to know whether I spent an afternoon figuring that out or clicked a button.

## Long live BinDiff

Suppose I rename 200 functions on Friday. On Monday I open the same diff against the right IDB. The names are there. Which 200 did I change? What were they called on Thursday?

When I first published this, the plugin knew the answers right up until I closed it.

In 8.7.0 I saved an IDB, quit IDA, started a second copy of IDA 9.4 and restored the old name. The [rename history](https://github.com/mahmoudimus/bindiff-ng/blob/v8.7.0/python/ida_plugin/name_history.py) lives in the IDB. I use both input hashes and both function addresses to find it. Without verifiable hashes, undo lasts for the session.

There's a third name to worry about. Suppose I spent Saturday working out what the function actually does and renamed it myself. If the name in IDA has changed since the import, **Restore previous name** leaves it alone. It also refuses to take the old name away from another function.

I can always run the diff again. It's the afternoon I spent figuring out why there were two calls to the same function that I'd rather keep.

---

### Reproduce any of this

Run the scripts from the repository root. The sample exports are included. To compare binaries or IDA databases directly, you’ll need IDA Pro, a Python interpreter that can import <code>idapro</code> and the BinExport plugin. The worker gets its own matching settings for each run.

- **Seven neighbours (v8.7.0)** — [bindiff-seven.py](/media/files/bindiff-seven.py)
- **One-jump & `call sequence` (v8.2.0):** [bindiff-one-jump.py](/media/files/bindiff-one-jump.py)
- **Call-site caller/callee fix:** [bindiff-callers.patch](/media/files/bindiff-callers.patch) · [bindiff-callers.py](/media/files/bindiff-callers.py) · [bindiff-callers.csv](/media/files/bindiff-callers.csv)
- **Deterministic neighbor sorting:** [bindiff-repeatable.patch](/media/files/bindiff-repeatable.patch) · [bindiff-repeatable.csv](/media/files/bindiff-repeatable.csv)
- **Struct-offset tie-breaker:** [bindiff-offsets.patch](/media/files/bindiff-offsets.patch) · [bindiff-offsets.py](/media/files/bindiff-offsets.py) · [bindiff-offsets.csv](/media/files/bindiff-offsets.csv)
- **Zero-match code similarity & trace (v8.4.0):** [bindiff-zero-bench.py](/media/files/bindiff-zero-bench.py) · [bindiff-zero-bench.csv](/media/files/bindiff-zero-bench.csv) · [bindiff-zero-trace.txt](/media/files/bindiff-zero-trace.txt) · [bindiff-zero-trace.patch](/media/files/bindiff-zero-trace.patch) · [bindiff-zero-trace.py](/media/files/bindiff-zero-trace.py) · [bindiff-headless.py](/media/files/bindiff-headless.py)
- **Explicit subgroup forwarding (v8.5.1):** [bindiff-forwarding.py](/media/files/bindiff-forwarding.py) · [bindiff-forwarding.csv](/media/files/bindiff-forwarding.csv)
