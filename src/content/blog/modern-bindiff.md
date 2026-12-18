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

There's a button in my IDA plugin that says **Port 17 names + comments**. Here are three of the things it'll do if I click it.

```text
This database          Other binary      Similarity
InternetCloseHandle    _fprintf              1.00
_cexit                 _free                 1.00
strlen                 _printf               1.00
```

I think I'll leave that button alone. I've had considerably less success leaving BinDiff alone.

I use [BinDiff](https://github.com/google/bindiff) to find functions I've already spent a fair amount of time finding. I'll have a database in IDA with a few hundred functions I've named, comments I've written, structures I've figured out, etc. Then somebody releases a new build and I get to enjoy the experience all over again.

BinDiff can save me days of work. The experience of exploring the results is ...less than optimal.

## What I'd like to do while I'm in IDA

Suppose I'm in the middle of figuring out what a function does. I have an older version of the program open in another database. I'd like to see what I called this function last time.

I start a comparison. While that's running I'd like to carry on looking at the function.

[Wait box.](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/main_plugin.cc#L442)

OK. The comparison finishes. I'd like to see what changed in the graph. The [IDA plugin sends a message over TCP](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/visual_diff.cc#L112-L133) to the Java UI. If the UI isn't running, it starts it and tries again.

I have nothing against Java. I do find it amusing that at this point I've got two disassemblies, a database of matches and a client/server application running on my laptop. I wanted to know what I called a function.

And now I'm curious about the other matches. Are there any where the graph changed but the similarity is still high? How many were matched by name? If I import the names from the old database, which of *my* names am I going to clobber?

Have a look at [the code that fills in a row](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/ida/matched_functions_chooser.cc#L119-L144) in BinDiff's matched functions window. There are 18 columns. Almost everything I want to ask a question about is already there.

Here's how it picks the color of the row.

```cpp
attrs->color = GetMatchColor(match.similarity);
```

What color would you like `strlen` and `_printf` to be?

Those three pairs at the top of the post came out of my fork. I mention this because I'd love to blame the whole thing on the Java UI and go home. Given those scores, the IDA chooser would give all three the same color as a function I'd compiled twice without changing a byte.

If I'm going to spend half an hour comparing two graphs, by all means give me both graphs. Most of the time I'm trying to decide *which* of a few hundred functions I'm going to spend that half hour on. For that I'd like to ask for all the perfect matches that consist of one lousy instruction and see the entire list shrink to fit.

So I forked it. It's called [BinDiff-NG](https://github.com/mahmoudimus/bindiff-ng).

## Show me the ones I'm going to regret

I moved the comparison into a worker process and put the progress bar in a dock in IDA. I can close the dock, go back to what I was doing and open it again. I can also cancel partway through matching and have a look at whatever it's found so far.

For a quick look at a function I draw [the graph of the function I have open in IDA](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/panels.py#L651-L710) and color the blocks according to what matched. I only draw my side. If I'm trying to work out where a new branch went, that's usually the side I'm interested in anyway.

The part I like most is a text box. I tried this on [insider](https://github.com/mahmoudimus/bindiff-ng/tree/v8.2.0/fixtures/insider), a little program in the test suite compiled once with GCC and once with LCC.

```text
changed:graph sim:>=0.9
```

Show me the functions whose graphs changed and whose similarity is at least 0.9.

All zero of them.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-search.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-search.png">
    <img src="/media/images/bindiff-search.gif" width="1060" height="233" style="max-width: 100%; height: auto" alt="The table goes from 108 matches to 79 changed graphs. A similarity floor of 0.9 leaves none. Lowering it to 0.7 reveals five.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> The same two files throughout. I changed a 9 to a 7.</figcaption>
</figure>

At 0.7 I get five. There's an `_xor` and an `_MD5Transform` in there. I can turn on **Follow selection**, arrow down the list and watch IDA jump to each function. If I want to see which ones matched by name instead, I clear the field and type `found-by:name`.

The question about clobbering my names took a little more work. Whether I'm about to overwrite a name depends on what's in my database *now* and on the thresholds I've picked for the import.

So I made the importer tell me what it would do and put the answer in a column. Now I can sort and filter on something I haven't done yet.

Here's **Ready to port**. Watch the button at the bottom right.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-review.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-review.png">
    <img src="/media/images/bindiff-review.gif" width="1060" height="308" style="max-width: 100%; height: auto" alt="Filtering with sim:1 leaves 17 potential replacements. Review selects them. Adding _cexit narrows the list to a single proposed rename to _free.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> These are the plugin's Qt widgets running outside IDA on the sample data. Click any GIF to enlarge it.</figcaption>
</figure>

There are 108 matches. At the default settings I can bring over 16 names and replace 18. Clicking **Review the 18** selects the replacements.

Well, let's be conservative. I'll type `sim:1` and only take the ones with a similarity of 1.00.

All 17 of them are replacements. You've seen three of them.

## What does 1.00 buy me?

Here's the entire disassembly of `_cexit` and `_free` in those two files.

```text
; GCC, _cexit
00405C20  FF 25 E0 A2 40 00    jmp dword ptr [0040A2E0h]

; LCC, _free
00404B6C  FF 25 24 83 40 00    jmp dword ptr [00408324h]
```

Ah. Neither of these is the implementation of the function. They're little stubs that jump through a pointer. The bit that would settle the question of what each function does is at the other end of the jump.

BinDiff breaks a function up into basic blocks, the straight stretches of code between branches. Each of these has one block containing one jump. If you look at [the code that calculates similarity](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L523-L558), there's a shortcut. If all the blocks and all the instructions on both sides matched, it returns 1.0.

That explains one pair. What about the other 16?

## I want to `import bindiff`

I could add another filter for the number of instructions. At some point I'm going to have implemented a fairly lousy programming language in a text box.

I already have a programming language I like.

I wrapped the C++ engine in [Cython](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/core.pyx) so I could use BinDiff as a library. The two disassemblies are in the repository as `.BinExport` files. For the rest of this experiment I don't even need IDA.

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

All 17. Same algorithm, one matched instruction apiece.

**Address sequence** is one of the things BinDiff tries when it still has functions left over. It [orders the candidates](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_address_sequence.cc) using instruction count and address order, then pairs them by position. Imagine doing this with a row of six-byte jumps.

## A bug in my English

I put a Match inspector next to the table so I could see why BinDiff paired two functions without having to open a graph for every row. Here I'm going through `_xor`, `_MD5Transform` and our old friend `_free`.

<figure data-bindiff-demo style="margin: 1.5em 0">
  <a href="/media/images/bindiff-inspector.gif"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="/media/images/bindiff-cexit.png">
    <img src="/media/images/bindiff-inspector.gif" width="479" height="633" style="max-width: 100%; height: auto" alt="The inspector switches from _xor to _MD5Transform to _free. The last pair has similarity 1.00, block coverage 0.62 and one matched block out of one.">
  </picture></a>
  <figcaption><button type="button" hidden>Show still</button> Use the still frame to take a closer look at the last pair.</figcaption>
</figure>

See the line that says **Block coverage 0.62**? A few lines down it says **Matched blocks 1 of 1 / 1**.

Which 62% of the jump did I match?

The Python attribute is called `confidence`. [I changed its name for the UI](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/ida_plugin/inspection.py#L65). The original name was considerably better.

The address sequence step has a [configured weight](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json#L84-L85) of 0.4. A second algorithm, called MD index matching (top down), paired the two basic blocks. Its weight is 0.7.

BinDiff [counts how often each step contributed](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L426-L446), averages the weights and puts the result through a sigmoid. In this case each step contributed exactly once. We can do the whole calculation in two lines of Python.

```python
from math import exp
print(1 / (1 + exp(-10 * ((0.4 + 0.7) / 2 - 0.5))))
```

```text
0.6224593312018547
```

There it is, down to the last decimal place. We didn't need either binary to calculate it.

## How much confidence would you like?

I changed the weight of address sequence from 0.4 to 0.8 and ran the comparison again. Same two jumps. Same addresses. Same one matched block. BinDiff's confidence had gone up to 0.924142. Mine was about where it had been.

I ran it at every tenth from zero to one. Try dragging the slider all the way to the left. There's an extra position just past zero.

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

At zero, the algorithm still gets to pick the pair. All I've done is tell BinDiff how much weight to give its opinion afterwards. At **Off** I took it out of the list of algorithms altogether.

Address sequence had made 18 matches. Take 18 away from 108 and you get 90. I got 97.

I checked the two sets of address pairs. Twenty disappeared and nine new ones turned up. A function that gets paired off early is unavailable to the next algorithm. And once two functions are paired, their callers and callees give BinDiff clues about other pairs. Removing a step changes the problem the remaining steps get to solve.

There's a [file of 99 known pairs](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/fixtures/insider/insider_gcc_vs_insider_lcc.truth) next to the two exports. With address sequence enabled I recovered 86 of them. With it disabled I recovered 91. One of the new pairs was `sub_401B3C` and `_cmd_logstart`. That's a name I'd actually like to have.

I looked up which algorithm had found it. It was [one I added to the fork](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.h). It looks at the functions left over at the end and asks how many of their callers and callees we've already paired up. If two functions are both making a good case for the same partner, it gets to consider both claims together. Here it got a chance to do that because an earlier step had sat the whole thing out.

The file doesn't say anything about `_cexit` and `_free`. And if you're tempted to turn off address sequence permanently, one of the two remaining matches with a similarity of 1.00 pairs `strlen` and `_strdup_0`.

## Who put a zero in the config file?

I went looking through [BinDiff's default configuration](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/bindiff.json#L86-L93) and found this little gem.

```json
{
  "name": "function: call sequence matching(sequence)",
  "confidence": 0
}
```

Different algorithm. Same question about zero. We'd taken this particular step out of the defaults in BinDiff-NG. I put it back in, just before the final pass that looks at neighbors, and left address sequence at 0.4.

```text
                                Pairs    Found in the file of 99
BinDiff-NG 8.2.0                  108             86
With the extra step at zero       116             88
```

Which two?

Well, three. I gained `_cmd_logstart`, `_cmd_download` and `_StartLog`. I lost `_cmd_system`. And the algorithm I'd just turned on didn't even find `_StartLog`. The *exact* matcher did.

I put a print statement in [the call sequence matcher](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_call_sequence.cc#L43-L74) and built the command line version. I checked that I got the same 116 pairs and the same matching algorithms as the Python wheel.

Here's what it had to work with when it got to `_getcd`. I've filled in the names from the file of known pairs.

```text
GCC        Call position     LCC        Call position     Name
00401B3C   (65535,65535)     004038BB   (65535,65535)     _cmd_logstart
00401E5E   (65535,65535)     00403B79   (65535,65535)     _cmd_download
```

Apparently everybody likes to make a call at instruction 65535 of block level 65535.

That's [what the lookup returns when it can't find the call](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.cc#L692-L714). And there's a very good reason it can't find it. `_cmd_logstart` calls `_getcd`. We're looking for the instruction in `_getcd` that calls `_cmd_logstart`.

[BinDiff walks the call graph in both directions](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/differ.cc#L271-L306). Once it's matched a function it tries to match the functions it calls, then the functions that call it. The call sequence lookup assumes we're going the first way.

So we've got a four-way tie. The candidates come out of [a set sorted by address](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/flow_graph.h#L264-L270). The sequence matcher numbers them from zero on each side and pairs zero with zero and one with one. GCC and LCC happened to lay those two callers out in the same order.

Now that we've matched `_cmd_logstart`, we can actually look inside it. Both versions call `_StartLog` at `(1, 5)`. I checked. There's our third match.

I ran it again with one change. I made the sequence matcher sit out `_getcd` alone. All three of those pairs disappeared. `_cmd_system` was still missing.

So where did `_cmd_system` go?

The next line in my log was `_exit`. Two callers left on one side. Eight on the other. Same 65535s all the way across. Here's how far we got down the list.

```text
GCC caller         LCC caller
_cmd_logstop       _cmd_pwd
_cmd_system        _cmd_info
```

`_cmd_system` was fifth on the LCC side. We ran out of GCC about three functions ago.

In all, nine pairs turned up and one went away. Of the nine, three agree with the file, five contradict a known address pair and one I can't grade. If I'd stopped at 88 out of 99 I'd have put the thing back in.

You can [download the experiment](/media/files/bindiff-one-jump.py) and run `python bindiff-one-jump.py` from the same checkout. It starts a fresh Python process for each run and prints the ten changed pairs with the algorithm that picked each one. The print statement inside the C++ matcher was just for my benefit.

## I fixed it and lost two more functions

I'd taken the sequence step out of the defaults some time ago. Guess what the *exact* and *topology* steps use to look up a call.

I tried a smaller experiment. I compared the GCC build with itself, told BinDiff where `_StartLog` was on both sides and gave it just one matching algorithm to play with.

```text
_cmd_logstart  →  _StartLog  →  0x405f60
                  ^^^^^^^^^
                  you are here
```

I can open `_StartLog` and point at the instruction that calls `0x405f60`. I'd be quite impressed if you could show me the instruction in there that calls `_cmd_logstart`.

All three algorithms found both functions.

I made two changes. When we walk up the graph looking for callers, we quit telling the matcher we've got a pair of callers for it. And if we walk down the graph and can't find the call in the disassembly, we leave that candidate out before we start numbering things.

I gave each algorithm three tests. Find the function on the right. Leave the one on the left alone. Given two missing call positions, please resist the temptation to tell me they're equal. Six failures before, all nine passing after.

Then I went back to GCC vs. LCC. With the defaults I went from 86 known pairs to 84. I lost the startup routine and, for the second time, `_cmd_system`.

I ran both builds on all four pairs of files that come with answers. There are 1,098 known pairs. For each address on the left I counted whether BinDiff found its partner, picked somebody else or left it alone.

```text
                           Right    Wrong    No match
8.2.0                      1,079        8          11
Fixed                      1,077        8          13
```

Well, that went well. Then I noticed I'd got 737 out of 737 on libssl. I turned off name matching. Here's the first run.

```text
                8.2.0           Fixed
              Right  Wrong    Right  Wrong
insider          27     61       26     61
libssl          413    147      403    131
minievil         16      4       16      4
mydoom          205      1      205      1
Total           661    213      650    197
```

I nearly wrote that I'd given up 11 good matches to avoid 16 bad ones. Have a look at libssl. Six wrong answers became right. Three right answers became wrong. Fourteen wrong answers went away altogether. So did eighteen right ones. And five functions I'd missed turned up with the right names.

What if I put the sequence step back in now?

I ran the whole thing ten times. I was expecting to be able to delete nine of the result files.

```text
Name matching off          Right       Wrong
8.2.0                        661         213
8.2.0 + sequence             613         262
Fixed                    650–652     195–197
Fixed + sequence         647–649     204–206
```

Nine times I got 403 right on libssl with the fix and sequence off. Once I got 405. Same two files, same executable, same options. With name matching on, the totals in the first table held up all ten times.

I'm leaving sequence off. With names off, the best I got with sequence was 649 right. The worst I got without it was 650, with seven fewer mistakes.

I also tried all six ways of picking two files out of the four in `fixtures/benchmark`. With the defaults I got 39,330 pairs across the six comparisons before the fix and 37,420 after. There's no answer key for those. I can't tell you I fixed 1,910 mistakes.

Neither build could read `fixtures/self-diff/insider.BinExport`. I compared the GCC export with a copy of itself instead. Both builds paired all 219 of the functions they matched with themselves.

You can [download the results](/media/files/bindiff-callers.csv), [the patch with the tests](/media/files/bindiff-callers.patch) against 8.2.0 and [the script I used](/media/files/bindiff-callers.py). Save a copy of the command line binary before rebuilding and run `python bindiff-callers.py ./before ./after` from the checkout. The `wrong_primary` column counts the mistakes in the tables. The `conflicts` column also catches a function I don't have an answer for on the left claiming somebody else's partner on the right.

## Where did the other two go?

I saved the address pairs from a run that got 403 and a run that got 405. Both had 534 matches. Here's the entire difference.

```text
                            403          405
SSL_CTX_add_client_CA       0x2e060      0x2e100
SSL_add_client_CA           0x2e100      0x2e060
```

They'd traded places. I looked up which algorithm had done it.

Mine.

Remember the last pass that tries to find everybody a partner based on how many of their neighbors we've matched? I printed the weights I was feeding the assignment solver. I've put the names back in so you can play along at home.

```text
                          SSL_add_client_CA   SSL_CTX_add_client_CA
SSL_CTX_add_client_CA     4.455357142857143   4.455357142857143
SSL_add_client_CA         4.455357142857143   4.455357142857143
```

I haven't rounded those to make a point. You can swap the two rows and the solver gets exactly the same four numbers. I get two different names back.

Have a look at [the code I wrote to sort the columns](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L344-L377). Now look at [where I got the rows](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/function_neighbour_assignment.cc#L115-L134).

I used the order they came out of a hash table.

My first regression test ran the comparison eight times. It passed. I hadn't fixed anything yet. I changed the test to start a new process for each comparison. On the third run the two libssl functions switched places. On `insider` it took two runs. I'd missed that one altogether because the score stayed the same.

I sorted both axes by function address and ran each of the four fixtures ten times with each combination of name matching and sequence matching. This time I compared every address pair, including the ones missing from the answer key.

```text
                         Right    Wrong
Defaults                 1,077        8
Defaults + sequence      1,077        9
Names off                  650      197
Names off + sequence       647      206
```

For each of the 16 combinations I got exactly the same address pairs all ten times. With names and sequence off I got 403 on libssl ten times in a row. I've made those two functions reliably wrong.

I could get my two points back by sorting one of the axes backwards. I think I'll refrain.

I ran the six big comparisons twice each with sequence off and twice with it on. Same pairs both times in every case. The defaults gave me 37,423 pairs this time, three more than before. The self-comparison on the GCC file held at 219. The other file still wouldn't load.

[Here's the second patch](/media/files/bindiff-repeatable.patch) to apply after the first one, and [the results of the rerun](/media/files/bindiff-repeatable.csv). The two new tests run with `ctest -R RepeatableMatches --output-on-failure` in the build directory. They compare the addresses themselves. The CSV includes a SHA-256 of each sorted list of address pairs. That would have saved me a fair amount of time the first time around.

## What did I throw away?

I opened the two functions. They both call `X509_get_subject_name`, `X509_NAME_dup`, `sk_push`, `sk_new_null` and `X509_NAME_free`. Neither one has a caller in either export. I think I've got about as much mileage out of the call graph as I'm going to get.

Here's a `mov` from each function in the GCC 4.3.3 build.

```asm
mov eax, [esi + 0xa0]
mov eax, [esi + 0xec]
```

And here they are in GCC 3.4.6, in address order.

```asm
mov eax, [ebx + 0xec]
mov eax, [ebx + 0xa0]
```

You just did a better job of matching them than I did.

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

That last one's my favorite. There's a perfectly good `0x58` on both sides. I'm refusing to guess what happened to the other field.

Back to the unmodified files. With name matching off, libssl went from 403 right and 131 wrong to 405 right and 129 wrong. Still 534 matches. This time the test checks both addresses against the answer key.

```text
All four fixtures       Before          After
                       Right  Wrong    Right  Wrong
Defaults                1077      8     1077      8
Defaults + sequence     1077      9     1077      9
Names off                650    197      652    195
Names off + sequence     647    206      649    204
```

I compared the actual lists from all 188 successful runs with the ones I'd saved before the change. The only two functions that changed partners were these two, and only with name matching off. All six big comparisons produced the same pairs as before. The old self-diff file still wouldn't parse.

I'd be a little careful extrapolating from two functions in the same version of the same library. Change the layout of either structure and those offsets can move. Swap two fields and I've just shown you exactly how to fool it.

You can [apply the third patch](/media/files/bindiff-offsets.patch), [run the operand experiment](/media/files/bindiff-offsets.py) or [look through the results](/media/files/bindiff-offsets.csv). I used the 8.2.0 wheel to read and write the exports and the rebuilt command line binary to compare them.

## What did the algorithm that matched nothing do?

I ran the two Mydoom exports in the repository through the **Default** preset. 245 matches. I turned on **Experimental**, which adds three more algorithms, and got 245 matches.

I nearly left it at that.

```text
                Pairs    In the answer key    Partner for 0x401cf0
Default           245                  239                0x404db0
Experimental      245                  240                0x406d70
```

Exactly one function changed partners. The [answer key](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/fixtures/mydoom/Mydoom-vc_orig_vs_Mydoom-vc_optz.truth) says `0x406d70`. I looked up which of the three new algorithms had found it.

`function: address sequence`.

That's the old one. It picked the other address too.

<figure>
  <a href="/media/images/bindiff-algorithms.png"><img src="/media/images/bindiff-algorithms.png" width="1150" height="790" style="max-width: 100%; height: auto" alt="BinDiff's algorithm settings in IDA showing the matching order, pairs, time and calls for each step."></a>
  <figcaption>I can sort by time to see where the run went. The priority column tells me the order the algorithms actually ran in.</figcaption>
</figure>

For this experiment I switched to the [8.4.0 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.4.0). I wanted to move one algorithm at a time and I'd had my fill of clicking checkboxes. Here's the bit of Python that runs a comparison and gets the same numbers I see in IDA.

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

That's 86 calls, about 86 microseconds altogether, zero matches. The timer stops while another algorithm is doing the work. That last detail turns out to matter.

I went back to **Default** and added just `function: code similarity`. I ran it once immediately before address sequence and once immediately after.

```text
Code similarity    Pairs it got credit for    Calls to address sequence    In the answer key
Before                                   0                          126                  240
After                                    0                           45                  239
```

I checked every pair this time. The first run reproduced **Experimental** exactly. Moving that one line down reproduced **Default**.

### Who calls GetProcessHeap?

Both exports are 32-bit x86. I could have predicted the zero. In 8.4.0 [one of the things code similarity requires](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L49-L53) is a position-independent hash. [We only generate those for AArch64](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/position_independent.h#L62-L98).

I put a print statement [at the other end of the function](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_code_similarity.cc#L232-L253).

BinDiff had already paired up `HeapFree` and `GetProcessHeap` by name. Once it knows which functions correspond, it can [walk backwards and ask who calls them](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/differ.cc#L310-L328). Code similarity gets two lists of callers that are still looking for a partner. When it gets a group like this, it hands the leftovers to the next algorithm. On x86 the leftovers are everybody.

I numbered those handoffs. Here are the two that still had my function in them. The numbers in parentheses are instruction counts.

```text
                          Original          Optimized
19. HeapFree              0x401cf0 (21)     0x403770 (95)
                                            0x406d70 (20)

20. GetProcessHeap        0x404c80 (80)     0x403770 (95)
                          0x401cf0 (21)     0x406d70 (20)
```

You can probably pick out the 21 and the 20 in the first group. I did. Address sequence can't. It [sorts each list by size](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/function_address_sequence.cc#L46-L70), largest first here, and compares first with first, second with second. It also [checks the shape of the control flow graph](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/call_graph.cc#L415-L428). In the first group the 21 gets compared with the 95 and fails that check. There's no second entry on the left.

In the second group the 80 and the 95 fail the same check. But now the 21 and the 20 are both second. Their MD indices agree and BinDiff takes the pair. The 80 helped by standing in front of the 21.

Why didn't address sequence get around to doing that on its own? When it's first in line for a new pass, it [starts with the whole program](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/differ.cc#L269-L288). By then there were 16 eligible functions left on one side and 20 on the other. My function came thirteenth. Thirteenth on the right was `0x404db0`, 39 instructions. The one I wanted was sixteenth.

All three functions have the same MD index, `0.32858757874882794`. The [extra check on the instructions](https://github.com/mahmoudimus/bindiff-ng/blob/v8.4.0/match/call_graph.cc#L415-L423) got `-1` for “unavailable” and let both candidates through in their respective runs. By the time the default run got around to looking at callers of `GetProcessHeap`, `0x401cf0` was taken.

I changed one line in the trace to skip a single handoff and ran the same two files again.

```text
Skip nothing            0x401cf0 → 0x406d70
Skip only number 19     0x401cf0 → 0x406d70
Skip only number 20     0x401cf0 → 0x404db0
```

There goes my idea for a “disable everything with zero matches” button.

I added two Python regression tests. One checks that code similarity gets zero pairs in both positions and that address sequence gets called more often in the first one. The other compares the two complete sets of pairs with the defaults and checks who got credit for the one that moved. I reversed the order in the test to make sure both went red.

The C++ test is my favorite. I gave the matcher a synthetic program with one function on each side. Then I copied both lists and gave them to it again. Same two functions. It left the whole program alone and passed the copies to address sequence, which matched them.

How does it know it's looking at a smaller group if the group is the same size as the program?

```cpp
const bool handed_a_group =
    &flow_graphs_1 != &context.primary_flow_graphs_;
```

It compares the addresses of the two containers. I could have spent quite a while staring at the contents.

### How often does this happen?

I ran all four fixtures with answer keys again, ten times per configuration in fresh processes. I left address sequence on throughout. The separate *call sequence* switch below is the one with the zero in the config file from earlier.

```text
                            Default         Insert code similarity
                                            before address sequence
                         Right   Wrong          Right   Wrong
Names on                 1,077       8          1,078       7
Names on  + call seq.    1,077       9          1,077       9
Names off                  652     195            661     183
Names off + call seq.      649     204            657     196
```

I got the same set of pairs on every repeat of a given configuration. Each row accounts for 1,098 known pairs. The remainder went unmatched. In the second row the scores agree and two of the actual pairs changed. In the last row I gained nine correct pairs in libssl and lost one in Mydoom. I'd have been quite pleased with myself if I'd stopped at “up eight.”

Moving code similarity *after* address sequence gave me the default pairs in every one of these comparisons. With it *before*, I got exactly the pairs from the Experimental preset on these four fixtures.

Then I tried the six big comparisons again. One of them, `730ba` against `a4387`, went from 1,656 pairs to 1,660. Four more matches. I'd have put that in a table and moved on.

I lost 339 pairs and picked up 343.

Across all six, with the other settings at their 8.4.0 defaults, I went from 37,450 pairs to 37,345. I lost 3,478 and picked up 3,373. I have no answer key for any of those. The full Experimental preset gave me 37,383 pairs. Those other two algorithms do make a difference on the bigger files.

Counting each combination of files and switches once, I had 30 comparisons. Put code similarity just before address sequence and 16 of the 30 changed. Put it just after and all 30 reproduced the default pairs for those switches. Code similarity got credit for precisely zero pairs.

[Here's the benchmark script](/media/files/bindiff-zero-bench.py) and [the CSV with every run](/media/files/bindiff-zero-bench.csv). I used the stock 8.4.0 wheel for these. I ran the large comparisons and self-comparisons twice per configuration. Of 768 runs, 752 finished. All 16 failures were attempts to read that same broken self-diff export. The GCC self-comparison gave me 219 pairs every time. I had four jobs going at once, so I'd be wary of drawing conclusions from the wall times.

To see the actual groups, [read the trace](/media/files/bindiff-zero-trace.txt). To reproduce it, apply [this diagnostic patch](/media/files/bindiff-zero-trace.patch) to v8.4.0, rebuild the CLI and run [the trace script](/media/files/bindiff-zero-trace.py) from the checkout with the path to that executable. The handoff numbers belong to this particular run. The tests check the addresses.

[Download the four-run experiment](/media/files/bindiff-headless.py) and run it from the root of the checkout. The exports are already there. For my own builds I can pass two binaries or `.i64` files to the same function. That's where I need headless IDA Pro, a Python interpreter that can import `idapro` and the BinExport plugin. Each worker gets its own copy of the matching options. Whatever I was fiddling with in the dialog yesterday stays there.

## Seventeen matches. Zero difference.

I added a column to the dialog. Then I typed `matches:0 downstream:>0` into the search box.

<figure>
  <a href="/media/images/bindiff-downstream.png"><img src="/media/images/bindiff-downstream.png" width="1270" height="840" style="max-width: 100%; height: auto" alt="The Matching algorithms dialog in IDA filtered to six function steps with zero direct matches and positive downstream counts. Code similarity shows five downstream."></a>
  <figcaption>Six function matchers and one basic block matcher survived the filter. I'd been picking on one of them.</figcaption>
</figure>

On Mydoom, address sequence got five pairs while code similarity was on the call stack. All five show up under **Matches** for address sequence. They also show up under **Downstream** for code similarity. Only one function changed partners.

I went back to GCC vs. LCC. Seventeen downstream. I took the step out and compared the two lists of 105 pairs. Identical.

I wanted to try the handoff on its own. Having to turn on an AArch64 code comparison to get BinDiff to look at the callers of `GetProcessHeap` in a 32-bit x86 program seemed a little roundabout.

So I gave it its own row. In the new build, pick **Default**, search for `name:subgroup` and check **function: subgroup forwarding**. It goes just above address sequence. Move it above another step if you want to try that one on smaller groups instead.

Here's the same experiment with the `compare` function from earlier. I rebuilt the Python extension for this part. You can use the [8.5.1 wheel](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.5.1) to follow along. The 8.4.0 wheel doesn't have these controls.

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

I expected turning that off on x86 to give me the defaults. I even wrote a test that said so.

```text
Mydoom                                  Pairs    In the answer key
Default                                   245                  239
Add code similarity                       245                  240
Add code similarity, forwarding off       242                  236
Add just the forwarding step              245                  240
```

The test failed. I'd forgotten that code similarity can itself be on the receiving end of a handoff. Take it out and the previous algorithm can pass a group straight to address sequence. Leave it in and turn off forwarding and the group stops there. I lost three pairs that address sequence had found in the default run.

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

[Run the new comparison](/media/files/bindiff-forwarding.py) from the root of the checkout with the 8.5.1 wheel installed, or [download all 768 results](/media/files/bindiff-forwarding.csv). I used five workers. All 752 successful runs agreed with their repeats. The broken self-diff file is getting remarkably good at failing all 16 of its tests.

## What could possibly go wrong with one bad match?

Suppose BinDiff has paired up two basic blocks. Each makes two calls.

```text
Old build              New build
call parse_header      call sub_4100
call log_error         call sub_5800
```

I'd probably go look at `sub_4100` to see if it parses a header. [BinDiff goes ahead and pairs the targets in order](https://github.com/google/bindiff/blob/16dc8057d3b5d781c12f50981de8f10db354a203/match/call_graph.cc#L206-L235) if they're available. Then it matches basic blocks inside the functions it just paired and calls the very same routine again.

That last bit bothers me. Say `parse_header` is 300 instructions long and `sub_4100` is twelve. I'd like to have a brief discussion about those other 288 instructions before we start naming the children.

In [the fork](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/match/call_graph.cc#L213-L229) we skip that particular pairing if the shorter function has less than half the instructions of the longer one. We let it through if either count is unknown. It's a pretty cheap check. It's also of absolutely no use when both functions are one jump long.

## Back to that button

There's a particularly annoying consequence of clicking **Port name** on that pair. The next time I export the database there's a function called `_free` on each side. Guess which algorithm gets first crack at matching them?

[Name hash matching](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/bindiff.json).

> **Me**  Are you sure this is `_free`?<br>
> **BinDiff**  That's what you called it.

I've just supplied the evidence for my own guess.

That's why **Compare again** in [8.2.0](https://github.com/mahmoudimus/bindiff-ng/releases/tag/v8.2.0) lets me [keep the pairs I verified, made by hand or ported through](https://github.com/mahmoudimus/bindiff-ng/blob/v8.2.0/python/bindiff/rediff.py). They give the engine somewhere to start looking for their neighbors. It also carries the marks forward so I can see which pairs I've already had a hand in.

I started out wanting to know what I called a function last time. It turns out there's a fairly important follow-up question.

Did I figure that out, or did I copy it from somewhere?
