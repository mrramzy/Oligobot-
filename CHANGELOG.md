## 10.5 — Experimental morphology atlas comparison

- I generated a private review catalog of 216 atlas caption records on the laptop. 190 had a corresponding image. None were automatically promoted to reviewed evidence.
- I added structured clinical image observations and an opt-in comparison image for reviewed peripheral-blood specimens. The experimental manifest and image path must be configured explicitly. No model training or EADL update was performed.
- I added a three-arm evaluation and verified 102 automated tests plus an isolated shared RAG payload check. Clinical accuracy and provider-side multi-image quality still require evaluation. Disable the experimental paths to omit visual examples, or revert the commit to restore the original extraction prompt.

## 10.5 — Abnormal morphology audit queued

- I recorded the next visual RAG task in the main checklist. I will compare caption retrieval with visual and textual evidence on independently reviewed normal, reactive, abnormal and leukemia-suspicious morphology.
- This update records scope and acceptance criteria. Revert the documentation commit to remove the checklist entry.

## 10.5 — Telegram experience corrections

- I removed new chat EADL and feedback controls. Old EADL callbacks now direct users to the dashboard. Telegram client reactions remain available under the chat settings.
- I kept a private reply attached to the user's message and included the selected quote in context. I added direct local clock answers, warmer greetings, and a custom occupation option that does not assume medical training.
- I made draft publishing coalesce at a steady cadence. PTB 22.5 can call the native draft endpoint through its public API dispatcher. The editable-message fallback remains available.
- I refreshed the Persian slash menu from UTF-8 source at startup and verified 99 automated checks. Actual client rendering requires a Telegram chat test. Revert this commit and restart to restore the previous controls.

## 10.5 — Telegram menus and EADL dashboard

- I moved account and support navigation into the slash menu and kept three buttons on the reply keyboard.
- I registered shutdown and the version check in each configured administrator's private command menu. Shutdown still requires a separate confirmation.
- I removed the EADL entry from the ordinary chat menu and directed administrators to the existing dashboard review section. I kept the old reviewer entry working for authorized experts until web reviewer access is ready.
- The menu scope is covered by automated tests. Revert this commit and rerun menu registration to restore the previous keyboard. Telegram command menus are server-side settings.

## 10.5 — Tiered chat memory and reply feedback

- I added a local window of six recent messages for free accounts and fourteen for paid accounts and administrators. The respective 2,400 and 7,000 character budgets are input heuristics. I removed model summarization from the short-term memory path and limited background topic extraction to expanded plans.
- I included quoted text from the same private chat as request context. I added two answer feedback buttons with per-user session recording.
- The local automated checks cover history bounds, private reply ownership and Telegram delivery. Revert this change to restore the previous conversation handling. Session feedback and history in the Redis fallback are lost on restart.

## 10.5 — Telegram conversation, clock and menu

- I use native drafts in private chats when the Telegram client library and API support them. My fallback keeps the preview editable and avoids showing partial one-word replies.
- I added a saved time-zone preference, the local date and time in the response context, and instructions to assess urgency from clinical findings and onset.
- I paired the frequently used buttons and added submission instructions and the local clock to the Telegram menu. I also adjusted tone guidance for conversational and clinical replies.
- I verified 88 tests in the lightweight environment. Live rendering and tone still need a fresh chat test. Revert this commit to restore the previous experience. Existing profiles can continue to use their default time zone.

## 10.5 — Telegram streaming and Windows controls

- I fixed diagnostic streaming so Telegram edits the existing preview when the response completes and sends only the remaining parts of a long answer. Provider network reads and rate-limited preview edits run independently.
- I added a private admin shutdown command with a one-minute confirmation and a Windows desktop launcher that prevents duplicate shortcut launches.
- I verified 84 tests in the lightweight environment. The optional FAISS integration test was skipped there. Revert this change to restore the previous Telegram delivery flow.

## 10.5 — Multi-query evidence fusion

- Shared text, document and vision retrieval now fuses distinct query result rankings with RRF and retains separate citation locations for matching text. A failed query contributes no candidates.
- Compared both orderings on the full laptop FAISS/BM25 index. Persian-first hit@5 increased from 9/10 to 10/10. English-first hit@5 stayed 10/10 and hit@1 fell from 10/10 to 9/10. This benchmark uses target terms before grouping and reranking.
- Verified a private backup, 78 suite tests in the lightweight environment and the optional FAISS regression in the full environment. Revert 09fa88f to restore concatenation. No index migration.

## 10.5 — Reference library and citation metadata

- Added a read-only PDF inventory with SHA-256 comparisons and a reference onboarding plan. Verified eight distinct PDFs on the laptop and listed four PDFs in the matching Drive folder.
- Validate paginated parenthetical citations against retrieved source and page metadata. Resolve unambiguous figure and table labels from the retrieved entry. This scope covers the shared RAG formatter. Claim verification and the separate web text pipeline remain open.
- Verified private backup and 76 tests. One optional FAISS test was skipped in the minimal environment. Revert this commit to restore the previous formatter. No index migration.

## 10.5 — RAG priorities

- Recorded eight agreed RAG work items in the main checklist. Scientific citation verification and evidence selection lead with independent review criteria for full-index, bilingual evaluation and web and Telegram acceptance.
- Documentation update. Revert this commit to restore the previous checklist.

## 10.5 — Full laptop index and Telegram trial

- Added a repeatable 20-query FAISS/BM25 benchmark, honored FAISS_BRAIN_PATH, filtered zero-score votes, preserved the dense leader, and reused stored vectors for candidate grouping. Replaced the startup embedding request with real-query validation.
- The laptop returned a target term in the first five results for 19/20 queries. A single controlled admin trigger reached Telegram delivery in 13.39 s after retry. See [methods, previous timeout and limits](docs/FAISS-105.fa.md).
- Verified private backups, 74 suite tests and the separate offline FAISS integration test. Restore the retrieval behavior by reverting 6c6a421, 2f0411f and dfbc203 in that order. No index rebuild required.

## 10.5 — Live WebApp exercise

- Apply text specialty routing and the configured private PSL override in WebApp chat.
- Resolve the WebApp image adapter import through the shared model module and reuse its vision result in RAG. The final multimodal response still receives the original slide.
- Local Uvicorn with live Gemini 2.5 Flash-lite through ArvanCloud answered a thyroid question and identified a labeled mature neutrophil from train. Chromium rendered both results. API timings were 18.11 seconds for text and 30.74 seconds for the image in a concurrent run. Browser timings were 6.66 seconds to the key text finding and 14.17 seconds for the image result in separate requests.
- The text endpoint had no production FAISS index in this run. The image answer used an atlas candidate on page 54 and mislabeled Figure 5.13 as a table. These observations cover one example per flow. Full-index relevance, citation accuracy and Telegram acceptance remain open.
- Verified the private backup and passed 74 tests. Revert this commit to roll back. No database migration.

## 10.5 — FAISS retrieval

- Fuse FAISS vector ranks with the best BM25 rank per passage across independent book indexes. Retain vector citation metadata and avoid mutating documents stored in FAISS.
- Keep ranked candidates up to the existing budget when grouping embeddings are unavailable or malformed.
- Verified 72 tests and a local FAISS + BM25 fixture covering book order, duplicate votes, citation metadata, vector-only search and grouping fallback. Confirmed the laptop contains a FAISS index and three BM25 files by directory listing. Production relevance and latency still require a benchmark.
- Verified the private backup before editing. Revert this commit to roll back. No database migration.

## 10.5 — Text specialty routing

- Added short educational and diagnostic text guidance for biochemistry, microbiology, preanalytical, transfusion and quality. A nonempty private PSL/<domain>.md replaces its default. Hash the actual selected text. Image routes and FAISS-only search remain unchanged.
- 72 tests passed. Text label matches on the 47 development questions went from 17 to 47 after tuning on these questions. This measures routing only. Independent clinical review, live answer quality and latency remain open.
- Verified private backup before editing. Roll back by reverting this commit. No database migration.

# گزارش تغییرات الیگوبات

## 10.5.0

[چک‌لیست ۱۵ مرحله‌ای و وضعیت پیشرفت](docs/OLIGOBOT-CHECKLIST.fa.md)

نسخهٔ آزمایشی در شاخهٔ توسعه. [گزارش پایه](docs/BASELINE.fa.md) و [راهنمای مدیریت](docs/ADMIN-ATLAS.fa.md) جزئیات مسیر اجرا را پوشش می‌دهند.

### تغییرات اصلی

- مسیریابی پرسش فارسی و تصویر، بررسی تعارض عنوان و تصویر و انتخاب متوازن منابع پیش از رتبه‌بندی اصلاح شد. در هماتولوژی، یافته‌های تصویر برای جستجوی شرح تصاویر اطلس استفاده می‌شوند.
- رأی تکراری متخصص روی یک کیس پذیرفته نمی‌شود. نظرهای متعارض جدا می‌مانند و دور تازهٔ داوری سوابق قبلی را حفظ می‌کند. اصلاحات متنی تأییدشده می‌توانند به بازیابی معنایی وارد شوند. تصویر و سند صرفاً با اتکا به عنوان وارد این حافظه نمی‌شوند.
- پنل مدیریت به پروفایل، اشتراک، مصرف، عضویت متخصصان، جزئیات داوری و بازگشایی اختلاف متصل شد.
- پیام‌های منتظر تلگرام در شروع عادی حفظ می‌شوند. فرمان خصوصی مدیر `/test105` نسخه را گزارش می‌کند. ابزار مستقل `python telegram_check.py` برای آزمایش موقت با ربات متوقف و بدون وب‌هوک طراحی شده است. چون پیام‌ها تأیید مصرف نمی‌شوند، ممکن است در شروع عادی دوباره پردازش شوند.
- در مسیر غیرجریانی سازگار با OpenAI برای پروفایل Gemini، پاسخ خالی یا ناقص در اولین تلاش یک بار دیگر درخواست می‌شود. فیلتر محتوا تکرار نمی‌شود. نسخهٔ رابط وب و APIها هماهنگ و ناسازگاری چند وابستگی وب اصلاح شد.

### ادامهٔ آزمون مسیر عکس

- پیام وضعیت پس از تلاش برای پاسخ پاک می‌شود. خطای پاک‌کردن وضعیت یا ثبت کیس، پاسخ موفق را به خطای کاربر تبدیل نمی‌کند. پاسخ خالی یا پیام «پاسخ کامل از مدل دریافت نشد» در صف داوری ثبت نمی‌شود.
- در جزئیات کیس تصویری، مدیر می‌تواند برچسب تصاویر مشابه را به ترتیب بازیابی باز کند. مسیر فایل‌ها و شناسه‌های گالری در این نما ارائه نمی‌شوند.
- ۴۲ آزمون محلی، شامل دریافت عکس با دادهٔ ساختگی، ارسال پاسخ، خطای پاک‌کردن پیام وضعیت و ثبت در صف داوری، موفق بودند.

### نتیجهٔ آزمون واقعی عکس و داوری آزمایشی EADL

- عکس آزمایشی ارسالی مدیر از تلگرام دریافت شد. ربات با API واقعی تحلیل متنی فرستاد و یک کیس تصویری هماتولوژی در صف آزمایشی ثبت کرد. شنونده پس از پاسخ متوقف شد. این آزمون روی کد پیش از اصلاح پاک‌سازی پیام وضعیت بود. مسیر اصلاح‌شده جداگانه در ترمینال با API واقعی و شبیه‌سازی ارسال تلگرام آزموده شد و ثبت کیس موفق بود.
- در یک پایگاه دادهٔ جدا، داور آزمایشی اول اصلاحیهٔ نمونهٔ نوتروفیل را ثبت کرد. پس از تأیید داور آزمایشی دوم، کیس بسته شد و وضعیت هماتولوژی از عادی به نیازمند بررسی تغییر کرد. اصلاحیه‌ای به حافظهٔ کاربران اضافه نشد.
- چهار تصویر متفاوت از train، شامل دو نوتروفیل و دو ائوزینوفیل، در سه حالت با همان مدل و همان شواهد تصویر آزموده شدند. حالت پایه، هشدار فعلی EADL و هشدار همراه با راهنمای مورفولوژی استخراج‌شده از اصلاحیهٔ آزمایشی هرکدام ۴ پاسخ درست از ۴ داشتند. برچسب کیس داوری‌شده از راهنمای مورفولوژی حذف شد. راهنمای مورفولوژی فقط در این آزمایش به پرامپت اضافه شد.
- این چهار تصویر در حالت پایه هم درست پاسخ داده شدند. بنابراین این آزمایش بهبودی نشان نداد و برای سنجش اثر بر تصاویر دشوار یا برآورد دقت کافی نیست. وضعیت داوری آزمایشی معادل تأیید متخصص واقعی نیست.

### بستهٔ داوری بدون نمایش پاسخ مدل

برای ۱۰ برش بی‌هویت val یک فرم محلی تهیه شد که نام کلاس و پاسخ مدل را نمایش نمی‌دهد. داور شکل هسته، گرانول و سیتوپلاسم را مستقل ثبت و JSON دریافت می‌کند. ابزار مقایسه برچسب‌های انسانی و خروجی مدل را با شناسهٔ همان تصویر تطبیق می‌دهد و اختلاف داورها، موارد نامشخص و ویژگی‌های خارج از واژگان را جدا نگه می‌دارد.

۵۴ آزمون محلی موفق بودند. در مرورگر آزمایشی، نمایش هر ۱۰ تصویر، نگهداری انتخاب‌ها هنگام رفت‌وبرگشت، دانلود JSON و نبود درخواست شبکه بررسی شد. خط پایهٔ مدل برای همان بسته با پروفایل Gemini 2.5 Flash-Lite ثبت شد. چهار درخواست در اجرای اول به سقف زمانی رسیدند و فقط همان چهار تصویر با همان پرامپت دوباره اجرا شدند. در خروجی نهایی هر ده تصویر دست‌کم یک ویژگی و هشت تصویر دست‌کم دو ویژگی داشتند. این عدد پوشش خروجی مدل است. نتیجهٔ دقت مورفولوژی پس از دریافت برچسب‌های انسانی قابل محاسبه است. [روش اجرا و امتیازدهی](docs/EADL-MORPHOLOGY-REVIEW.fa.md)

### اصلاح Intent و انتخاب PSL تصویر پس از توقف توسعهٔ EADL

- تشخیص گفت‌وگوی عادی به احوال‌پرسی و تشکر مستقل محدود شد تا سلام اول پیام، سؤال آزمایشگاهی را از مسیر بالینی خارج نکند. ارقام فارسی و عربی، کوتاه‌نوشت‌های آزمایش و ادامهٔ صریح یک کیس قبلی پوشش داده شدند. سؤال آموزشی دارای عدد به‌صورت پیش‌فرض کیس بیمار محسوب نمی‌شود. مسیر جایگزین وب‌اپ و تلگرام از قواعد یکسانی استفاده می‌کنند.
- روی ۲۴ مثال کنترل‌شدهٔ Intent با API غیرفعال، تعداد مسیرهای درست از ۱۱ به ۲۴ رسید. این مجموعه برای تست بازگشت ساخته شد و دقت کاربران واقعی را برآورد نمی‌کند. در بنچمارک ۴۷ پرسشی حوزه، مسیرهای موجود هماتولوژی و آزمایش ادرار به‌ترتیب ۱۲ از ۱۲ و ۵ از ۵ ماندند. سه مسیریابی قبلی به هماتولوژی برای پرسش‌های حوزه‌های خارج از PSL اختصاصی به پروتکل عمومی برگشتند.
- برای پنج دستهٔ تصویر، ساخت پرامپت با فایل‌های واقعی PSL و خروجی بینایی شبیه‌سازی‌شده آزموده شد. وقتی عنوان و طبقهٔ تصویر تعارض دارند، جستجوی مرجع تصویر و درج پروتکل اختصاصی متوقف می‌شوند و پرامپت از کاربر تأیید نوع نمونه می‌خواهد. این آزمون تماس با API یا ارسال زنده در تلگرام نداشت.
- ۶۶ آزمون محلی و بررسی ساخت پرامپت موفق بودند. تغییرات روی شاخهٔ توسعه ثبت شدند و توسعهٔ EADL و نسخهٔ لپ‌تاپ در این مرحله ادامه داده نشدند.

### مقایسهٔ دو فرم داوری دور دوم

هر دو فایل با همان ده شناسهٔ تصویر و خروجی ثابت Gemini تطبیق داده شدند. دو فرم در ۲۳ از ۳۰ انتخاب هم‌خوان بودند. توافق شکل هسته ۸ از ۱۰، گرانول‌ها ۷ از ۱۰ و سیتوپلاسم ۸ از ۱۰ بود. در پنج تصویر، هر سه انتخاب یکسان بودند.

پس از کنار گذاشتن اختلاف‌ها، موارد نامشخص و گزینه‌های بدون نگاشت، ۱۳ ویژگی برای مقایسه با مدل باقی ماند. مدل در ۱۲ مورد هم‌خوان بود و یک اختلاف در شکل هسته داشت. در بازپخش راهنما، دو بازیابی مدل به یک مورد تأیید و یک مورد رد رسیدند. از هشت مورد بدون بازیابی، پنج مورد واجد شرط نبودند و سه مورد نامعین باقی ماندند. نتیجه به توافق این دو فایل مربوط است. استقلال داورها از روی فایل‌ها احراز نمی‌شود و در گروه نامعین نمی‌توان از دست رفتن بازیابی را رد کرد. فایل‌های خصوصی، توضیحات و شناسه‌های تصاویر به مخزن اضافه نشدند.

### داوری دور دوم و ثبت نسخهٔ PSL

- فایل داور اول دور دوم با هر ده شناسهٔ خروجی ثابت Gemini منطبق بود. از ۱۳ ویژگی با کد قابل مقایسه، ۱۲ هم‌خوان و یک مورد، شکل هسته، متفاوت بود. در ۱۷ فیلد دیگر، ۱۴ گزینه نگاشت مستقیم نداشتند، دو مورد برای داور نامشخص بودند و یک مورد خارج از گزینه‌های فرم بود.
- از دو موردی که مدل شرط اصلاحیه را فعال کرد، داور یکی را تأیید و دیگری را رد کرد. از هشت مورد بدون بازیابی، پنج مورد طبق داوری واجد شرط نبودند و سه مورد نامعین بودند. مورد واجدشرط ازدست‌رفتهٔ قطعی در این دور مشاهده نشد. برآورد بر اساس یک داور و ده تصویر است.
- شناسهٔ SHA-256 کتابخانهٔ PSL مورد استفاده در هر پاسخ از متن فایل‌های انتخاب‌شده در همان اجرا محاسبه می‌شود و در فراداده و دو بنچمارک سلول و اطلس ثبت می‌شود. متن خصوصی پرامپت، اطلاعات کاربر، تاریخچه، منابع بازیابی‌شده و تنظیمات مدل وارد شناسه نمی‌شوند. این شناسه جای نسخهٔ کامل مدل یا پرامپت بینایی را نمی‌گیرد.
- ۶۱ آزمون محلی و تهیهٔ شناسه از پنج فایل PSL موجود در مسیر هماتولوژی موفق بودند. پاسخ ربات و نسخهٔ لپ‌تاپ در این مرحله تغییر نکردند.

### متن راهنمای v3 و بررسی محیط اجرای ویندوز

عبارت‌های خود فرم v3 برای گزینه‌های بالغ، از جمله نام رده در پرانتز، به فرم تولیدی برگشتند. این عبارت‌ها برای راهنمایی داور نمایش داده می‌شوند. برچسب مرجع هر عکس و خروجی مدل همچنان در اختیار داور قرار نمی‌گیرند. آزمون مرورگر تأیید کرد پیکسل‌ها، ترتیب تصاویر، کد گزینه‌ها و قالب خروجی دور دوم حفظ شدند. هر دو داور از نسخهٔ دارای راهنما استفاده کنند تا متن گزینه‌ها برایشان یکسان باشد. ۵۹ آزمون محلی موفق بودند.

بررسی خواندنی محیط مجازی ویندوز پایتون ۳٫۱۲٫۱۶ را نشان داد. `pip check` یک تعارض گزارش کرد. `marker-pdf 1.10.1` به `google-genai<2` نیاز دارد و `google-genai 2.7.0` در محیط نصب شده است. نیازمندی‌های ربات `google-genai>=2` دارند. در صورت نیاز به Marker، آن را در محیطی جدا برای پردازش PDF اجرا کنید. بسته‌ای روی لپ‌تاپ تغییر نکرد و ربات در این بررسی اجرا نشد.

### دور دوم داوری سلول‌های بالغ

فرم قابل‌تولید v3 گزینه‌ها را به زبان مشاهده نمایش می‌دهد و برچسب کلاس سلولی را به داور نشان نمی‌دهد. «پوشیده و قابل ارزیابی نیست» برای ویژگی پنهان‌شده به‌صورت جدا انتخاب می‌شود و شواهد مثبت به حساب نمی‌آید. قالب قبلی همچنان قابل استفاده است.

بستهٔ دوم شامل ده تصویر تازه از val است. تکرار پیکسلی با ده تصویر دور اول و ۱۹۰ تصویر train موجود در محیط بررسی شد و موردی یافت نشد. نام فایل‌ها برای کاهش هم‌پوشانی احتمالی بررسی شدند. یک تصویر ائوزینوفیل پیشوند مشترک با دور اول داشت و استقلال در سطح بیمار یا لام احراز نشده است.

خروجی Gemini 2.5 Flash-Lite قبل از داوری ثبت شد. در هر ده تصویر دست‌کم یک ویژگی، در ۹ تصویر دست‌کم دو ویژگی و در دو تصویر شرط راهنمای آزمایشی ثبت شد. در این اجرا خطای API ثبت نشد. تشخیص ارتباط این دو بازیابی و موارد ازدست‌رفته در انتظار برچسب‌های انسانی مستقل است.

۵۹ آزمون محلی و مسیر دانلود فرم در مرورگر موفق بودند. بستهٔ خصوصی در گیت‌هاب قرار نگرفت. نسخهٔ لپ‌تاپ در بررسی خواندنی روی `main` در کامیت `67c867e` بود و تغییری روی آن ایجاد نشد.

### ابزار مقایسهٔ v3 و بررسی خطای بازیابی

- امتیازدهی نسخهٔ بالغ v3 و بازپخش آفلاین شرط اصلاحیه به ابزار ارزیابی اضافه شدند. نسخهٔ قبلی فرم همچنان پشتیبانی می‌شود. اجرای دوباره روی همان ده تصویر، ۱۰ هم‌خوانی از ۱۴ ویژگی قابل مقایسه را تأیید کرد.
- قاعدهٔ آزمایشی دولوبی و گرانول نارنجی در دو تصویر فعال شد. داوری یک مورد را تأیید و یکی را رد کرد. در هشت تصویر بدون بازیابی، داوری یک مورد دیگر را تأیید کرد، پنج مورد را رد کرد و برای دو مورد از روی واژه‌های قابل نگاشت نتیجه قطعی نبود. بنابراین یک بازیابی نامرتبط و یک مورد واجد شرطِ ازدست‌رفته دیده شد.
- ۵۸ آزمون محلی موفق بودند. بازپخش از خروجی ثابت مدل و فرم خصوصی استفاده کرد. قواعد عملیاتی و پاسخ ربات تغییر نکردند.

### بررسی فرم داوری v3 برای سلول‌های بالغ

شناسه، ترتیب و پیکسل‌های ۱۰ تصویر فرم ارسالی با بستهٔ قبلی val یکسان بود. تعداد انتخاب «خارج از گزینه‌ها» در دور اول ۱۴ از ۳۰ فیلد و در v3 یک از ۳۰ فیلد بود. در سیتوپلاسم این شمارش از هشت به یک رسید. این تفاوت پوشش گزینه‌ها را در دو داوری روی یک مجموعه نشان می‌دهد.

در مقایسهٔ اکتشافی با خروجی ثابت مدل، فقط مؤلفه‌های قابل نگاشت v3 به کدهای قبلی استفاده شدند. ده مشاهده از چهارده هم‌خوان بود. شانزده مشاهده جزئیات یا دسته‌هایی داشتند که با کدهای قدیمی قابل مقایسهٔ مستقیم نبودند. گزینه‌های مرکب فقط در مؤلفهٔ مشترک مقایسه شدند. قاعدهٔ دولوبی و گرانول درشت نارنجی همچنان دو تطبیق در خروجی مدل داشت که v3 یکی را تأیید و دیگری را رد کرد. این شمارش معادل دقت تشخیص یا اعتبارسنجی همهٔ جزئیات v3 نیست.

فایل‌های خصوصی v3 به مخزن منتقل نشدند و قواعد فعال بازیابی تصویری تغییر نکردند. دامنهٔ فعلی و پیشنهاد مرحلهٔ بعد در [راهنمای داوری](docs/EADL-MORPHOLOGY-REVIEW.fa.md) ثبت شده است.

### واژگان مورفولوژی و بررسی تعرفهٔ آروان

- فرم داوری برای انتخاب «خارج از گزینه‌ها» توضیح کوتاه می‌گیرد. خروجی‌های قبلی همچنان قابل امتیازدهی‌اند. واژه‌های پیشنهادی برای بازبینی متخصص از منابع هماتولوژی گردآوری شدند و بر قواعد فعال تطبیق اثر ندارند.
- مسیرهای API فعلی `gemini-2.5-flash-lite` و `bge-m3` را فهرست کردند. اتصال مستقل MCP برای خواندن تعرفهٔ عمومی موفق بود. جدول نرخ و تفاوت آن با دسترسی فعلی در [گزارش واژگان و آروان](docs/HEMATOLOGY-MORPHOLOGY-AND-ARVAN.fa.md) آمده است.
- ۵۶ آزمون محلی و بررسی فرم در مرورگر موفق بودند. کلید ماشین و تصاویر به مخزن منتقل نشدند.

### مقایسهٔ مشاهدهٔ مورفولوژی با داوری انسانی

برچسب‌های یک داور برای همان ۱۰ تصویر val و خروجی ثبت‌شدهٔ Gemini 2.5 Flash-Lite تطبیق داده شدند. تعدادهای زیر در سطح ویژگی‌اند و دقت تشخیص نوع سلول را نشان نمی‌دهند.

| ویژگی | هم‌خوان | اختلاف | مدل گزارش نکرد | خارج از گزینه‌های داوری |
|---|---:|---:|---:|---:|
| شکل هسته | ۵ | ۱ | ۲ | ۲ |
| گرانول‌ها | ۴ | ۲ | ۰ | ۴ |
| سیتوپلاسم | ۲ | ۰ | ۰ | ۸ |
| مجموع | ۱۱ | ۳ | ۲ | ۱۴ |

از ۱۶ مشاهده‌ای که در گزینه‌های فرم جا داشتند، ۱۱ هم‌خوان بودند. در ۱۴ مورد دارای خروجی مدل و برچسب قابل مقایسه، ۱۱ هم‌خوان بودند. موارد خارج از گزینه‌ها در این مخرج‌ها شمرده نشدند. نتیجه دربارهٔ سیتوپلاسم به علت پوشش پایین گزینه‌ها محدود است. فرم فعلی برای «خارج از گزینه‌ها» توضیح تکمیلی نمی‌گیرد.

در بازپخش قاعدهٔ آزمایشی «هستهٔ دولوبی و گرانول درشت نارنجی‌ـ‌قرمز» بر اساس خروجی ثبت‌شده، دو تصویر شرط را گذراندند. داوری انسانی در یک مورد هر دو شرط را تأیید کرد و در یک مورد شرط گرانول را رد کرد. این نمونه نشان می‌دهد خطای استخراج یک ویژگی می‌تواند قبل از مرحلهٔ تولید پاسخ، اصلاحیهٔ نامرتبط را وارد صف بازیابی کند. برچسب خام و شناسه‌های نمونه‌ها در گیت‌هاب ثبت نشدند.

### بازپس‌گیری اصلاحیهٔ تصویری

مدیر در جزئیات یک کیس تصویری با اصلاحیهٔ ساختاریافته و تأییدشده می‌تواند دلیل بازپس‌گیری را ثبت کند. اصلاحیه از جستجوی آزمایشی حذف می‌شود و اصل کیس، رأی‌ها و آمار داوری تحت سیاست نگهداری فعلی باقی می‌مانند. زمان، دلیل و شناسهٔ مدیر همراه با پرونده ثبت می‌شوند. درخواست تکراری دلیل اولیه را عوض نمی‌کند. این کنترل به راهنماهای تصویری هماتولوژی محدود است.

۵۲ آزمون خودکار محلی، از جمله مجوز دسترسی، اعتبار دلیل، درخواست هم‌زمان و خروج از بازیابی، موفق بودند. در مرورگر آزمایشی نیز ورود، انتخاب کیس، ارسال فرم و نمایش دلیل بررسی شد. همهٔ تغییرات آزمایشی روی دادهٔ ساختگی انجام شدند.

### ارزیابی EADL روی `val`

پرامپت هماتولوژی در حالت آزمایشی روی ویژگی‌های قابل مشاهدهٔ سلول مرکزی تمرکز می‌کند و برای ویژگی نامشخص گزینهٔ `unknown` دارد. روی همان ۱۰ تصویر train، تعداد عکس‌های دارای دست‌کم دو ویژگی قابل استفاده از ۱ به ۸ رسید. سپس نسخهٔ پرامپت ثابت ماند و ۱۰ تصویر val، دو تصویر از هر گروه، با API واقعی ارزیابی شدند. بین این ده تصویر و ۱۹۰ تصویر train موجود در محیط تکرار دقیق پیکسلی پیدا نشد. جدایی در سطح بیمار یا لام احراز نشده است.

| معیار روی ۱۰ تصویر val | نتیجه |
|---|---:|
| دست‌کم دو ویژگی قابل استفاده | ۸ |
| بازیابی اصلاحیهٔ تأییدشده توسط دو داور آزمایشی | ۲ |
| پاسخ درست با مسیر جاری | ۸ |
| پاسخ درست با راهنما در موارد منطبق | ۸ |
| پاسخ غلط که درست شد | ۰ |
| پاسخ درست که غلط شد | ۰ |

در یک مورد منطبق، ائوزینوفیل در هر دو حالت درست بود. در مورد منطبق دیگر، مدل نوتروفیل را در هر دو حالت ائوزینوفیل خواند. یک ائوزینوفیل دیگر خارج از شرط بازیابی، بازوفیل گزارش شد. در موارد بدون تطبیق پاسخ مسیر جاری به‌عنوان خروجی سیاست مشروط حساب شد. یک درخواست طول کشید و اجرای اول هر ده پاسخ را کامل کرد. تکرار آن درخواست در نتیجه شمرده نشد.

این مطالعه پوشش استخراج و مسیر بازیابی را تأیید می‌کند. در این نمونه و با این اصلاحیه، دقت بهتر نشد. نتایج برای تعمیم بالینی کافی نیستند و تزریق اصلاحیه در مسیر ربات فعال نشده است. ۵۰ آزمون محلی و CI گیت‌هاب برای کد ارزیابی موفق بودند.

### بازیابی آزمایشی اصلاحیهٔ تصویری بر اساس مورفولوژی

- با `EADL_IMAGE_SHADOW=1` و `EADL_ENABLED=1`، تحلیل تصویر هماتولوژی ویژگی‌های ساختاریافتهٔ سلول را در همان فراخوانی بینایی درخواست می‌کند. این آزمایش پیش‌فرض خاموش است و می‌تواند طول درخواست و پاسخ بینایی را افزایش دهد.
- داور می‌تواند از همان مسیر ثبت اصلاحیه، پیام `{"requires":{"nuclear_shape":"bilobed","granules":"coarse_orange_red"},"guidance":"نکتهٔ عمومی مورفولوژی"}` را پیشنهاد کند. برای تطبیق، دست‌کم دو ویژگی باید در تحلیل تصویر حاضر و دقیقاً منطبق باشند. کیس تصویری باید با رأی مستقل و هم‌نظر داورها بسته شده باشد. نظر آزاد، کیس متعارض و ویژگی نامشخص به این بازیابی وارد نمی‌شوند.
- تعداد موارد منطبق و وجود راهنماهای متفاوت در جزئیات کیس مدیر نمایش داده می‌شوند. متن راهنما در تولید پاسخ استفاده نمی‌شود. اصلاحیه به رکورد داوری وابسته است و ایندکس جداگانه‌ای ساخته نمی‌شود.
- در آزمایش واقعی استخراج ویژگی از ۱۰ عکس `train`، قالب اول برای هیچ عکس ویژگی قابل استفاده نداد. با درج صریح ساختار در نمونهٔ JSON، یک عکس دست‌کم دو ویژگی معتبر داشت و هیچ عکس با شرط اصلاحیهٔ آزمایشی منطبق نشد. این آزمایش پوشش استخراج و بازیابی را سنجید. اثر بر تشخیص هنوز ارزیابی نشده است.
- ۴۸ آزمون محلی، شامل اجماع، عدم تطبیق شواهد ناقص، گزارش تعارض و محدودکردن دادهٔ پنل، موفق بودند. بازگشت به مسیر معمول با غیرفعال کردن `EADL_IMAGE_SHADOW` انجام می‌شود.

### آزمون جفتی EADL روی تصاویر دشوارتر

با API واقعی مدل، ۱۰ تصویر تازه از train آزموده شدند. برای هر یک از پنج گروه سلولی، دو تصویر با توافق کمتر همسایه‌های تصویری با برچسب مرجع در اولویت قرار گرفتند. انتخاب پیش از فراخوانی مدل انجام شد و نمونهٔ داوری‌شده و چهار تصویر آزمایش قبلی کنار گذاشته شدند. جدایی در سطح بیمار یا لام احراز نشده است.

| حالت | پاسخ درست |
|---|---:|
| مسیر فعلی با هشدار EADL | ۷ از ۱۰ |
| همان مسیر به‌همراه راهنمای مورفولوژی داوری‌شدهٔ آزمایشی | ۷ از ۱۰ |

راهنما یک بازوفیل را که مدل ابتدا ائوزینوفیل خوانده بود اصلاح کرد و یک لنفوسیت را به‌اشتباه مونوسیت خواند. هر دو مونوسیت در هر دو حالت نوتروفیل گزارش شدند. عکس، مدل و شواهد بازیابی‌شده در هر جفت ثابت بودند و ترتیب حالت‌ها یک‌درمیان عوض شد. راهنما در تمام ده مورد به‌صورت آزمایشی اضافه شد. اثر در این نمونه صفر بود و لزوم اندازه‌گیری خطاهای تازه در کنار اصلاح‌ها را نشان داد. تزریق راهنما در مسیر ربات فعال نشده است.

برای اجرای مقایسهٔ مشابه با یک پوشهٔ train جدا، راهنمای عمومی بدون پاسخ کیس‌های ارزیابی و تنظیمات API و RAG محیط آزمایشی استفاده کنید. ابزار پاسخ درست در هر حالت، تغییر پاسخ غلط به درست و تغییر پاسخ درست به غلط را جداگانه گزارش می‌کند.

```sh
python -m benchmark.eadl /private/query/train /private/morphology.txt --per-class 2 --live
```

۴۳ آزمون محلی و CI گیت‌هاب برای ابزار مقایسه موفق بودند.

### آزمون و محدودیت

۳۷ آزمون خودکار محلی در دو محیط گذشت. ساخت مرحلهٔ رابط وب در Docker و بررسی نحو جاوااسکریپت پنل موفق بود. ساخت کامل تصویر سرور، آزمون بار و استقرار دائمی انجام نشد.

تلگرام دستور مدیر را دریافت کرد و ارسال پاسخ نسخه موفق شد. تحلیل عکس جداگانه از مسیر واقعی تابع پیام ربات در ترمینال با API مدل، پرامپت‌ها و اطلس انجام شد. ایندکس اصلی FAISS، حافظهٔ معنایی اصلاحات و رتبه‌بند محلی در این آزمایش فعال نبودند. در اجرای اول پاسخ خالی بود. در تکرار پس از اصلاح، مدل متن کامل تولید کرد ولی یک نمونهٔ دارای برچسب نوتروفیل را ائوزینوفیل خواند. بازپخش پاسخ در بررسی اختلاف، این کیس را برای داوری علامت زد. آزمون جداگانهٔ عکس در تلگرام در ادامه ثبت شده است.

### آزمایش شباهت تصویری

فقط بخش train و پنج گروه گلبول سفید استفاده شد. گالری ۱۲۰ برش تک‌سلولی داشت. تکرار دقیق پیکسل بین گالری و پرسش رد می‌شود. جدایی در سطح بیمار یا لام احراز نشده است.

| مجموعه | نزدیک‌ترین تصویر هم‌کلاس | وجود هم‌کلاس بین پنج نتیجه |
|---|---|---|
| گروه اول | ۲۵ از ۳۰ | ۳۰ از ۳۰ |
| گروه دوم | ۲۹ از ۴۰ | ۳۹ از ۴۰ |

این اعداد عملکرد بازیابی را نشان می‌دهند. صحت تشخیص، کیفیت استناد و تعمیم به لام کامل هنوز نیازمند ارزیابی جداگانه‌اند. مدل آموزش مجدد ندیده است.

```sh
python -m visual_index /private/gallery/train --output /private/index/cells-v1.npz
python -m benchmark.visual /private/query/train /private/index/cells-v1.npz --per-class 8
```

با تنظیم `VISUAL_INDEX_PATH` روی مسیر فایل ساخته‌شده، جستجوی موازی فعال می‌شود. پیش‌فرض خاموش است. اگر متن فقط به یک گروه شناخته‌شده اشاره کند و دست‌کم چهار همسایه از پنج مورد به یک گروه دیگر تعلق داشته باشند، کیس در صف بازبینی اولویت می‌گیرد. این روش ساده ممکن است نفی یا افتراق را اشتباه تفسیر کند. برچسب‌ها وارد پرامپت نمی‌شوند و رأی ایجاد نمی‌کنند. در حالت سبک `RERANKER_ENABLED=0` ترتیب اولیهٔ منابع حفظ می‌شود.

### پشتیبان و بازگشت

پیش از تغییر، از پوشهٔ پروژه `python scripts/backup.py` را اجرا و در پوشهٔ خروجی `sha256sum -c SHA256SUMS` را بررسی کنید. آرشیو محلی می‌تواند شامل تنظیمات و داده‌های خصوصی باشد. آن را منتشر نکنید. منابع خارج از پوشه و فایل‌های اصلی سرویس ابری جداگانه نگهداری می‌شوند. برای بازگشت کد به وضعیت پیش از این مرحله، شاخهٔ `backup/pre-10.5-252d818` را در محیط جدا بررسی کنید. برای بازیابی داده، سرویس‌ها را متوقف و آرشیو متناظر را ابتدا در محل جدا باز کنید. پیش از جایگزینی، رکوردهای جدید را حفظ کنید.
