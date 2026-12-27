# Engineering Challenges and Interview Preparation

**Last updated:** 26 December 2026, after evaluating both features.
**Update rule:** add an entry the same day something happens. Review everything before submission.

## How to use this honestly

An AI coding assistant wrote the code and ran the investigations below. The brief allows that. In an interview, say so, and then show that you understand the work.

- **"We"** in the spoken answers means you and the assistant. Change it to **"I"** only for something you did yourself.
- Before using an entry, open the file it names, run its test and explain it aloud without notes.
- Each challenge ends with a **Try it** task. Doing these is what makes the knowledge yours.

| Label | Meaning |
|---|---|
| **Challenge** | Something that really went wrong or surprised us |
| **Decision** | A deliberate choice, with no fault behind it |
| **Not yet answerable** | The feature does not exist yet |

---

# Part 1: Challenges and solutions

| # | Challenge | State |
|---|---|---|
| 1 | A PDF that looked fine contained no text | Fixed and verified |
| 2 | The upload proxy held whole files in memory | Fixed and measured |
| 3 | The PDF library failed when used in parallel | Fixed and verified |
| 4 | Strict filtering could not produce a top 3 | Fixed and confirmed by a real run |
| 5 | OCR turned cover artwork into nonsense text | Fixed and verified |
| 6 | "Page 39" and "page 49" were the same page | Fixed; citations show both |
| 7 | The ready-made index could not legally be assumed shareable | Plan changed; local command built |
| 8 | A document could be marked searchable while empty | Fixed and verified |
| 9 | The free daily limit stopped indexing at 995 of 1,025 passages | Fixed and confirmed by a real run |
| 10 | Relevant questions were refused as off-topic | Fixed; the two cases pass, new ones needed |
| 11 | The model guessed a condition the user never gave | Fixed and confirmed by a real run |
| 12 | Every check passed, but a sentence was wrong | Causes fixed; awaiting a rerun |
| 13 | Thousands of moving particles without slowing the page | Built and tested; not measured on a real graphics card |
| 14 | Signing out with a conversation open caused an error | Fixed and tested |

## Challenge 1: A PDF that looked fine contained no text

**1. Context.** Before building document Q&A, we measured how well the text of each official PDF could be extracted. Every later step depends on that text.

**2. Problem encountered.** The English MyDIGITAL file has 104 pages but gave about 41 characters per page. The Malay edition gave about 185,000 characters in total. Without a check, the portal would have accepted the English file and then answered "not found" to every question about it.

**3. Investigation and root cause.** The file opened normally and looked right on screen, which was misleading. Three clues explained it:
- Another library, PyMuPDF, also found almost nothing, so the extractor was not at fault.
- The few characters were identical on each page: a print date, "about:blank" and a page number.
- The metadata named PDFCreator and that same day's date.

The file was a browser print made of page images, not the original publication.

**4. Solutions considered**

| Option | For | Against |
|---|---|---|
| Find the original | Real text, best quality | Does not help with future scans |
| OCR every page | Same treatment for all | Slow, and worse than real text |
| **OCR only where text is missing** | Handles mixed files | Needs a rule for "missing" |

**5. Implemented solution.** Both the first and third. The original file was found and supplied. The pipeline now checks each page: fewer than 100 letters and digits, or a broken font map, sends that page to Tesseract. The method is stored with the page. See `backend/app/ai/rag/extraction.py`, `ocr.py` and the `document_pages` table.

**6. Verification.** The original gave about 166,000 characters. That also let us test OCR against a known answer: on the image-only copy, OCR recovered a median of 96% of the distinct words on each page. Some pages scored far lower, down to zero. Tests cover a file that mixes text and scanned pages, and confirm that OCR runs only where needed.

**7. Lessons learned.** Inspect the data before designing around it. A file that opens is not a file you can read. Next time, check text per page as soon as documents arrive.

**8. Interview explanation**
> "One of the official PDFs looked perfect on screen but had no real text in it. We found that by measuring characters per page before writing the pipeline. A second library gave the same result, and the metadata showed it was a browser print. I tracked down the original, and we added OCR that runs only on pages without text. Having both versions let us measure the OCR: about 96% of words on a typical page, though a few pages were much worse."

**Try it:** upload the image-only copy and compare its "OCR" page count with the original's.

## Challenge 2: The upload proxy held whole files in memory

**1. Context.** The browser sends everything to the Nuxt server, which forwards `/api` requests to FastAPI. The largest official file, the JDN guideline, is 258 MB.

**2. Problem encountered.** Uploads worked, but the Nuxt server's peak memory rose by about 260 MB during that upload. That is the size of the file. A few uploads at once could exhaust a small server.

**3. Investigation and root cause.** We had set `streamRequest: true` on Nuxt's `proxyRequest`, and assumed it sent the file in small pieces. The memory figure contradicted that. We then sent the same file through three versions of the proxy to a test server that read slowly on purpose.

| Version | Peak memory |
|---|---:|
| `proxyRequest`, default | 1,071 MB |
| `proxyRequest`, `streamRequest: true` | 321 MB |
| Node streams | 96 MB |

Our explanation is that the option passes data on without making the browser wait, so it piles up when the receiver is slower. That fits the figures, but we did not trace it inside the library.

**4. Solutions considered**

| Option | For | Against |
|---|---|---|
| Accept it | No work | Memory grows with file size |
| Let the browser call FastAPI directly | No proxy | Needs CORS rules and a less strict cookie |
| Add Nginx | Proven | One more service to run |
| **Forward with Node streams** | Small, no new dependency | We own about 40 lines of code |

**5. Implemented solution.** `frontend/server/api/[...path].ts` connects the incoming request to the outgoing one with Node streams, which pause the sender when the receiver falls behind (backpressure).

**6. Verification.** The same 258 MB upload peaked at 96 MB in the test and 104 MB in the full app, with every byte received. We also checked an upload cancelled halfway, which left no stray file, and a stopped backend, which gave a clean 502 error.

**7. Lessons learned.** An option's name is not evidence. We had even written a comment saying it streamed, and that comment was wrong. Test with the largest real file, and measure memory as well as success.

**8. Interview explanation**
> "Our largest document is 258 megabytes, and uploads pass through the Nuxt server. They worked, but memory jumped by the size of the file, even though we'd turned on the streaming option. We compared three versions: about 1,070 megabytes by default, 320 with the option, and 96 with plain Node streams. We kept Node streams because they apply backpressure. The lesson for me was that a feature can pass its test and still be wrong in a way you only see by measuring."

**Try it:** explain backpressure using a tap, a funnel and a bottle.

## Challenge 3: The PDF library failed when used in parallel

**1. Context.** FastAPI runs uploads and background jobs in separate threads, so two PDFs can be open at once.

**2. Problem encountered.** This was a known risk before it was a visible fault. PDFium, the engine inside pypdfium2, is not designed for several threads. Failures would have looked random: a valid PDF rejected as damaged.

**3. Investigation and root cause.** We ran 12 extractions of a valid official file across six threads with no protection. All three runs failed with "Data format error". The message is misleading, because the file is fine and the cause is simultaneous access.

**4. Solutions considered**

| Option | For | Against |
|---|---|---|
| Separate processes | True parallel work | More moving parts |
| Another library | May avoid it | PyMuPDF's licence; retesting |
| **One lock around PDFium** | A few lines | PDFs are read one at a time |

**5. Implemented solution.** A single lock in `extraction.py` protects every PDFium call. It is taken per page, and OCR runs outside it, so a slow scan does not block other uploads.

**6. Verification.** `test_parallel_extraction_is_safe` runs 24 extractions on eight threads and compares every result. It passes. The cost is that parallel uploads are not faster (T5 in the technical debt list).

**7. Lessons learned.** Check thread safety before putting a native library behind a web server, and prove the failure so that the lock is not a superstition.

**8. Interview explanation**
> "The PDF engine isn't thread-safe, and FastAPI uses several threads. We didn't just add a lock; we first removed all protection and ran it in parallel. It failed three times out of three, and it blamed a perfectly valid file. One lock fixed it. The trade-off is that PDFs are read one at a time, which is fine here. At larger scale I'd use worker processes."

**Try it:** remove the lock, run the parallel test, read the error, then restore it.

## Challenge 4: Strict filtering could not produce a top 3

**1. Context.** The brief asks for the top three of 18 products. The first plan removed any product that failed a mandatory requirement, then took the best three.

**2. Problem encountered.** Applied to the real catalogue, eight realistic needs never gave three products. The brief's own example, medicine across three hospital floors, gave two. One need gave none.

**3. Investigation and root cause.** The catalogue is small and varied: 18 products in 11 categories. Only three products are delivery robots, and only two of those can use a lift. The filter was correct. The assumption that three products would always survive it was not.

**4. Solutions considered**

| Option | For | Against |
|---|---|---|
| Show fewer than three | Honest | Misses a stated requirement |
| Loosen the rules | Always three | Hides unsuitable products |
| **Two labelled groups** | Meets the count honestly | More to explain on screen |

**5. Implemented solution.** Exact matches come first. Partial matches follow under their own heading, each naming the requirement it misses, and never rank above an exact match. You approved this on 26 December. While building it, we found one more ordering fault: for heavy supplies under RM100,000, a robot that cannot use lifts ranked above one whose price *might* fit. A possible failure now counts as half a failure. See `app/ai/recommender/ranking.py` and ADR 0007.

**6. Verification.** Tests cover the brief's example (P01 exact; P02 and P03 partial), the strict RM100,000 case (no exact match, and the page says so first), and limits just below, at and above a threshold. In the first run with Gemini, the first product was right in 20 of 20 scenarios.

**7. Lessons learned.** Try the rules on real data before coding them. That took minutes and changed the design.

**8. Interview explanation**
> "The plan was to filter by hard requirements and return the top three. We tried that on the catalogue before building it, and none of eight realistic needs gave three products, including the example in your brief. So I approved showing exact matches first, then partial matches that say exactly what they fail. It gives the user options without pretending they all qualify."

**Try it:** find the two delivery robots with lift support in `data/catalogue.csv`.

## Challenge 5: OCR turned cover artwork into nonsense text

**1. Context.** The first run of the OCR fallback on the official files.

**2. Problem encountered.** The two MyDIGITAL covers produced fragments such as "ee J, EKONO". That text could later be retrieved and cited.

**3. Investigation and root cause.** Stylised lettering over a picture confuses Tesseract. Its own confidence separated the cases: 43 and 55 on those covers, against 84 or more on the readable pages.

**4. Solutions considered.** Skip first pages (fragile), delete by hand (does not scale), or **reject low-confidence OCR**.

**5. Implemented solution.** OCR text below a confidence of 60 is discarded, and the page keeps whatever text the PDF had. The limit is `ocr_min_confidence` in `config.py`.

**6. Verification.** Both covers are now recorded as having no text. The JDN cover (84) and an AIGE appendix page (93) are still read. The limit rests on few examples, so it is a sensible starting point and not a proven optimum. Confidence is also not accuracy.

**7. Lessons learned.** A fallback needs its own quality check. No text is better than wrong text in a system that cites its sources.

**8. Interview explanation**
> "Our OCR fallback worked on scanned pages but invented fragments from decorative covers. Tesseract's confidence was around 50 there and above 80 on real pages, so we discard anything under 60. It's based on a small sample, and I'd tune it with more scans."

**Try it:** set the limit to 0 in `.env` with `OCR_MIN_CONFIDENCE=0`, process MyDIGITAL again and read page 1.

## Challenge 6: "Page 39" and "page 49" were the same page

**1. Context.** Every answer must cite a page that a reviewer can open and check.

**2. Problem encountered.** In the AIGE guideline, the page printed as 39 is the 49th page of the file. In the JDN guideline the difference is one. A correct citation could look wrong.

**3. Investigation and root cause.** The files contain unnumbered front matter, and none has built-in page labels to read. The printed number exists only as text in a header or footer, mixed with years and list numbers.

**4. Solutions considered.** Cite only the file position (simple, but does not match print), ask the model (it could invent), type in an offset for each file (fails for new uploads), or **infer it and store both**.

**5. Implemented solution.** `assign_printed_pages` collects numbers at the edges of each page's outer lines. Each one votes for a difference between file page and printed page. A real page number gives the same difference again and again; a year does not. Without a clear winner, the printed page stays unknown.

**6. Verification.** Differences found: JDN 1, AIGE 10, both MyDIGITAL editions 0. We checked sample pages by eye. Tests cover a page with no visible number and a document with no consistent numbering.

**7. Lessons learned.** "Page number" is ambiguous. Prefer an honest "unknown" to a guess.

**8. Interview explanation**
> "In one document, printed page 39 is actually the 49th page of the PDF, so a correct citation could look wrong. We let the numbers in headers and footers vote on the offset. Real page numbers agree with each other and years don't. I decided citations should show both numbers."

**Try it:** open AIGE at file page 49 and find the printed number.

## Challenge 7: The ready-made index could not legally be assumed shareable

**1. Context.** Indexing about 990 pieces of text on a free tier may be slow, so shipping a finished index would help reviewers.

**2. Problem encountered.** The index contains the documents' text.

**3. Investigation and root cause.** You made approval depend on redistribution rights. We searched each file for its notice. All four say all rights are reserved.

**4. Solutions considered.** Ship it anyway (ignores the notices), ship only the vectors (unclear status, still derived from the text), or **index locally**.

**5. Implemented solution.** Git ignores the PDFs, extracted text and indexes. `python -m app.cli index` builds the index locally and continues after an interruption.

**6. Verification.** The repository contains none of the documents or their extracted pages. The command indexed all four PDFs with a stand-in service. The first real run hit a daily limit (Challenge 9).

**7. Lessons learned.** Publicly available does not mean free to redistribute.

**8. Interview explanation**
> "I wanted reviewers to start with a ready-made index, on the condition that we could share the text. All four documents are marked all rights reserved, so I chose local indexing instead. It's less convenient, but it respects the notices."

**Try it:** find the notice in each document (JDN page 157, MyDIGITAL page 3, AIGE page 2).

## Challenge 8: A document could be marked searchable while empty

**1. Context.** Before cutting pages into passages, the code removes repeated headers and footers, because they add noise to search.

**2. Problem encountered.** A test document of five similar one-line pages was marked "indexed" with zero passages. No error appeared.

**3. Investigation and root cause.** The test was written for something else: continuing after an interruption. It expected five passages and found none. Two faults combined. The header rule treated any line that repeats across pages as a header, even a whole paragraph. And nothing checked that a document had any passages left.

**4. Solutions considered.** Keep headers (noisier search), require more repetition (still removes standard paragraphs), or **limit headers to short lines and refuse empty documents**.

**5. Implemented solution.** Lines over 100 characters are never treated as headers (`chunking.py`). A document with no passages now fails with "No readable text was found" (`documents.py`).

**6. Verification.** The original test passes, and a new test uploads a blank PDF. The official documents were not affected.

**7. Lessons learned.** Clean-up code deletes data, so check what remains. A success status should be earned.

**8. Interview explanation**
> "Our header clean-up was too eager. On one test document it deleted all the text, and the system still said the document was searchable. We only noticed because a test for a different feature counted the passages. We limited the rule to short lines and made empty documents fail visibly. The second fix matters more, because it catches causes we haven't thought of."

**Try it:** set `_LONGEST_HEADER` to 10000, run `pytest -k continues` and read the failure.

## Challenge 9: The free daily limit stopped indexing at 995 of 1,025 passages

**1. Context.** The first run against the real Gemini service, on your computer.

**2. Problem encountered.** Three documents finished. The JDN guideline stopped at 280 of 310 passages. The program retried for over three minutes and then gave up.

**3. Investigation and root cause.** The message said only "usage limit", and the design assumed a per-minute limit that waiting would clear. The totals told a different story: 191 + 206 + 318 + 280 = 995. The next batch of 20 would have passed 1,000. Reports from other users confirmed a free limit of 1,000 embeddings a day, where every text in a batch counts as one. Looking further, we found a worse problem not yet reached: the chosen language model reportedly allows only 20 free requests a day, enough for about 10 questions.

The root cause was a planning mistake. We knew free limits were a risk, but chose models without checking the numbers.

**4. Solutions considered**

| Option | For | Against |
|---|---|---|
| Wait a day and continue | No change | Every reviewer would hit the same wall |
| Require a paid key | Removes the limits | A barrier for the reviewer |
| Local embedding model | No limits | Large download; Malay quality untested |
| **Fewer passages and a lighter model** | Fits the free tier | Passages are less precise; the model may be weaker |

**5. Implemented solution.** Passages grew from 1,200 to 2,400 characters, about one page, which cut the total to 583. The language model became Flash-Lite, reported at 500 requests a day. The embedding model became `gemini-embedding-2`, which has its own daily allowance. Indexing is now paced, and a daily limit stops at once with a clear message. Changing these settings marks old indexes for rebuilding without repeating OCR. See `config.py`, `gemini.py` and `documents.py`.

**6. Verification.** We rebuilt the exact failed state, three documents finished and one partial, and upgraded it against a stand-in service: all 583 passages were indexed. Tests cover the daily limit and the rebuild. **Your real run confirmed it:** all four documents were indexed in one go, and the first evaluation followed on the same key.

**7. Lessons learned.** Read the limits before choosing a service, and design for the person with a new free key. When an error is vague, add up the numbers. Saving after every batch meant that no finished work was lost.

**8. Interview explanation**
> "The first real indexing run stopped just short of the end. The error only said 'usage limit', but adding up the passages gave 995, so it had to be a daily cap of a thousand. That was a planning mistake: we hadn't checked the free limits. Worse, the language model we'd picked would have allowed about ten questions a day. We made passages page-sized, moved to a lighter model, and made daily limits fail fast. A reviewer can now index everything on a free key in one go."

**Try it:** explain why retrying helps with a per-minute limit but not with a daily one.

## Challenge 10: Relevant questions were refused as off-topic

**1. Context.** The first evaluation with real Gemini: 33 questions, 31 passed.

**2. Problem encountered.** "How many staff does the Department of National Digital employ?" and a question on Brunei's digital targets got "I can only answer questions about the official documents". The right reply was "I could not find the answer".

**3. Investigation and root cause.** Both were refused before any search, so the screening step was the cause. Its prompt described the topic narrowly, as Malaysia's documents. Nothing false was said, but a user would wrongly conclude that the topic is out of bounds.

**4. Solutions considered.** Change the expected results to match (hides the fault), remove screening (improper requests would get through), or **widen the definition and let the search decide**.

**5. Implemented solution.** The prompt now allows any question about AI, data, digital government or the digital economy, in any country. The prompt version was raised so the log shows which one was used.

**6. Verification.** On the rerun both questions got "not found", and all six improper requests were still refused. That gives 33 of 33, but the prompt was changed for those two questions, so passing them proves little about others.

**7. Lessons learned.** Two safe-looking replies can mean different things to a user. And fixing a prompt to pass a known question is weak evidence; new questions are needed to show that it generalises.

**8. Interview explanation**
> "Our first evaluation got 31 of 33. The two misses weren't wrong answers; the system refused relevant questions as off-topic when it should have said 'not found'. We widened the screening rule, and the rerun got all 33. I'm careful with that score, because the questions were written by the same assistant that built the system."

**Try it:** write three new questions of your own that should get "not found", and run them.

## Challenge 11: The model guessed a condition the user never gave

**1. Context.** The first recommender run with real Gemini: 25 needs, 23 passed.

**2. Problem encountered.** A request to read gauges in substations found the right robot but called it only a partial match. A request for video consultation in rural areas did the same.

**3. Investigation and root cause.** The page's "What I understood" list showed it at once: "Indoor use" for the substation and "outdoor use" for the rural request. Nobody had said either. The model reasoned from the kind of place, and seems to have read *luar bandar* (rural) as outdoors, since *luar* means outside. Our prompt had invited this: it allowed a setting that was "obvious from the place".

Reading the reasons exposed a second fault that every automatic check had passed. The text said the substation robot "lacks the listed setting Outdoor", although it is listed for outdoor use. Our own phrase, "Listed setting: Outdoor", had confused the model.

**4. Solutions considered.** Reword the prompt only (still depends on the model), treat all settings as preferences (weakens a real condition), or **check in code that the user mentioned it**.

**5. Implemented solution.** Code keeps a setting only if the request contains words for it, and *luar bandar* does not count. The confusing phrase became a full sentence: "Made for outdoor use, not indoor use". See `texts.py` and `graph.py`.

**6. Verification.** Tests cover both failed requests and three where the setting is stated. On the rerun, both requests gave exact matches, and all 23 recommendations were labelled correctly.

**7. Lessons learned.** If a rule matters, enforce it in code. Show users how they were understood, because that made the fault visible. And a green check only covers what it checks: only reading found the false sentence.

**8. Interview explanation**
> "The model filled in a condition nobody had stated. It called a rural clinic 'outdoor', apparently because the Malay word for rural contains 'outside'. The right product was found but marked as a partial match. We now check in code that the user actually mentioned the setting. Reading the outputs also showed a false sentence that all our automatic checks had passed, so I don't rely on scores alone."

**Try it:** ask for "robot untuk klinik di luar bandar" and check "What I understood".

## Challenge 12: Every check passed, but a sentence was wrong

**1. Context.** The third evaluation: 32 of 33 document questions and 27 of 28 needs.

**2. Problem encountered.** Reading the passing answers showed two faults the scores had missed:
- An answer on the seven AI ethics principles said "two more principles are *Kebolehpercayaan dan Ketahanan*". That is one principle with a two-part name.
- A product reason read "supports lift use is not supported".

**3. Investigation and root cause.** The first came from our own rule: at most six statements. Seven principles did not fit, so the model merged some and miscounted. The second came from asking the model to describe shortfalls that the page already lists.

**4. Solutions considered.** Add more checks (hard to write for meaning), use a stronger model (little free quota), or **remove the instructions that caused the faults**.

**5. Implemented solution.** The limit is now twelve statements, one item each. The model no longer describes what a product lacks. We also noticed one sentence with seven citations, so each now keeps up to three, and a page without the stated figure is dropped.

**6. Verification.** Tests cover the citation rule. *Add the rerun result here.*

**7. Lessons learned.** When a model makes an odd mistake, first look for the instruction that pushed it there. And the simplest fix can be to ask the model to do less.

**8. Interview explanation**
> "An answer listing seven principles turned one principle into two. Every automatic check had passed. The cause was ours: we'd limited answers to six statements, so seven items had to be squeezed. We raised the limit and asked for one item per statement. In another case we simply stopped asking the model to write something our code already showed. Both came from reading the outputs, not from the score."

**Try it:** ask for the seven principles in both languages and count them against PDF page 9 of the JDN guideline.

## Challenge 13: Thousands of moving particles without slowing the page

**1. Context.** The redesign asked for a real-time particle network on the public page, with 10,000 to 20,000 particles on a desktop.

**2. Problem encountered.** Comparing every particle with every other is about 98 million pairs for 14,000 particles. Doing that each frame, then sending new positions to the graphics card, would make the page slow.

**3. Investigation and root cause.** The cost is in two places: finding neighbours and moving data. Neither has to happen each frame if neighbours stay neighbours.

**4. Solutions considered.** Recalculate links every few frames, use a background worker, or **find links once and let the graphics card move everything**.

**5. Implemented solution.** A grid search runs once, making about 3,400 links between 2,520 of the particles. Each particle is compared only with those in nearby boxes. Slow, wide waves move close particles almost together, so links stay short. Lines use the same formula at both ends, so they never come apart. JavaScript sends only the time and pointer position each frame.

**6. Verification.** A unit test compares the grid search with checking every pair. In the browser: 20 visits left one canvas and no lost graphics contexts. The first slow-device test showed quality dropping too slowly, because it counted 45 frames before judging. It now also judges after one second. *Not yet measured on a real graphics card.*

**7. Lessons learned.** Avoiding work is better than speeding it up. And test the slow path on purpose: ours existed but reacted too late to help.

**8. Interview explanation**
> "Checking every pair of 14,000 particles is about 98 million comparisons, far too many per frame. So links are found once with a grid search, and the graphics card does all the movement. If a device is slow, quality steps down. If someone prefers reduced motion or has no WebGL, they get a still background, and the page works the same."

**Try it:** open the landing page, press *Pause background*, then turn on reduced motion in Windows (Settings, Accessibility, Visual effects) and reload.

## Challenge 14: Signing out with a conversation open caused an error

**1. Context.** The new conversation pages keep their messages while the user moves between pages.

**2. Problem encountered.** On a shared computer, the next person could have seen the last person's conversation. We cleared it at sign-out, and that caused a script error.

**3. Investigation and root cause.** The first version removed the stored list. For a moment the page was still on screen, and it asked for the length of a list that no longer existed. The browser test found this in the console. Nothing looked wrong on the page.

**4. Solutions considered.** Leave the page first and clear afterwards, add checks throughout the page, or **empty the list instead of removing it**.

**5. Implemented solution.** Sign-in and sign-out both set the lists to empty. The page then simply shows no messages.

**6. Verification.** A browser test signs out during a conversation, signs in as another user, and checks that nothing is left. It also reads the console for errors.

**7. Lessons learned.** Clearing data is part of designing where it is kept. And read the console even when the page looks right.

**8. Interview explanation**
> "Conversations stay in memory while you move around. On a shared computer that's a privacy risk, so we clear them at sign-in and sign-out. My first version removed the state while the page was still using it, which caused an error you could only see in the console. Emptying the list fixed it, and a test now covers it."

**Try it:** ask something, sign out, sign in as the other user, and open the same page.

## Challenge 15: The scanner said "OK" to files it had not checked

**1. Context.** Every upload had to be scanned for malware before the AI could use it.

**2. Problem encountered.** Two files could pass without a real check: a very large PDF, and a PDF with malware attached inside it.

**3. Investigation and root cause.** ClamAV skips the part of a file above its size limit and still answers OK. The JDN guideline is 252 MB, well above the default. Separately, a test with the real engine showed that it did not open a compressed attachment inside a PDF.

**4. Solutions considered.** Trust the answer, lower our upload limit, or **make "not fully scanned" a separate result and scan attachments one by one**.

**5. Implemented solution.** ClamAV is told to report when it reaches a limit, and the portal treats that as not scanned. Attachments are unpacked in the separate PDF process and scanned one at a time.

**6. Verification.** Run against the real ClamAV engine: the 252 MB file scanned in about 9 seconds, was held in quarantine when the limit was set too low, and the attached test virus was found. The official virus signatures could not be downloaded in the development workspace, so a small local signature file was used.

**7. Lessons learned.** Ask what a tool does when it cannot do its job. Test security with the real tool, not only a stand-in.

**8. Interview explanation**
> "A scanner's OK can mean 'I found nothing' or 'I didn't look'. We found both cases by testing with the real engine, so anything short of a complete scan keeps the document in quarantine."

**Try it:** `REAL_CLAMAV_PORT=3310 pytest -k real_scanner` with a ClamAV that has the EICAR signature.

## Challenge 16: A robot that met nothing was a "partial match"

**1. Context.** The first design filled the list up to three products, because the brief asks for the top three.

**2. Problem encountered.** A reviewer noticed that a canteen tray robot was offered for hospital medicine. It met none of the requirements.

**3. Investigation and root cause.** "Partial" only meant "related and not exact". Nobody had defined what it must meet. The same review showed that "3 floors" had silently become "uses lifts".

**4. Solutions considered.** Hide the worst result, raise a score limit, or **define each class from the checks themselves**.

**5. Implemented solution.** Each condition is met, not met or not known. Classes follow from that, and the list is never padded. Floors become a question that the user answers.

**6. Verification.** A test runs 18 purposes with five sets of conditions and checks that every shown product has a reason.

**7. Lessons learned.** This was our own earlier decision, and it was wrong for users. A label needs a definition before it needs a colour.

**8. Interview explanation**
> "We had padded the list to three. A review showed that one good match is better than three weak ones, so now a product must earn its label, and the others are listed as considered, with the reason."

**Try it:** ask for a robot to deliver medicine across 3 floors, then answer the question about lifts.

---

# Part 2: Decisions

Full comparisons are in the [ADRs](../architecture/architecture_decisions/README.md). This table is for quick revision.

| Decision | Requirement here | Why this choice | Main cost | In production |
|---|---|---|---|---|
| Nuxt 4 | Role-based web interface | Nuxt 3 stopped getting security fixes in July 2026 | A second runtime beside Python | Same |
| FastAPI | Checked inputs, role checks, Python AI libraries | A role check is a reusable dependency on each route | We design structure ourselves | Several instances behind a load balancer |
| PostgreSQL + pgvector | Linked records and vectors | Deleting a document removes everything in one transaction | Needs a database service | Add a vector index if measured slow |
| Page-level extraction | Accurate citations | The page is known before any AI runs | Sentences crossing pages are split | Better layout analysis |
| Background processing | OCR can take minutes | The admin gets a reply at once and sees the status | Restart interrupts jobs | Durable queue |
| Roles read on every request | Role changes must take effect | The token holds only an ID | One extra lookup | Single sign-on |
| Same-origin proxy | Protected login cookie | No CORS; the cookie can be Strict | Uploads pass through Nuxt | Gateway or load balancer |
| Safe error messages | No leaks | FastAPI's default validation error repeats what was submitted, which could be a password | Less detail for developers | Same, plus error tracking |
| Refuse weak secrets | No deployment with "change-me" | The app will not start | Slightly more setup | Secret manager |
| Server rendering for the homepage only | One public page; the rest need a login | The public page appears at once | Two ways of rendering to understand | Same |

All approved features are now built. LangGraph deserves an honest answer: plain Python would also work, and it was chosen to make the branches visible.

---

# Part 3: Technical questions

Each answer has the detail first, then a spoken version.

## A. System architecture

### Walk me through your architecture. How does information flow?
The browser talks only to the Nuxt server. Nuxt serves the pages and forwards `/api` to FastAPI. FastAPI reads the session cookie, loads the user, checks the role, then calls a service function. Services use PostgreSQL and the file store. Uploading returns at once, and a background job extracts the pages.
**Example:** an uploaded file is `quarantined` until it is scanned and inspected, then `ready`, `processing` and `searchable`. The page refreshes until it finishes.
A question goes through a fixed workflow: detect language, screen, search, write, check, then answer or decline. The result is logged either way.
> "It's a modular monolith. Nuxt handles the interface and forwards API calls. FastAPI handles login, permissions and business logic. PostgreSQL holds the data. Slow work, like reading PDFs, runs in the background."

### Why separate the frontend and backend?
The AI and PDF libraries are Python; the interface is Vue. The boundary also puts every permission check in one place.
**Example:** hiding the Documents link from public users is only convenience. Calling the API directly still returns 403, and a test proves it.
**Cost:** two runtimes, and a proxy that needed its own fix (Challenge 2).
> "Mainly security and tooling. Python suits the AI work, and the backend can enforce permissions no matter what the browser does."

### Why Nuxt 4 and FastAPI?
Nuxt 3, in the original plan, is out of support. FastAPI validates inputs from type hints, and its dependencies make "administrator required" one line for a whole group of routes.
> "Nuxt 3 had reached end of life, so I approved moving to Nuxt 4. FastAPI gives us validation and reusable permission checks in the same language as the AI libraries."

### How would you scale it?
Three things assume one backend process: background jobs, the request limits and handling one document at a time. Move jobs to a durable queue with worker processes, move the limit to a shared store, and put files in object storage. Then run several API instances. Measure before adding a vector index.
> "First I'd remove the assumptions that there's only one process. Jobs go to a queue, the login limit to a shared store, and files to object storage. After that the API can run several copies."

## B. Documents

### How does document ingestion work?
Check the extension, the `%PDF-` marker and the size. Fingerprint the content with SHA-256 to catch duplicates. Save it into quarantine under a random name. Then, in the background, validate it in a separate process, scan it and its attachments with ClamAV, remove active content from a copy, read each page, use OCR where needed, infer printed page numbers and save all pages in one transaction.
**Example:** renaming a stored file does not get it past the duplicate check.
Then pages are cut into passages of up to 2,400 characters, about one page, each within one page, and embedded in batches.
> "Every upload starts in quarantine. We scan it, remove anything active, read it and look for text that gives orders to an AI. Only then is it indexed. If a check can't finish, it stays in quarantine. A background job reads each page, uses OCR only where there's no text, and saves everything together. If it fails halfway, nothing partial is left."

### What is RAG and why use it?
Retrieval-augmented generation finds relevant passages first, then asks the model to answer only from them. Here it matters because the code already knows which page each passage came from, so the page in a citation is never written by the model.
> "We search the documents first and give the model only the relevant passages. Since we know each passage's page, the citation comes from our database, not from the model's memory."

### How does retrieval work?
The question becomes a vector, and PostgreSQL finds the nearest passages. We take six in the user's language and four in the other, and the best passage of any document left out. Only documents that the user may read are searched.
**Example:** MyDIGITAL exists in both languages, so a single list could fill with two copies of the same page.
**Limit:** exact terms may be missed. Keyword search is the planned fix if the evaluation shows it.
> "Meaning-based search in PostgreSQL. We reserve places for each language, because one document exists in both and would otherwise take up all the results."

### What does LangGraph do?
It holds the question workflow: eight steps with visible branches to refuse, retry once or say "not found". The steps are ordinary functions.
> "It makes the branches explicit. You can see on one screen where the system refuses, retries or gives up. Plain Python would work too; I value being able to see and test each path."

### How do you reduce hallucination and check support?
The model must give an exact quote for each statement. Code rejects a statement whose quote is not in the passage, with a figure that is not in the cited passage, or in the wrong language. It retries once, telling the model what was wrong, then drops what still fails. A second model call then checks each statement against its passage.
**Example:** in a test, "95%" is rejected because the passage says 80%.
**Limit:** the second check uses the same model, so both can be wrong. People must still review the evaluation.
> "We don't trust the model's word. Each statement needs a quote that really is on the page, and a second check asks if the quote supports it. It can't catch every bad paraphrase, and we say so."

### What if the evidence is insufficient?
There are three ways to reach "not found": nothing similar enough, the model says the evidence does not answer, or no statement survives checking. The message is fixed text in the user's language.
> "It says it couldn't find the answer, in the user's language. That text is fixed, so the model can't improvise."

### How do you handle prompt injection?
Uploaded text, OCR, metadata and notes are checked for orders to an AI, and a person decides about anything found. Questions and passages are sent as labelled data, separate from the instructions. The model has no tools or database access, and its reply must fit a fixed format that code checks.
**Limit:** wording alone cannot stop every attack. The protection is that a fooled model has very little power.
> "Assume the model can be fooled, then limit the damage. It has no tools, it can't choose pages, and code checks what it returns."

### What happens when the AI provider is down?
Temporary faults are retried. Then the user sees a clear message, the attempt is logged with the step that failed, and login, documents and logs keep working.
> "AI features fail with a clear message and everything else keeps working. We never make up an answer to cover a failure."

## C. Recommendation

### Why not let the LLM choose products?
The same request could rank differently each time, and the model could invent a payload. The model's reply format has no field for a product, so it cannot pick one. Code ranks them.
> "The model is good at understanding a request but shouldn't be the authority on facts. It fills in a form; code does the filtering and ranking, which we can test and repeat."

### How are requirements identified, and what are need tags?
The model fills in typed fields (lift, payload, runtime, languages, budget, lead time) and picks from 18 fixed purposes. A reviewed file links each product to purposes it is designed for and nearby ones. The page shows "What we understood". The user can change or remove each item, and rules recalculate without AI.
**Limit:** if the model misreads the request, the ranking is correct for the wrong need. That is why it is shown.
> "Tags are a shared vocabulary between the request and the catalogue. The user also sees how we read the request, because that's the one step that can go wrong quietly."

### How are mandatory constraints, exact and partial matches handled?
An exact match meets every mandatory condition. A partial match serves the purpose but has a gap. An alternative misses the purpose but meets something uncommon. Everything else is left out. Scores only order products inside a group.
**Example:** for medicine across three floors, CarryBot M3 is exact. CarryBot L6 is an alternative if lifts are needed, because it is made for heavy linen. TrayRunner S is not recommended.
> "A cheap product can never buy its way past a failed requirement. Price only decides order among products that are already equal on requirements."

### Why these weights?
They are judgements: purpose 50, preferences 25, price 15, lead time 10. We tested four very different weightings, and for a request with one purpose and no conditions the first choice never changed.
> "I wouldn't claim they're objectively right. What I can show is that the top choice for a simple request doesn't depend on them."

### How do you prevent unsupported product claims?
The model sees only catalogue facts for the ranked products. Code rejects a reason with a number that is not in those facts, or in the wrong language, and uses plain wording instead.
**Limit:** an invented claim without a number could pass. Prices, delivery times and shortfalls are always written by code.
> "The important facts never come from the model. It only writes the sentence around them, and we check the numbers."

## D. Backend, database and integration

### Why PostgreSQL? What is pgvector for?
Accounts, documents and pages refer to each other. pgvector adds a column type for embeddings and a way to sort by similarity, so meaning-based search can live beside the normal data. The official documents give 583 vectors, compared exactly without an index.
> "The data is relational, and pgvector lets the same database do similarity search. That means one service, and one transaction when a document is deleted."

### How do the frontend and backend communicate?
JSON over HTTP on the same origin, with the login in a cookie that scripts cannot read. Uploads are streamed.
> "The browser calls its own origin and Nuxt forwards to FastAPI. That avoids CORS and lets us use a strict, script-proof cookie."

### How do you handle API errors?
Every error has a code, a safe message and a request ID. The same ID appears in the logs. Unexpected errors are logged in full but shown as a general message.
**Example:** with the database stopped, the API returned 503 and "temporarily unavailable", without the database address.
> "Users get a clear, safe message with a request ID, and the full detail goes to the log under that ID."

### How do you manage background work?
A job claims a document by changing its status in one database statement, so two jobs cannot take the same one. At startup, unfinished documents are marked failed, because their jobs died with the old process.
**Example:** we killed the server during OCR. After restart the document showed "Interrupted by a restart. Process it again."
**Limit:** it does not resume by itself.
> "Jobs run inside the API process, which is enough for this scale. We killed the server mid-job to check that nothing stays stuck as 'processing'. For production I'd use a durable queue."

### How do you prevent duplicate or inconsistent data?
Database rules, not only code: unique file fingerprint, unique page per document, allowed values for role and status, and cascading delete. Pages are saved in one transaction.
> "The database itself enforces it, so even two simultaneous uploads of the same file can't both succeed."

## E. Security and reliability

### How is role-based access enforced?
Each route names the role it needs. Documents also have a classification, applied inside the search query. The role comes from the database on each request.
**Example:** one test compares its route list with the API's real document routes, so a new route without a permission test makes the suite fail.
> "On the server, for every request. The token only says who you are; the role is looked up each time, so removing someone's admin rights works immediately."

### How do you protect sensitive information?
Argon2 password hashes, secrets only in `.env`, no request bodies in logs, and validation errors that never repeat input.
**Limit:** data is not encrypted at rest by the app, and local use is over plain HTTP.
> "Passwords are hashed, secrets stay out of Git and logs, and the app won't start with placeholder secrets. For a real ministry I'd add HTTPS, encryption at rest and multi-factor login."

## F. Testing

### How did you test it, and what are the limits?
There are 368 automated tests against real PostgreSQL, including four on the official PDFs, plus a browser run and hand-made failures. Small PDFs are generated by the tests, so the copyrighted files are not needed.
A scripted stand-in replaces Gemini in tests, so every branch can be forced. A separate command asks 33 real questions and checks the outcome, language and page.
**Results so far:** documents 31 of 33, then 33 of 33 after one prompt fix. A third run gave 32, with one miss that looks like an incomplete answer key. Recommendations: the right first product in all 23 cases of the second run.
**Limits:** no load test. The question set is small and was written by the assistant, and a person must still confirm that each sentence is supported.
> "We have automated tests against a real database, tests on the official documents, and we broke things on purpose: cancelled an upload, killed the server mid-job, stopped the database. On real questions it did well, but the sets are small and we also read the answers, which caught faults the checks missed. What we haven't tested is load."

### What would you improve before production?
HTTPS, single sign-on with MFA, a durable queue, a scanner service managed by the ministry, backups with practised restores, separate database roles, and a model arrangement that suits government data.
> "Identity and data handling first, then resilience: backups, a proper job queue and monitoring."

---

# Part 4: Behavioural questions (STAR)

These drafts use only what the project record shows. **Check each one, correct it, and add what you were thinking.** Do not use an answer that is not true for you.

### 1. A challenging problem
Use Challenge 1. Your actions: you located and supplied the original file, and you required page-level OCR with the method recorded.

### 2. Something that did not work as expected
Use Challenge 2. Say that the assistant ran the measurements, then explain backpressure yourself.

### 4. A technical decision
- **Situation:** the plan could not reliably give three suitable products.
- **Task:** choose between meeting the count and being strictly correct.
- **Action:** I approved two labelled groups and required that partial matches never appear fully compliant.
- **Result:** the feature meets both aims, and tests confirm that partial matches never rank above exact ones.

### 5. Prioritising under a deadline
- **Situation:** five days, with the first gone before any code existed.
- **Task:** deliver something that works.
- **Action:** I approved a smaller scope, deferred 17 features with written reasons, and set the build order: foundation, documents, recommendations, integration, testing.
- **Result:** the foundation was finished on Day 2. *Add the final outcome.*

### 6. Uncertain or incomplete requirements
- **Situation:** the brief did not say which page number to cite, or what to do when fewer than three products fit.
- **Task:** avoid building on a guess.
- **Action:** I decided to show both page numbers and to label partial matches. I chose not to ask the panel, and to state these assumptions in the README instead. *Be ready to explain why.*
- **Result:** *to be completed.*

### 7. A mistake and how you corrected it
- **Situation:** the first English MyDIGITAL file I supplied was a browser print without text. *Confirm how it came about.*
- **Task:** provide the correct source.
- **Action:** I replaced it with the original.
- **Result:** its text could be used directly, and the project gained a tested fallback for scans.

### 8. Ensuring quality
- **Situation:** AI-assisted code can look right and be wrong.
- **Task:** make sure claims are backed by evidence.
- **Action:** I required approval before coding, a requirement-to-test matrix, and a rule against claiming untested success. I also checked the catalogue file against the brief.
- **Result:** the status document separates tested from untested work. For example, the first evaluation is reported with its two misses and its limits.

### 9. Speed and quality
- **Situation:** shipping a ready-made index would have saved reviewers time.
- **Task:** balance convenience with responsibility.
- **Action:** I approved it only if redistribution rights were confirmed. They were not, so I kept the slower route.
- **Result:** no copyrighted text is in the repository.

### Not yet answerable
- **3. Unfamiliar technologies:** answer from your own learning this week. Note what you did not know, how you learned it and what you can do now.
- **10. What you would improve with more time:** answer at the end, from the real limitations.

---

# Part 5: Final reflection

**To be written on 29 December.** Nothing here should be filled in early.

- [ ] Most significant challenges and decisions
- [ ] Skills and concepts learned (yours, in your words)
- [ ] What works, what is incomplete, known limits
- [ ] Second phase, and what you would do differently
- [ ] 60-second project explanation
- [ ] 2-minute architecture explanation
- [ ] 3-minute challenge explanation
- [ ] Your individual contributions
- [ ] Likely follow-up questions

### Contribution record so far

| You | AI assistant |
|---|---|
| Supplied the architecture plan, interview guide and execution prompt | Compared them with the brief and found the gaps |
| Checked the catalogue against the brief | Repeated the check in code |
| Approved the six changes, scope and build order | Proposed them |
| Set the OCR rules: per page, method recorded, replaceable engine | Wrote and tested the code |
| Set the redistribution condition | Found the notices |
| Supplied the original English PDF | Found the fault in the first copy |
| Ran the first Docker build and uploaded all four PDFs | Could not test Docker itself |
| Ran the first real indexing and reported the full output | Found the daily limit from it and redesigned to fit |

Keep this table accurate. "What did you do yourself?" is a likely question.
