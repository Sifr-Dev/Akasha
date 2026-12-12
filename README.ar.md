<div dir="rtl" align="right">

# Akasha

[![CI](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml/badge.svg)](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) · **العربية**

<p align="center"><img src="assets/brand/product.svg" alt="Akasha" width="64" height="64"></p>

اسأل ملفاتك من Markdown والنصوص، واحصل على إجابات تقتبس المقطع المصدر حرفيًا.
يجد Akasha المقاطع المناسبة عبر Okapi BM25 ومرتّب متجهات مُجزَّأ، ثم يدمج
الترتيبين، ويستخرج جمل الإجابة، ويتحقق من كل اقتباس مقابل المستند المخزَّن،
ويرفض الإجابة عندما تكون الأدلة ضعيفة. لا يولّد نصًا ولا يستدعي أي نموذج.

يتطلب Python بإصدار 3.12 أو أحدث.

## ما هو Akasha

Akasha نواة استرجاع للإجابة عن الأسئلة فوق مجموعة صغيرة وموثوقة. تفكّك
المستندات إلى مقاطع ذات إزاحات دقيقة على مستوى المحرف، وترتّبها باستخدام BM25
ومرتّب كثيف حتمي مبني على التجزئة، وتدمج الترتيبين بدمج الرُّتب التبادلي، وتعيد
مقتطفًا حرفيًا من المصدر مع اقتباس دقيق.

ليس Akasha نظام محادثة ولا إطار عمل للوكلاء. الاستعلام إما ينتج اقتباسًا موجودًا
في مستند مخزَّن عند نطاق محارف معلن، وإما ينتج رفضًا بسبب قابل للقراءة آليًا. لا
توجد استدعاءات نماذج ولا مفاتيح API ولا طلبات شبكة وقت الاستعلام، ووقت التشغيل
لا يعتمد على أي حزمة خارج مكتبة Python القياسية.

الخصائص البنيوية هي جوهر المشروع:

- **قابل لإعادة الإنتاج.** مُعرّفات مقاطع ثابتة، وحساب بترتيب المصطلحات، وكسر
  تعادل مشتق من المحتوى، وفحص حتمية بايت ببايت داخل التقييم.
- **يفشل مغلقًا.** الرفض نتيجة من الدرجة الأولى مع رمز سبب قابل للتدقيق، لا رسالة
  خطأ غامضة.
- **اقتباسات قابلة للتدقيق.** كل اقتباس يُعاد قراءته من المستند المخزَّن ويُقارن
  محرفًا بمحرف قبل إعادة الإجابة.
- **بروتوكول مُختبَر.** سطح MCP يُختبر داخل العملية وعبر جولة stdio حقيقية في
  عملية فرعية، دون SDK.

## ما يرفض Akasha فعله، ولماذا هذا هو المقصد

لا يجيب Akasha عندما لا يستطيع إظهار مصدره.

- لا يولّد نثرًا. الإجابة مقتطف منسوخ، بحد أقصى جملتان متجاورتان من مقطع واحد.
  ولا يستطيع إعادة الصياغة أو التلخيص أو ملء فراغ بكلمات معقولة.
- لا يستدعي نموذجًا. لا توجد واجهة تضمين ولا خادم استدلال ولا مسار GPU ولا أوزان
  تُنزَّل. المرتّب الكثيف تجزئة ميزات.
- لا يجيب على أدلة ضعيفة. عندما تنخفض تغطية مصطلحات الاستعلام الموزونة بـ IDF
  تحت العتبة، تكون النتيجة رفضًا مع سبب وإجابة فارغة وبلا اقتباس. ويمكن لواجهة
  سطر الأوامر أن تخرج بالحالة ثلاثة ليتفرّع المستدعي على الرفض.
- لا يولّف عبر مستندات، ولا يجري حسابًا، ولا يحلّ ضميرًا، ولا يربط حقيقتين. تلك
  الأسئلة تُرفض بدل أن تُجاب إجابة رديئة.
- لا يعرض خدمة شبكية. خادم MCP يعمل عبر stdio فقط، لعميل محلي يملك وصولًا إلى
  الملفات أصلًا.

اقتباس تستطيع التحقق منه أنفع من نثر فصيح لا تستطيع. هذه هي المقايضة التي يقدّمها
المنتج. وإذا كانت المجموعة لا تحتمل إجابة حرفية، يقول Akasha ذلك.

## التثبيت

من المصدر باستخدام [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/Sifr-Dev/Akasha.git
cd Akasha
uv sync --frozen
```

Akasha ليس حزمة منشورة. الأمر هو `akasha`، ويوفّره `uv run` داخل نسخة العمل.
ويعمل أيضًا خادم MCP عبر stdio بالأمر `akasha mcp`.

## البدء السريع

مجموعة العرض الملتزَمة هي `corpus/handbook`، كتيّب تشغيل قصير لمنصة قياس عن بُعد
خيالية. وكل أمر أدناه نُفِّذ في هذا المستودع.

```console
$ uv sync --frozen
$ uv run akasha index --corpus corpus
indexed 8 documents / 31 chunks / 12097 chars -> .akasha/index.json

$ uv run akasha ask "What percentage of gateways is updated during the canary stage?"
ANSWER (support 0.849 ≥ 0.500)
A release rolls out in a canary stage to 10 percent of gateways for 15 minutes
before the remaining gateways are updated.

CITATION handbook/operations.md [685:806]  doc=handbook-operations chunk=handbook-operations:0001:000490-001030
```

السؤال خارج المجموعة يُرفض، والرفض نتيجة عادية:

```console
$ uv run akasha ask "How do I configure Meridian to use OpenAI embeddings?"
REFUSED (below_support_threshold) support=0.177
best candidate covers 1/5 query terms with support 0.177 < 0.500

$ uv run akasha ask "How do I configure Meridian to use OpenAI embeddings?" --fail-on-refusal
REFUSED (below_support_threshold) support=0.177
best candidate covers 1/5 query terms with support 0.177 < 0.500
$ echo $?
3
```

ويعيد البحث مقاطع مرتّبة دون تجميع إجابة:

```console
$ uv run akasha search "retention window" -k 2
query: retention window  mode: hybrid  hits: 2
```

لإعادة بناء التقييم وكتابة `eval/results.json`:

```console
$ uv run akasha eval
```

ولتشغيل خادم MCP على stdin وstdout:

```console
$ uv run akasha mcp --index .akasha/index.json
```

جولة تهيئة كاملة، منسوخة من تشغيل حقيقي:

```console
$ printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
    | uv run akasha mcp --index .akasha/index.json
{"id": 1, "jsonrpc": "2.0", "result": {"capabilities": {"tools": {"listChanged": false}}, "protocolVersion": "2025-01-06", "serverInfo": {"name": "akasha", "version": "0.1.0"}}}
```

تقبل أدوات MCP الثلاث وسائط JSON:

| الأداة | الوسائط |
|---|---|
| `akasha_search` | `query`، واختياريًا `top_k` و`mode` و`filters` |
| `akasha_read` | واحد فقط من `chunk_id` أو `doc_id`، مع `start` و`end` و`max_chars` اختياريًا |
| `akasha_answer` | `query`، واختياريًا `top_k` و`threshold` و`mode` و`filters` |

يقبل `filters` الحقول `source` و`tags` و`date_from` و`date_to`. ويدعم المصدر
المسارات النسبية الدقيقة وأنماط صدفة، وتتطلب الوسوم وجود كل وسم مذكور، والتواريخ
شاملة بصيغة `YYYY-MM-DD` وتستبعد المستندات بلا تاريخ.

## كيف يعمل الاسترجاع

1. **التقطيع.** يُقطَّع كل مستند إلى نوافذ من 640 محرفًا بتداخل 120 محرفًا.
   ويبحث القاطع إلى الخلف عن فاصل فقرة، ثم فاصل سطر، ثم مسافة، فينتهي معظم
   المقاطع عند حدّ كلمة. ويسجّل كل مقطع إزاحاته المطلقة في نص المستند.
2. **BM25.** يرتّب Okapi BM25 المقطع حسب تكرار المصطلح ووزن IDF وتطبيع الطول.
   المصطلحات النادرة تُوزن أكثر، والتكرار يتشبع، والمقاطع الطويلة تُعاقَب.
   القيم الافتراضية k1 = 1.2 وb = 0.75. وتُكسر التعادلات بمُعرّف المقطع.
3. **الكثيف المُجزَّأ.** يسقط المرتّب الثاني أحاديات الكلمات (وزن 1.0)، وثنائيات
   الكلمات المتجاورة (0.5)، وثلاثيات وخماسيات المحارف (0.35) في 2048 بُعدًا عبر
   تجزئة BLAKE2b موقّعة. وتُطبَّع المتجهات L2 وتُقارن بجيب التمام. ويمسك
   التداخل اللفظي وتداخل المقاطع بوزن مختلف عن BM25، لكنه ليس نموذجًا دلاليًا:
   لا يساوي بين car وautomobile.
4. **الدمج.** يجمع دمج الرُّتب التبادلي 1 / (60 + rank) عبر القائمتين. الرتبة وحدها
   تهم، فلا حاجة إلى معايرة درجات BM25 وجيب التمام الخام. وتُكسر التعادلات
   بمُعرّف المقطع.
5. **الاستخراج.** تُفصل المقاطع المسترجعة إلى نطاقات جمل. وتُقيَّم كل جملة بتغطية
   مصطلحات الاستعلام الموزونة بـ IDF، واتساع التغطية، ورتبة الاسترجاع، ووجود
   مصطلح في كلماتها الأولى. وقد تمتص الجملة الفائزة جملة مجاورة واحدة عندما تضيف
   مصطلح استعلام جديدًا.
6. **التحقق.** يُحدَّد المقتطف المختار في نص المستند المخزَّن، ويُقارن بالمقطع
   المخزَّن، ويُفحص ألا يكون فارغًا وأن يقع نطاقه داخل المقطع. وأي اختلاف يصبح
   رفضًا سببه `citation_verification_failed`.

الدعم هو الكسر الموزون بـ IDF من مصطلحات الاستعلام المتميزة الموجودة في الاقتباس
النهائي. وهو ليس احتمالًا. والعتبة الافتراضية 0.5.

الحتمية مفروضة لا مفترضة. مُعرّفات المقاطع من المسار والترتيب والإزاحات. وBM25
يجمع بترتيب المصطلحات المرتّب. وتُرتَّب ميزات المتجه قبل التجزئة. وكل تعادل يُكسر
بمُعرّف المقطع أو بموضع المصدر. ولا تدخل العشوائية ولا الساعة ولا إعدادات اللغة
ولا أي مدخل شبكي في ترتيب أو إجابة.

## جودة الاسترجاع المقيسة

المجموعة ملتزَمة في `corpus/handbook`: ثمانية مستندات Markdown وواحد وثلاثون
مقطعًا و12097 محرفًا. وتضم المجموعة الذهبية في `eval/golden.jsonl` 26 سؤالًا:
20 قابلة للإجابة مع 20 دليلًا حرفيًا، و6 غير قابلة للإجابة لكنها قريبة من
المجال. ويسجّل `eval/results.json` كل تشغيل مع بيئته وإعداده.

```console
$ uv run akasha eval
variant   R@1     R@3     R@5     R@10    MRR     cit-P   cit-R   refusal  p50ms   p95ms
--------  ------  ------  ------  ------  ------  ------  ------  -------  ------
bm25      0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      8.55   10.82
dense     0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      9.08   11.03
hybrid    0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      9.35   11.54

golden: 26 questions (20 answerable, 6 unanswerable); results -> eval/results.json
```

قراءة الجدول:

- **الاسترجاع** استدعاء على مستوى المستند عند k وMRR فوق الأسئلة العشرين القابلة
  للإجابة، باستخدام أفضل عشرة مقاطع من كل نسخة.
- **دقة الاقتباس** هي نسبة الاقتباسات المنتَجة التي تتقاطع مع دليل ذهبي. **استدعاء
  الاقتباس** هو نسبة الأدلة الذهبية التي يغطيها اقتباس. ويستخدم مسار الإجابة أفضل
  خمسة مقاطع.
- **دقة الرفض** فوق الأسئلة الـ26 كلها. الرفض الذهبي سؤال غير قابل للإجابة،
  والرفض المتوقع إجابة فارغة مع سبب.
- **الزمن** هو زمن الحائط للاسترجاع وتجميع الإجابة، بعد جولة إحماء غير موقوتة لكل
  نسخة، فوق 26 عينة لكل نسخة. ويستخدم p50 وp95 المئين بالرتبة الأقرب.
- **الحتمية** تعيد تشغيل النسخة الهجينة لكل سؤال وتقارن كائن الإجابة المتسلسل
  كاملًا. وأبلغ التشغيل عن تطابق 26 من 26 بايت ببايت.

قيمة R@1 البالغة 0.950 سببها سؤال واحد: "What is a cold tier?". يرتّب الاسترجاع
صفحة التخزين أولًا لأنها تستخدم العبارة نفسها، ويضع المصطلحات ثانيًا، لكن الإجابة
تأتي من المصطلحات واقتباسها صحيح.

النسخ الثلاث تعطي ترتيب المستندات نفسه على هذه المجموعة. فالمجموعة صغيرة والأسئلة
تستخدم مفردات من جملة الدليل، لذلك الجدول خط أساس للانحدار وليس دليلًا على أن
الدمج يتفوق على BM25 عمومًا. ويُحتفظ بالمسار المدمج لأنه مسار الإنتاج ولأن كلفته
صغيرة، لا لأن هذه المجموعة تثبت ميزة.

بيئة التشغيل المسجَّل: AMD Ryzen 7 7435HS، و16 معالجًا منطقيًا، وLinux 7.3.6-zen1،
وPython 3.12.16، وعملية واحدة، بلا GPU.

## التحقق

```console
$ uv run ruff check src tests
All checks passed!

$ uv run ruff format --check src tests
25 files already formatted

$ uv run mypy
Success: no issues found in 13 source files

$ uv run pytest -q
223 passed in 5.27s
```

العناصر الـ223 تأتي من 142 دالة `test_`. والفارق سببه التوسيع الوسيطي: اختبارات
الوثائق ثنائية اللغة تعمل مرة لكل صفحة (15 صفحة لكل جهة)، واختبار نمط الاسترجاع
يعمل مرة لكل نمط (3)، وجدول Porter يتمدد إلى 38 حالة تجزئة.

تبني الاختبارات المجموعة الحقيقية، وتشغّل عملية MCP الفرعية الحقيقية، وتنفّذ أداة
التقييم كاملة. ولا توجد بدائل وهمية حول الاسترجاع أو تأطير البروتوكول. والرفض
مُختبَر كنتيجة عادية، بما في ذلك مسار `citation_verification_failed` حيث يُعدَّل
مستند بعد الفهرسة فيجب أن تصبح الإجابة رفضًا. ويشغّل التكامل المستمر المجموعة على
Python 3.12 و3.13.

التفاصيل في [التحقق](docs/ar/verification.md).

## الوثائق

تُنشر صفحات المرجع بالإنجليزية والعربية. ومجموعة العرض منفصلة في
`corpus/handbook`، فتعديل الوثائق لا يحرّك إزاحات التقييم ولا يغيّر خط الأساس
الذهبي.

| الموضوع | English | العربية |
| --- | --- | --- |
| المعمارية | [architecture.md](docs/architecture.md) | [المعمارية](docs/ar/architecture.md) |
| التحقق | [verification.md](docs/verification.md) | [التحقق](docs/ar/verification.md) |
| الحدود | [limits.md](docs/limits.md) | [الحدود](docs/ar/limits.md) |
| التقطيع | [chunking.md](docs/chunking.md) | [التقطيع](docs/ar/chunking.md) |
| BM25 | [bm25.md](docs/bm25.md) | [ترتيب BM25](docs/ar/bm25.md) |
| الاسترجاع الكثيف | [dense.md](docs/dense.md) | [الاسترجاع الكثيف](docs/ar/dense.md) |
| الدمج | [fusion.md](docs/fusion.md) | [دمج الرُّتب](docs/ar/fusion.md) |
| الإجابات والرفض | [answers.md](docs/answers.md) | [الإجابات والرفض](docs/ar/answers.md) |
| الاقتباسات | [citations.md](docs/citations.md) | [الاقتباسات](docs/ar/citations.md) |
| خادم MCP | [mcp.md](docs/mcp.md) | [خادم MCP](docs/ar/mcp.md) |
| التشغيل | [operations.md](docs/operations.md) | [التشغيل](docs/ar/operations.md) |
| التقييم | [evaluation.md](docs/evaluation.md) | [التقييم](docs/ar/evaluation.md) |
| الأمان | [security.md](docs/security.md) | [الأمان](docs/ar/security.md) |
| صيغة الفهرس | [index-format.md](docs/index-format.md) | [صيغة الفهرس](docs/ar/index-format.md) |
| المصطلحات | [glossary.md](docs/glossary.md) | [المصطلحات](docs/ar/glossary.md) |

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/akasha/">Akasha</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## الترخيص

MIT. حقوق النشر (c) 2026 Mohamed Salahy. راجع [LICENSE](LICENSE).

</div>
