+++
Title: BinDiff considered harmful, long live BinDiff
Slug: modern-bindiff
Date: 2026-12-17
Author: Mahmoud
Tags: reverse engineering, ida pro, bindiff, python, cython
Classification: blog
Bindiffviz: true
Excerpt: I asked BinDiff to show me just the functions with a similarity of 1.00. It suggested I rename strlen to _printf.
Cover: orbits-green
+++

There is a button in my IDA plugin that says **Port 17 names + comments**.

If I click it, here are three of the helpful favors it will do for me:

```text
This database          Other binary      Similarity
InternetCloseHandle    _fprintf              1.00
_cexit                 _free                 1.00
strlen                 _printf               1.00
```

A perfect **1.00** on all three. If I click that button, I will confidently inform my future self that `strlen` is actually `_printf`.

**BinDiff is one of the best tools in reverse engineering.** It has saved me days—probably weeks—of staring at the same binary twice. I spend hours in IDA naming a few hundred functions, annotating structs, leaving breadcrumbs for myself. Then a new build drops, and instead of starting from zero, I run BinDiff.

And then the actual experience of using it starts.

<!-- GIF TODO: Split-screen or short capture showing the stock BinDiff modal wait box freezing IDA and launching the Java UI over TCP vs. BinDiff-NG's non-blocking dockable progress bar. -->

## Everything that drives me crazy about BinDiff

Let's be honest about what goes wrong when you actually use [BinDiff](https://github.com/google/bindiff) on a real database:

1. **It freezes your workspace.** Start a comparison and IDA throws up a [modal wait box](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/main_plugin.cc#L442). You can't keep reading the function you were just looking at. You sit there and watch a dialog.
2. **It runs a client/server circus on your laptop.** Want to see what changed in one function's control-flow graph? The IDA plugin [sends a message over TCP](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/visual_diff.cc#L112-L133) to a separate Java UI. If it isn't running, it launches it and retries. I have nothing against Java, but I now have two disassemblies, a match database, and a local TCP protocol just to ask *what did I call this function last time?*
3. **It paints lies in reassuring green.** BinDiff's matched-functions window has 18 columns of useful data. Here is how [it picks the row color](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/matched_functions_chooser.cc#L119-L144):
   ```cpp
   attrs->color = GetMatchColor(match.similarity);
   ```
   What color would you like `strlen` ↔ `_printf` to be? Because with a score of `1.00`, the chooser paints it the exact same green as a function compiled twice without changing a byte.
4. **You can't interrogate the results.** Most of the time I don't want to spend thirty minutes staring at two graphs. I want to know *which* of 400 matches deserve that thirty minutes. Which graphs changed while similarity stayed high? Which pairs matched by name alone? If I import names, which of *my* names am I about to clobber?
5. **The config lies to you.** Setting an algorithm's `confidence` to `0` doesn't turn it off. It still matches functions. It just whispers its score afterward.
6. **The pipeline is a black box.** A matcher that gets *zero* matches can still silently rewrite half your diff just by changing which subgroup gets handed to the next step.
7. **It turns your mistakes into "evidence."** Port one bad name back into IDA, and on the next diff, name hash matching treats your mistake as ground truth.

In fairness, those three `1.00` disasters at the top of this post came out of *my own fork*. I'd love to blame the Java UI and go home, but this goes deeper than UI polish.

So I forked it anyway. It's called [BinDiff-NG](https://github.com/mahmoudimus/bindiff-ng).

## Show me the ones I'm going to regret

First, I fixed the workflow friction.

The diff runs in a background worker process with a dockable progress bar in IDA. Close the dock, keep reading disassembly, cancel partway through and inspect whatever it found. For a quick look at a function, I draw [my side's control-flow graph only](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/panels.py#L651-L710) and color the blocks by what matched—because if I'm hunting for a new branch, *mine* is the side I care about.

And then I built the single most useful feature in the fork: **a search box.**

On [insider](https://github.com/mahmoudimus/bindiff-ng/tree/v8.2.0/fixtures/insider)—a tiny test binary compiled once with GCC and once with LCC—I typed:

```text
changed:graph sim:>=0.9
```

Zero results. Lower the `9` to a `7` and five pop up, including `_xor` and `_MD5Transform`. Turn on **Follow selection**, arrow down, and IDA jumps straight to each function. Clear the box, type `found-by:name`, and instantly isolate every symbol match.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-search.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-search.png">
    <img src="/media/images/bindiff-search.gif" width="1060" height="233" style="max-width: 100%; height: auto" alt="The table goes from 108 matches to 79 changed graphs. A similarity floor of 0.9 leaves none. Lowering it to 0.7 reveals five.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> Same two binaries. I changed a 9 to a 7 and immediately found the five functions worth reading.</figcaption>
</figure>

Next, I made the importer *dry-run itself* and put the verdict in a column, so I could filter on what it **would** do before clicking anything. Out of 108 matches, the defaults offered to bring over 16 new names and overwrite 18 of mine.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-review.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-review.png">
    <img src="/media/images/bindiff-review.gif" width="1060" height="308" style="max-width: 100%; height: auto" alt="Filtering with sim:1 leaves 17 potential replacements. Review selects them. Adding _cexit narrows the list to a single proposed rename to _free.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> Dry-running the import before it clobbers a single name. Click any GIF to enlarge.</figcaption>
</figure>

Fine, I thought. Let's be conservative. I'll type `sim:1` and only take the slam dunks.

**Seventeen matches came back. All seventeen were replacements.**

And you've already seen three of them.

## What 1.00 actually buys you

Here is the entire disassembly of `_cexit` and `_free` in those two binaries:

```nasm
; GCC, _cexit
00405C20  FF 25 E0 A2 40 00    jmp dword ptr [0040A2E0h]

; LCC, _free
00404B6C  FF 25 24 83 40 00    jmp dword ptr [00408324h]
```

That's not a function. That's a doorway. One basic block, one indirect jump. Everything that actually separates `_cexit` from `_free` lives on the other side of that pointer.

Look at [BinDiff's similarity formula](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L523-L558): if all blocks and all instructions on both sides matched, it takes a shortcut and returns `1.0`. Technically true! Every single instruction in that one-instruction stub matched another indirect jump. It is also completely, spectacularly useless.

I almost added another filter for instruction count. That's how you accidentally build a terrible programming language inside a text box. I already have a programming language I like, so I wrapped the C++ engine in [Cython](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/core.pyx) and made BinDiff `import`-able directly against `.BinExport` files—no IDA required.

With the [8.2.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.2.0):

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

**Seventeen for seventeen.** Same algorithm. One instruction apiece.

**Address sequence** is what BinDiff reaches for when it has leftover unmatched functions. It [sorts each side](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_address_sequence.cc) by instruction count and address order, then zips them together by position. Doing that across two different compilers' rows of six-byte jump stubs is basically astrology.

## Confidence is a sigmoid, not a truth

In BinDiff-NG, I added a Match inspector next to the table so I could see *why* two functions matched without popping open a graph. For `_cexit` ↔ `_free`, it proudly announced: **Block coverage 0.62**. Four lines lower: **Matched blocks 1 of 1 / 1**.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-inspector.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-cexit.png">
    <img src="/media/images/bindiff-inspector.gif" width="479" height="633" style="max-width: 100%; height: auto" alt="The inspector switches from _xor to _MD5Transform to _free. The last pair has similarity 1.00, block coverage 0.62 and one matched block out of one.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> Block coverage 0.62 on a function with 1 of 1 blocks matched. Pause on the still frame to savor the irony.</figcaption>
</figure>

Which 62% of a single jump instruction did I match?

None of it. That was a bug in my English. The attribute is called `confidence`; [I had renamed it in the UI](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/inspection.py#L65), and the original name was much more honest.

Here is where `0.6224593312018547` actually comes from:

- `function: address sequence` has a [configured weight](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json#L84-L85) of `0.4`.
- `MD index matching (top down)` paired the basic blocks with a weight of `0.7`.
- BinDiff [averages those weights](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L426-L446) and feeds the result into a sigmoid:

```python
from math import exp
print(1 / (1 + exp(-10 * ((0.4 + 0.7) / 2 - 0.5))))
# 0.6224593312018547
```

**You don't need either binary to compute that number.** It is pure config. When I bumped address sequence's weight from `0.4` to `0.8`, BinDiff's confidence shot up to `0.924142`. Same two stubs. Same addresses. Same one block. My own confidence hadn't budged.

Drag this slider all the way to the left—there's an extra notch past zero.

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

**Zero does not mean off.** At `0.0`, address sequence still runs and still claims pairs. Only at **Off** did I actually remove it from the list.

And watch what happened when I did:

- Address sequence had made **18 matches** out of 108.
- Simple math predicts **90** matches left. I got **97**.
- Twenty pairs disappeared, nine new ones appeared, and against the [truth file of 99 known pairs](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/fixtures/insider/insider_gcc_vs_insider_lcc.truth), accuracy *went up* from **86/99 to 91/99**—recovering `sub_401B3C` ↔ `_cmd_logstart` via a [neighbor-assignment pass I'd added](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.h).

*(Before you turn it off permanently: one of the two remaining `1.00` matches still paired `strlen` with `_strdup_0`.)*

> **BinDiff's matching algorithms aren't independent voters. They're a stateful pipeline.** An algorithm's weight is cosmetic. Its place in line decides what problem every algorithm after it gets to solve.

## Ghosts at `(65535, 65535)`

Once you learn that zero doesn't mean off, you start eyeing every zero in every config file. Right there in [Google's default `bindiff.json`](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/bindiff.json#L86-L93) sits:

```json
{
  "name": "function: call sequence matching(sequence)",
  "confidence": 0
}
```

I had ripped that step out of BinDiff-NG's defaults. Just to see, I put it back in—still at weight zero—right before the neighbor pass. Total pairs went from `108` to `116`. Known pairs recovered went from **`86/99` to `88/99`**.

A lazier engineer would have stopped at the summary table and shipped it.

Instead, I checked *which* pairs moved. Nine showed up, one vanished. Three of the nine were right; **five directly contradicted the truth file**, and one was ungraded. When I logged what the matcher actually saw for `_getcd`, it printed this:

```text
GCC        Call position     LCC        Call position     Name
00401B3C   (65535,65535)     004038BB   (65535,65535)     _cmd_logstart
00401E5E   (65535,65535)     00403B79   (65535,65535)     _cmd_download
```

Apparently every function on earth calls `_getcd` at instruction 65535 of block 65535.

That's [the sentinel returned](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.cc#L692-L714) when a lookup can't find the call instruction. Why couldn't it find it? Because `_cmd_logstart` calls `_getcd`, not the other way around. [BinDiff walks the call graph in both directions](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L271-L306)—first callees, then callers—but the call-sequence lookup assumed it was always walking down.

Tied at `(65535, 65535)`, the matcher zipped both lists together in address order. On `_getcd`, GCC and LCC happened to lay out those two callers in the same order, so the bug got lucky. One line later on `_exit`, GCC had two callers (`_cmd_logstop`, `_cmd_system`) while LCC had eight—with `_cmd_system` sitting fifth. We ran out of GCC three functions early.

And `call sequence` wasn't the only one. The *exact* and *topology* matchers used the exact same broken lookup.

So I fixed all three: stop feeding a caller pair when walking *up*, and drop candidates whose call instruction is missing when walking *down*. Six failing tests became nine passing tests. Then I benchmarked all four truth-file fixtures (1,098 known pairs) with name matching turned off, ten times in a row:

```text
Name matching off          Right       Wrong
8.2.0                        661         213
Fixed                    650–652     195–197
```

Stare at that hyphen: **`650–652`.** Same binary. Same inputs. Same flags. Nine times `libssl` scored 403. Once it scored 405.

## My own bug, and the byte I threw away

I diffed the two runs. Out of 534 matches, exactly two functions had traded places:

```text
                            403          405
SSL_CTX_add_client_CA       0x2e060      0x2e100
SSL_add_client_CA           0x2e100      0x2e060
```

Who did it? **Me.** My neighbor-assignment solver was staring at this 2×2 matrix:

```text
                          SSL_add_client_CA   SSL_CTX_add_client_CA
SSL_CTX_add_client_CA     4.455357142857143   4.455357142857143
SSL_add_client_CA         4.455357142857143   4.455357142857143
```

Not rounded. Bit-for-bit identical. I had [sorted the columns](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L344-L377) and left the [rows in hash-table iteration order](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L115-L134). Every fresh process flipped a coin. Sorting both axes by address made all 16 configurations × 10 runs byte-for-byte deterministic. It also made `libssl` *reliably* wrong (`403`, not `405`).

<!-- GIF TODO: Short loop comparing the two GCC builds of SSL_CTX_add_client_CA and SSL_add_client_CA highlighting the 0xa0 vs 0xec struct offsets after all 5 callees tie. -->

Opening both functions settled it in two seconds. Same five callees, zero callers. The call graph had nothing left to say. Then I read one `mov` from each:

```nasm
; GCC 4.3.3
mov eax, [esi + 0xa0]    ; SSL_CTX_add_client_CA
mov eax, [esi + 0xec]    ; SSL_add_client_CA

; GCC 3.4.6 (in address order)
mov eax, [ebx + 0xec]
mov eax, [ebx + 0xa0]
```

[BinExport had already gone to the trouble](https://github.com/google/binexport/blob/main/binexport2.proto#L171-L191) of writing out the operand expression tree. By the time it reached my solver, I had stripped all four instructions down to [`mov`](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.cc#L306-L317).

Keeping one strict tie-breaker—a positive `[register + constant]` offset appearing in at least two distinct instructions, skipping stack/frame registers and refusing ambiguous functions—only fires when the entire matrix is flat and the offsets form a 1-to-1 bijection. With names off, total accuracy climbed from `650/197` to **`652/195`**, and nothing else in 188 runs moved a hair.

## The algorithm that matched nothing

At this point I thought I had BinDiff figured out. Then I ran the two Mydoom exports in 8.4.0 through **Default** and **Experimental** (which adds three algorithms).

Both returned 245 matches. I nearly closed the window.

```text
                Pairs    In the answer key    Partner for 0x401cf0
Default           245                  239                0x404db0
Experimental      245                  240                0x406d70
```

One function moved—to the right answer. Which of the three new algorithms got credit? **None of them.** Old faithful `function: address sequence` did.

<figure>
  <a href="/media/images/bindiff-algorithms.png"><img src="/media/images/bindiff-algorithms.png" width="1150" height="790" style="max-width: 100%; height: auto" alt="BinDiff's algorithm settings in IDA showing the matching order, pairs, time and calls for each step."></a>
  <figcaption>I can sort by time to see where the run went. The priority column tells me the order the algorithms actually ran in.</figcaption>
</figure>

I dropped down to Python with the [8.4.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.4.0) and added one experimental algorithm at a time. The culprit was `function: code similarity`. Here are its stats:

```text
{'matches': 0, 'share': 0.0, 'time': 0.085551, 'calls': 86}
```

**86 calls. 86 microseconds. Zero matches.**

Put it one line *before* `address sequence`: you reproduce **Experimental** (`240/245`, `address sequence` called 126 times). Move it one line *after*: you reproduce **Default** (`239/245`, `address sequence` called 45 times).

Mydoom is 32-bit x86. In 8.4.0, [code similarity requires a position-independent hash](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L49-L53) that [we only generate for AArch64](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/position_independent.h#L62-L98). It literally *cannot* match anything in an x86 binary.

So it was acting as a **funnel.**

BinDiff had already paired `HeapFree` and `GetProcessHeap` by name. When it walks backwards to match their callers, it hands a tiny subgroup of unmatched callers to `code similarity`. On x86, `code similarity` matches nobody and [forwards the leftover subgroup](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L232-L253) to the next algorithm in line:

```text
                          Original          Optimized
19. HeapFree              0x401cf0 (21)     0x403770 (95)
                                            0x406d70 (20)

20. GetProcessHeap        0x404c80 (80)     0x403770 (95)
                          0x401cf0 (21)     0x406d70 (20)
```

Address sequence [sorts each side by size](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_address_sequence.cc#L46-L70) and compares first-to-first, second-to-second. In group 19, `21` hits `95` and fails. In group 20, `80` and `95` fail the same check—**putting `21` and `20` both in second place.** Same MD index (`0.32858757874882794`). Match! The 80-instruction function saved the 21-instruction function just by standing in front of it.

Without that handoff, `address sequence` runs on the *whole program* (16 functions vs. 20), where `0x401cf0` lands 13th and gets paired with the wrong 39-instruction function (`0x404db0`). Skip handoff #20 alone and the right match vanishes.

And how does `code similarity` even know it's looking at a subgroup instead of the whole program?

```cpp
const bool handed_a_group =
    &flow_graphs_1 != &context.primary_flow_graphs_;
```

It compares the **memory addresses of the two containers.**

So much for a "disable algorithms with zero matches" button. Across 30 benchmark combinations, inserting this zero-match step before `address sequence` changed **16 out of 30** diffs. On the four truth-file fixtures with names off, accuracy jumped from `652/195` to **`661/183`**. On the six big real-world binaries, 3,478 pairs disappeared and 3,373 new ones replaced them (`37,450 → 37,345`).

In [8.5.1](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.5.1), I stopped hiding that behavior behind an AArch64 matcher. I added a **Downstream** column so you can filter `matches:0 downstream:>0` and immediately catch every "zero-match" step that's quietly steering the run.

<figure>
  <a href="/media/images/bindiff-downstream.png"><img src="/media/images/bindiff-downstream.png" width="1270" height="840" style="max-width: 100%; height: auto" alt="The Matching algorithms dialog in IDA filtered to six function steps with zero direct matches and positive downstream counts. Code similarity shows five downstream."></a>
  <figcaption>Six function matchers and one basic block matcher survived the filter. I'd only been picking on one of them.</figcaption>
</figure>

<!-- GIF TODO: Quick capture toggling 'function: subgroup forwarding' above address sequence and 'Forward unmatched subgroups' off on code similarity in the 8.5.1 dialog. -->

And I made the handoff explicit: **`function: subgroup forwarding`**, plus a **Forward unmatched subgroups** checkbox (`forward_subgroups=False` in Python). Running forwarding *alone* reproduced every single address pair across all 30 x86 comparisons. Leaving `code similarity` in place with forwarding turned *off* cratered `libssl` (names off) from **413 to 318** correct matches, because it swallowed the handoffs instead of passing them along.

## The echo chamber

Which brings us right back to **Port 17 names + comments.**

One bad match doesn't stop at one bad name. When BinDiff pairs two basic blocks that each make two calls, it [pairs the call targets in order](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/match/call_graph.cc#L206-L235) and recurses straight into them. (In BinDiff-NG we skip that if the shorter function has less than half the instructions of the longer one—great, unless both functions are a single `jmp`.)

The real trap springs *next time*. Click **Port name** on `_cexit` ↔ `_free`, and on the next export *both* binaries have a function called `_free`. Guess who gets first crack at matching them?

[Name hash matching.](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json)

> **Me:** Are you sure this is `_free`?<br>
> **BinDiff:** That's what you called it.

You just manufactured the evidence for your own mistake.

That's why **Compare again** in [8.2.0](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.2.0) tracks provenance. It lets you [carry forward the pairs you verified, set by hand, or ported](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/rediff.py)—while keeping the marks attached, so you never confuse something you actually reversed with an old guess you accidentally echoed forward.

I started out wanting to know what I called a function last time. It turns out there is a much more important question:

*Did I figure that out, or did I copy it from myself?*

---

### Reproduce any of this

Every script, CSV, and patch from these experiments is still right here:

- **One-jump & `call sequence` (v8.2.0):** [bindiff-one-jump.py](/media/files/bindiff-one-jump.py)
- **Call-site caller/callee fix:** [bindiff-callers.patch](/media/files/bindiff-callers.patch) · [bindiff-callers.py](/media/files/bindiff-callers.py) · [bindiff-callers.csv](/media/files/bindiff-callers.csv)
- **Deterministic neighbor sorting:** [bindiff-repeatable.patch](/media/files/bindiff-repeatable.patch) · [bindiff-repeatable.csv](/media/files/bindiff-repeatable.csv)
- **Struct-offset tie-breaker:** [bindiff-offsets.patch](/media/files/bindiff-offsets.patch) · [bindiff-offsets.py](/media/files/bindiff-offsets.py) · [bindiff-offsets.csv](/media/files/bindiff-offsets.csv)
- **Zero-match code similarity & trace (v8.4.0):** [bindiff-zero-bench.py](/media/files/bindiff-zero-bench.py) · [bindiff-zero-bench.csv](/media/files/bindiff-zero-bench.csv) · [bindiff-zero-trace.txt](/media/files/bindiff-zero-trace.txt) · [bindiff-zero-trace.patch](/media/files/bindiff-zero-trace.patch) · [bindiff-zero-trace.py](/media/files/bindiff-zero-trace.py) · [bindiff-headless.py](/media/files/bindiff-headless.py)
- **Explicit subgroup forwarding (v8.5.1):** [bindiff-forwarding.py](/media/files/bindiff-forwarding.py) · [bindiff-forwarding.csv](/media/files/bindiff-forwarding.csv)
