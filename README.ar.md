<div dir="rtl" align="right">

# Akasha

<img src="assets/negative-mark.svg" alt="شعار Negative" width="56" align="left">

[English](README.md) · **العربية**

**استرجاع حتمي (deterministic) مُسنَد بالاقتباسات فوق ملفات Markdown والنصوص المحلية، بمُرتِّب هجين يجمع BM25 مع تمثيل كثيف قائم على التجزئة (hashed-dense)، وإجابات استخراجية، وخادم MCP يعمل عبر stdio.**

[![CI](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml/badge.svg)](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## ما هو Akasha

Akasha نواة استرجاع (retrieval kernel) للإجابة عن الأسئلة انطلاقًا من مجموعة مستندات صغيرة وموثوقة. تفكّك المستندات إلى مقاطع (chunks) ذات إزاحات دقيقة على مستوى المحرف، ثم ترتّبها باستخدام Okapi BM25 ومُسترجِع كثيف حتمي مبني على التجزئة، وتدمج الترتيبين عبر دمج الرُّتب التبادلي (reciprocal rank fusion)، وتُعيد مقتطفًا حرفيًا من المصدر مع اقتباسات دقيقة.

Akasha ليست نظام محادثة ولا إطار عمل للوكلاء (agents). الإجابات تُستخرج ولا تُولَّد: إذا كانت تغطية الأدلة منخفضة، يرفض Akasha الإجابة مع سبب قابل للقراءة آليًا بدلًا من كتابة نص معقول. لا توجد استدعاءات نماذج، ولا مفاتيح API، ولا طلبات شبكة وقت الاستعلام، ووقت التشغيل لا يعتمد على أي حزمة خارج مكتبة Python القياسية.

الفروق البنيوية للمشروع ليست وعودًا مستقبلية بل خصائص قائمة:

- **قابل لإعادة الإنتاج:** مُعرّفات مقاطع ثابتة، حساب مرتّب للمصطلحات، كسر تعادل مستنِد إلى المحتوى، وفحص حتمية بايت ببايت داخل أداة التقييم.
- **يفشل مغلقًا (fail-closed):** الرفض نتيجة من الدرجة الأولى مع رمز سبب قابل للتدقيق.
- **اقتباسات قابلة للتدقيق:** كل اقتباس يُعاد قراءته من المستند المخزَّن ويُقارن محرفًا بمحرف قبل إعادة الإجابة.
- **بروتوكول مُختبَر:** واجهة MCP تُختبر داخل العملية وعبر جولة stdio حقيقية في عملية فرعية، دون SDK.

## القدرات الحالية

- **استيعاب المجموعة والتقطيع.** صيغ Markdown و`.markdown` والنص العادي؛ ترويسة أمامية (front matter) بسيطة؛ نوافذ محرفية تراعي الفقرات وحدود الكلمات مع تداخل قابل للضبط؛ مُعرّفات مقاطع ثابتة بالصيغة `<doc_id>:<ordinal>:<start>-<end>`؛ إزاحات نصف مفتوحة دقيقة. التنفيذ في `src/akasha/corpus.py`، والتغطية في `tests/test_corpus.py`.
- **BM25.** تنفيذ مباشر لـ Okapi مع `k1`/`b` قابلين للضبط، وIDF بإصدار Lucene الذي لا يقلّ عن الصفر، وتجذيع Porter، وحذف كلمات الإيقاف، وإزالة تكرار مصطلحات الاستعلام، وتجميع مرتّب للمصطلحات. التنفيذ في `src/akasha/bm25.py`، والتغطية في `tests/test_bm25.py`.
- **الاسترجاع الكثيف.** تجزئة مميزة بإشارة (signed feature hashing) عبر BLAKE2b إلى 2048 بُعدًا على أحاديات وبائيات الكلمات وثلاثيات إلى خماسيات المحارف؛ تشابه جيبي (cosine) على متجهات متفرقة مُطبَّعة بـ L2. لا يوجد نموذج مُدرَّب مسبقًا. التنفيذ في `src/akasha/dense.py`، والتغطية في `tests/test_dense.py`.
- **الدمج الهجين.** دمج الرُّتب التبادلي بثابت `k=60`، مع إزالة التكرار، وأوزان اختيارية، وكسر التعادل بمُعرّف المقطع. التنفيذ في `src/akasha/fusion.py`، والتغطية في `tests/test_fusion.py`.
- **مرشحات البيانات الوصفية.** مسار المصدر أو نمط glob، ومطابقة كل الوسوم، ونطاقات تاريخ شاملة؛ تُركَّب المرشحات بمنطق AND ويمكن استخدامها مع أي نمط استرجاع. التنفيذ في `src/akasha/store.py`، والتغطية في `tests/test_store.py`.
- **إجابات استخراجية.** جمل أو عناصر قوائم تُقيَّم بتغطية مصطلحات الاستعلام الموزونة بـ IDF؛ جملتان متجاورتان كحد أقصى من المقطع نفسه؛ درجة دعم في `[0, 1]`؛ عتبة افتراضية `0.5`. التنفيذ في `src/akasha/answer.py`، والتغطية في `tests/test_answer.py`.
- **سلامة الاقتباس.** يحمل الاقتباس مُعرّف المستند والمقطع والمصدر والعنوان ونطاق المحارف والنص الحرفي. تُرفض الإجابة إذا لم يطابق النصُّ الحرفي المستندَ المخزَّن والمقطعَ المُقتبَس معًا. التغطية في `tests/test_answer.py`.
- **خادم MCP.** stdio، وJSON-RPC 2.0 مفصول بأسطر جديدة، مع `initialize` و`tools/list` و`tools/call` و`ping`؛ الأدوات `akasha_search` و`akasha_read` و`akasha_answer`؛ رموز أخطاء JSON-RPC القياسية ونتائج أدوات تحمل `isError`. التنفيذ في `src/akasha/mcp.py`، والتغطية في `tests/test_mcp.py` بما يشمل جلسة في عملية فرعية.
- **أداة التقييم.** مجموعة ذهبية من 26 سؤالًا فوق المجموعة المضمَّنة (20 قابلة للإجابة، 6 غير قابلة)، ومقاييس recall@1/3/5/10 وMRR ودقة/استدعاء الاقتباسات ودقة الرفض وزمن الاستجابة p50/p95، مع مقارنات إبطال (ablation) لـ BM25 والكثيف والهجين. التنفيذ في `src/akasha/eval.py`، والتغطية في `tests/test_eval.py`.
- **واجهة سطر الأوامر والاستمرارية.** أوامر `index` و`search` و`ask` و`eval` و`mcp`؛ فهرس JSON مُصدَّر بإصدار يُكتب ذريًا. التنفيذ في `src/akasha/cli.py` و`src/akasha/store.py`، والتغطية في `tests/test_cli.py`.

## التثبيت والإعداد

المتطلبات: Python 3.12 أو أحدث، وأداة [uv](https://docs.astral.sh/uv/). لا توجد اعتماديات وقت تشغيل (`dependencies = []` في `pyproject.toml`)؛ الاعتماديات التطويرية هي `pytest` و`ruff` فقط.

```console
$ git clone https://github.com/Sifr-Dev/Akasha.git
$ cd Akasha
$ uv sync --frozen
$ uv lock --check
```

بعد `uv sync` يصبح الأمر `akasha` متاحًا عبر `uv run`:

```console
$ uv run akasha --version
akasha 0.1.0
```

لا يوجد ملف إعدادات مستقل. الإعداد يتم عبر وسائط سطر الأوامر، والترويسة الأمامية لكل مستند، ووسائط أدوات MCP.

## البدء السريع

ابنِ الفهرس ثم ابحث واسأل:

```console
$ uv run akasha index --corpus corpus
indexed 14 documents / 38 chunks / 16765 chars -> .akasha/index.json

$ uv run akasha search "reciprocal rank fusion" -k 3
$ uv run akasha ask "What is the reciprocal rank fusion constant k?"
ANSWER (support 1.000 ≥ 0.500)
The reciprocal rank fusion constant k is 60 by default.

CITATION docs/fusion.md [118:173]  doc=docs-fusion chunk=docs-fusion:0000:000001-000619
```

الرفض نتيجة طبيعية، وله رمز خروج مستقل عند طلبه صراحةً:

```console
$ uv run akasha ask "How do I configure Akasha to use OpenAI embeddings?"
REFUSED (below_support_threshold) support=0.213
best candidate covers 2/5 query terms with support 0.213 < 0.500

$ uv run akasha ask "How do I configure Akasha to use OpenAI embeddings?" --fail-on-refusal
$ echo $?
3
```

شغّل التقييم دون اتصال، واكتب النتائج في `eval/results.json`:

```console
$ uv run akasha eval
```

وأخيرًا، شغّل خادم MCP على stdin/stdout:

```console
$ uv run akasha mcp --index .akasha/index.json
```

## أمثلة الاستخدام

### البحث من سطر الأوامر

```console
$ uv run akasha search "chunk overlap" -k 2 --mode hybrid
$ uv run akasha search "citation verification" --mode bm25 --json
$ uv run akasha search "index format" --source 'docs/index-*.md'
$ uv run akasha search "security" --tag retrieval --tag reference
$ uv run akasha search "evaluation" --date-from 2025-01-06 --date-to 2025-01-06
```

`--tag` قابل للتكرار، ويجب أن يطابق المستند كل الوسوم المذكورة. `--source` يقبل مسارًا نسبيًا مطابقًا تمامًا أو نمط glob؛ وإذا لم يحتوِ النمط على `/` فيُطابَق أيضًا مع اسم الملف وحده. التواريخ شاملة بصيغة `YYYY-MM-DD`، وتستبعد المستندات غير المؤرخة.

### الإجابة والرفض

```console
$ uv run akasha ask "How are citations verified?" --top-k 5 --threshold 0.6
$ uv run akasha ask "What is BM25?" --json
```

مع `--json` تُطبع الحمولة كاملة بحقولها: `status` و`query` و`answer` و`citations` و`support` و`threshold` و`reason` و`detail` و`diagnostics`. الرفض ليس خطأً في التشغيل: رمز الخروج يبقى `0` إلا إذا مُرِّر `--fail-on-refusal`، وعندها يصبح `3`.

### دورة MCP كاملة

طلب `initialize` حقيقي:

```console
$ printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
    | uv run akasha mcp --index .akasha/index.json
{"id": 1, "jsonrpc": "2.0", "result": {"capabilities": {"tools": {"listChanged": false}}, "protocolVersion": "2025-01-06", "serverInfo": {"name": "akasha", "version": "0.1.0"}}}
```

طلب أداة بحث:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"akasha_search","arguments":{"query":"RRF constant","top_k":1}}}
```

شكل الاستجابة:

```json
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"{...}"}],"structuredContent":{"query":"RRF constant","mode":"hybrid","count":1,"results":[...]},"isError":false}}
```

طلب إجابة:

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"akasha_answer","arguments":{"query":"What is the reciprocal rank fusion constant k?","top_k":3}}}
```

طلب قراءة مقطع:

```json
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"akasha_read","arguments":{"chunk_id":"docs-fusion:0000:000001-000619"}}}
```

### التقييم

```console
$ uv run akasha eval --threshold 0.5 --top-k 5 --out eval/results.json
```

## البنية والتنفيذ

```text
src/akasha/
  corpus.py   الترويسة الأمامية، مُعرّفات المستندات، التقطيع، تحميل المجموعة
  text.py     مُرمِّز ASCII، كلمات الإيقاف، مُجذِّع Porter المضمَّن، مطابقة الجذور
  bm25.py     فهرس BM25، التسجيل، التسلسل
  dense.py    تجزئة المميزات بإشارة، فهرس جيبي، تسلسل
  fusion.py   دمج الرُّتب التبادلي
  store.py    بناء/تحميل/حفظ الفهرس، المرشحات، البحث، عمليات القراءة
  answer.py   نطاقات الجمل، تسجيل الدعم، الاقتباسات، الرفض المغلق
  mcp.py      خادم JSON-RPC 2.0 عبر stdio ومخططات الأدوات
  eval.py     تحميل المجموعة الذهبية، المقاييس، الإبطال، الزمن، الحتمية
  cli.py      تحليل الوسائط ومخرجات بشرية/JSON
  types.py    كائنات بيانات غير قابلة للتغيير
```

مسار الطلب: `load_corpus` ← `chunk_corpus` ← `BM25Index` + `DenseIndex` ← `reciprocal_rank_fusion` ← `answer_question` ← `Citation` مُتحقَّق منها.

**ملف الفهرس:** ملف JSON واحد (`akasha.index.v1`) يحتوي نصوص المستندات ونطاقات المقاطع وتكرارات مصطلحات BM25 وقيم IDF والمتجهات الكثيفة. يُكتب عبر ملف مؤقت ثم `os.replace`، بحيث لا تترك كتابة منهارة فهرسًا جزئيًا. يحتوي الفهرس نص المجموعة كاملًا، وينبغي حمايته كالمجموعة نفسها.

**قواعد الحتمية:**

- مُعرّفات المقاطع مشتقة من مسار المصدر والترتيب Ordinal وإزاحات المحارف؛
- يجمّع BM25 بترتيب مصطلحات مرتّب ويكسر التعادل بمُعرّف المقطع؛
- مميزات التمثيل الكثيف تُرتَّب قبل التجزئة وBLAKE2b ثابت؛
- RRF يكسر التعادل بمُعرّف المقطع؛
- اختيار الإجابة يكسر التعادل بموضع المصدر ثم مُعرّف المقطع؛
- لا تدخل عشوائية ولا وقت جدار الساعة ولا إعدادات لغة (locale) ولا بذرة تجزئة ولا مدخلات شبكة في أي ترتيب أو إجابة.

## الإعدادات ومرجع الواجهات

### أوامر سطر الأوامر

| الأمر | الخيارات | الافتراضي |
|---|---|---|
| `akasha index` | `--corpus`، `--index`، `--window`، `--overlap`، `--dimensions`، `--json` | `corpus`، `.akasha/index.json`، `640`، `120`، `2048` |
| `akasha search QUERY` | `--index`، `--mode {bm25,dense,hybrid}`، `-k/--top-k`، `--source`، `--tag` (متكرر)، `--date-from`، `--date-to`، `--json` | `hybrid`، `5` |
| `akasha ask QUERY` | خيارات `search` نفسها، إضافة إلى `--threshold` و`--fail-on-refusal` | `0.5` |
| `akasha eval` | `--index`، `--golden`، `--out`، `--threshold`، `-k/--top-k`، `--json` | `eval/golden.jsonl`، `eval/results.json`، `0.5`، `5` |
| `akasha mcp` | `--index` | `.akasha/index.json` |

قيود التقطيع: `window >= 80` محرفًا، `overlap >= 0` وأصغر من `window`، وأبعاد التمثيل الكثيف `>= 64`.

رموز الخروج:

| الرمز | المعنى |
|---|---|
| `0` | نجاح، بما في ذلك الرفض دون `--fail-on-refusal` |
| `1` | فشل فحص الحتمية أثناء `eval` (نتائج الهجين المتكررة غير متطابقة) |
| `2` | فهرس غير موجود أو مخطط غير مدعوم أو خطأ في الإعداد/المجموعة/المجموعة الذهبية |
| `3` | رفض مع `--fail-on-refusal` |

### ترويسة المستند الأمامية

الترويسة ليست YAML؛ إنها أزواج `key: value` بسيطة بين سطرين من `---`:

```markdown
---
title: Reciprocal Rank Fusion
tags: retrieval, fusion, rrf
date: 2025-01-06
---

# Reciprocal Rank Fusion
```

المفاتيح المدعومة: `title`، و`tags` مفصولة بفواصل، و`date` بصيغة ISO-8601 ويجب ألا تسبق 1970. أي مفتاح آخر يُهمَل. إذا غاب `title` يُستخدم أول عنوان Markdown في النص، ثم اسم الملف. مُعرّف المستند مشتق من مسار المصدر بعد تحويله إلى slug؛ تكرار المُعرّف يوقف التحميل بخطأ.

### مرجع أدوات MCP

| الأداة | الوسائط |
|---|---|
| `akasha_search` | `query` (مطلوب، غير فارغ)، `top_k` (1–50، افتراضي 5)، `mode` (`bm25`/`dense`/`hybrid`)، `filters` |
| `akasha_read` | واحد فقط من `chunk_id` أو `doc_id`؛ مع `doc_id`: `start` (افتراضي 0)، `end`، `max_chars` (1–50000، افتراضي 8000). قراءة المقطع تقبل `chunk_id` وحده |
| `akasha_answer` | `query` (مطلوب)، `top_k` (1–50، افتراضي 5)، `threshold` (0–1، افتراضي 0.5)، `mode`، `filters` |

`filters` كائن يقبل `source` و`tags` (مصفوفة) و`date_from` و`date_to`، ويرفض أي مفتاح إضافي. طرق JSON-RPC المدعومة: `initialize` و`ping` و`tools/list` و`tools/call`. الطلبات الإشعارية (بدون `id`) لا تُنتج استجابة. رموز الأخطاء: `-32700` خطأ تحليل، `-32600` طلب غير صالح، `-32601` طريقة غير موجودة، `-32602` وسائط غير صالحة. الرمز `-32603` (خطأ داخلي) معرّف في الشيفرة لكن الخادم لا يُصدره حاليًا. أخطاء الأدوات تُعاد كنتيجة أداة تحمل `isError: true` وليس كخطأ JSON-RPC.

### رموز أسباب الرفض

| الرمز | المعنى |
|---|---|
| `no_results` | الاستعلام بلا مصطلحات محتوى بعد حذف كلمات الإيقاف، أو الاسترجاع لم يُعد أي مقطع |
| `below_support_threshold` | أفضل مرشح أقل من العتبة المطلوبة |
| `insufficient_citations` | لا توجد نطاقات جمل صالحة للاقتباس |
| `citation_verification_failed` | النص عند الإزاحات المذكورة لا يطابق الاقتباس أو يقع خارج المقطع |

## التحقق والقياس

أُعيد تشغيل الأوامر التالية على هذه الآلة (AMD Ryzen 7 7435HS، 16 خيطًا، Linux 7.3.4، Python 3.12.16) في 2025-01-06:

```console
$ uv run pytest -q
219 passed in 4.07s

$ uv run ruff check src tests
All checks passed!

$ uv run ruff format --check src tests
24 files already formatted

$ uv run akasha index --corpus corpus
indexed 14 documents / 38 chunks / 16765 chars -> .akasha/index.json

$ uv run akasha eval
variant   R@1     R@3     R@5     R@10    MRR     cit-P   cit-R   refusal  p50ms   p95ms
--------  ------  ------  ------  ------  ------  ------  ------  -------  ------  ------
bm25      1.000   1.000   1.000   1.000   1.000   1.000   1.000   1.000      6.00    6.70
dense     0.900   1.000   1.000   1.000   0.950   1.000   1.000   1.000      6.18    6.72
hybrid    1.000   1.000   1.000   1.000   1.000   1.000   1.000   1.000      6.17    6.92

golden: 26 questions (20 answerable, 6 unanswerable); results -> eval/results.json
```

فحص حتمية الهجين يعيد تشغيل الأسئلة الـ26 ويقارن كائنات الإجابة المتسلسلة: النتيجة `26/26` متطابقة بايت ببايت. الاختبارات الـ219 تتضمن 38 حالة معيارية لمُجذِّع Porter، ومجموعة تطابق للتوثيق ثنائي اللغة (`tests/test_docs_ar.py`). اختبارات التكامل تبني المجموعة الحقيقية ذات المستندات الـ14، وتشغّل عملية MCP فرعية حقيقية، وتنفّذ أداة التقييم كاملة؛ لا توجد محاكاة (mocks) حول الاسترجاع أو تأطير البروتوكول.

### منهجية القياس

- **العتاد:** AMD Ryzen 7 7435HS، 16 معالجًا منطقيًا، 15 GiB ذاكرة، Linux 7.3.4-zen2، Python 3.12.16، عملية واحدة، دون GPU.
- **المجموعة:** 14 مستند Markdown، و38 مقطعًا، و16,765 محرفًا. نافذة التقطيع الافتراضية 640 محرفًا والتداخل 120.
- **الأسئلة:** 26 سؤالًا: 20 قابلة للإجابة مع 20 مقتطف دليل حرفي، و6 غير قابلة للإجابة لكنها قريبة من مجال المجموعة. المجموعة الذهبية في `eval/golden.jsonl`.
- **مقاييس الاسترجاع:** recall@k وMRR على مستوى المستند للأسئلة القابلة للإجابة العشرين، باستخدام أعلى 10 مقاطع من كل نسخة.
- **مقاييس الإجابة:** مسار الإجابة يستخدم أعلى 5 مقاطع؛ دقة الاقتباس هي نسبة الاقتباسات المتقاطعة مع مقتطف ذهبي، واستدعاء الاقتباس هو نسبة المقتطفات الذهبية التي يغطيها اقتباس.
- **دقة الرفض:** على الأسئلة الـ26 كلها. الرفض الصحيح يعني سؤالًا غير قابل للإجابة، والرفض الخاطئ يعني رفضَ سؤالٍ كان يجب الإجابة عنه، والرفض المتوقع يعني إجابة فارغة مع رمز سبب.
- **الزمن:** زمن جدار الساعة لكل سؤال للاسترجاع وتجميع الإجابة، بعد تمريرة تسخين واحدة غير محسوبة لكل نسخة، على 26 عينة موقوتة لكل نسخة. p50/p95 بالنسبة المئوية بالرتبة الأقرب. يسجّل `eval/results.json` بيئة التشغيل والإعداد في كل تشغيل.
- **الإبطال:** المسار نفسه مع `mode=bm25` و`mode=dense` و`mode=hybrid`، مع تثبيت التقطيع والعتبة والمجموعة.
- **الحتمية:** تُعاد نسخة الهجين لكل سؤال وتُقارن كائنات الإجابة المتسلسلة بالكامل.

### كيفية قراءة الأرقام

الدرجات مُشبَعة على هذه المجموعة: كلا المُسترجِعَين يجد المستند الصحيح ضمن أفضل خمسة، والأسئلة تستخدم مفردات موجودة في الجملة الذهبية. لذلك الجدول خط أساس للانحدار (regression baseline) وليس دليلًا على تفوّق في مجال مفتوح. الفروق ذات المعنى بنيوية: تحقّق دقيق من الاقتباس، ورموز أسباب للرفض، وإعادة تشغيل متطابقة بايت ببايت، ومجموعة اختبارات MCP على مستوى البروتوكول. الاسترجاع الكثيف وحده يفقد نتيجة واحدة في المركز الأول (`R@1 0.900`) ويستعيدها الهجين، وهو الأثر المتوقع للدمج على هذه المجموعة.

## القيود

- **الاسترجاع الكثيف المبني على التجزئة ليس دلاليًا.** يطابق المفردات والأجزاء الكلمات والثنائيات؛ لا يساوي بين "car" و"automobile". تصادمات التجزئة تضيف ضوضاء، والأبعاد الثابتة 2048 ستتشبع على مجموعات أكبر.
- **الإجابة استخراجية.** جملتان متجاورتان كحد أقصى من مقطع واحد. لا تُجمِّع عبر المستندات، ولا تُجري حسابًا، ولا تحلّ الضمائر. الأسئلة متعددة الخطوات تُرفض.
- **درجة الدعم استدلالية (heuristic).** هي تغطية مصطلحات الاستعلام موزونة بـ IDF، وليست احتمالًا ولا ثقة نموذج معايَرة. العتبة عامة ثابتة `0.5` وغير مضبوطة لكل مجموعة.
- **المجموعة الذهبية صغيرة ومكتوبة ذاتيًا.** كُتبت المجموعة والأسئلة معًا. درجات 1.000 المرصودة تُقرأ كخط أساس للانحدار، ولا تقول شيئًا عن QA في مجال مفتوح.
- **التقطيع قائم على المحارف.** تفضّل النوافذ حدود الفقرات والكلمات لكنها قد تقسّم كتل الشيفرة والجداول والجمل الطويلة جدًا.
- **التحليل موجّه للإنجليزية.** مُجذِّع Porter ونمط الترميز ASCII موجّهان للإنجليزية. النص غير الإنجليزي يُرمَّز جزئيًا ويُسترجع بشكل ضعيف.
- **الزمن هو زمن مجموعة صغيرة جدًا.** هذه الأرقام تصف فهرسًا في الذاكرة من 38 مقطعًا على حاسوب محمول واحد، لا خدمة شبكية ولا مجموعة من مليون مستند.
- **إعادة بناء كاملة فقط.** لا يوجد فهرسة تزايدية ولا حذف. أعد تشغيل `akasha index` بعد تغيير المجموعة.
- **نطاق البروتوكول صغير.** خادم MCP ينفّذ الأدوات الثلاث وطرق دورة الحياة اللازمة لعميل محلي. لا ينفّذ الموارد (resources) ولا القوالب (prompts) ولا أخذ العينات (sampling) ولا الاشتراكات (subscriptions) ولا نقل HTTP.
- **لا مصادقة.** الخادم مخصص لعملاء stdio محليين يملكون وصولًا للملفات أصلًا. لا يوجد نقل شبكي ولا نموذج تفويض ولا عزل متعدد المستأجرين.

## خارطة الطريق (غير منفَّذة)

لا شيء ممّا يلي موجود اليوم؛ إنه عمل مستقبلي وليس ميزة مُدَّعاة.

- تحديثات فهرس تزايدية وحذف مستندات مع إبطال مُعرّفات ثابتة.
- مُسترجِع عصبي أو متناثر مُتعلَّم خلف الواجهات الحتمية نفسها.
- مُرتِّب إعادة ترتيب من نوع cross-encoder بمسار تقييم منفصل واختياري.
- تجميع استخراجي متعدد المستندات مع اقتباس لكل جملة.
- ترميز وتجذيع متعدد اللغات.
- نقل MCP عبر HTTP/SSE مع مصادقة وتفويض.
- مجموعات تقييم أكبر ومكتوبة باستقلال، بما يشمل تقسيمات خصومية وإعادة صياغة.
- التحقق من حتمية وقت الاستعلام في CI مقابل بصمة ترتيب ذهبية مُثبَّتة.

## استكشاف الأخطاء وإصلاحها

**`index not found: ...; run 'akasha index --corpus corpus' first`** — لم يُبنَ الفهرس بعد، أو أن `--index` يشير إلى مسار آخر. ابنِه أولًا، أو مرّر المسار الصحيح لكل أمر.

**`unsupported index schema: ...`** — الفهرس من إصدار مخطط آخر. أعد بناءه بـ `akasha index`؛ لا توجد ترحيلات تلقائية.

**`corpus directory not found: ...`** — تحقق من قيمة `--corpus`. تُقرأ فقط الملفات ذات الامتدادات `.md` و`.markdown` و`.txt`، وتُتجاهل الملفات والمجلدات المخفية.

**`duplicate document id ...`** — مُعرّفات المستندات مشتقة من مسار المصدر بعد تحويله إلى slug، لذا يتصادم مساران مثل `docs/a.md` و`docs/A.md`. أعد تسمية أحدهما.

**`invalid date ...; expected YYYY-MM-DD`** — صحّح حقل `date` في الترويسة الأمامية؛ يجب أن يكون بصيغة ISO-8601 وألا يسبق 1970.

**`window must be >= 80 characters` أو `overlap must be smaller than window`** — اضبط `--window` و`--overlap` ضمن القيود، أو استخدم القيم الافتراضية.

**البحث يعيد صفر نتائج** — جرّب `--mode bm25` للتحقق من وجود تطابق مفردات، وأزل المرشحات للتحقق من أنها ليست السبب. تذكّر أن التمثيل الكثيف ليس دلاليًا، وأن التحليل موجّه للإنجليزية.

**الرفض رغم وجود إجابة في المستند** — افحص `--json` لرؤية `support` و`query_terms` و`matched_terms`. قد تكون العتبة مرتفعة أو صياغة السؤال بعيدة عن مفردات المصدر. خفّض `--threshold` بوعي، أو أعد صياغة السؤال بمفردات المصدر.

**مخرجات `--json` تحتوي `reason` غير متوقع** — راجع جدول رموز أسباب الرفض أعلاه. `citation_verification_failed` يعني أن الفهرس لا يطابق نصوص المصدر، وأفضل حل هو إعادة بناء الفهرس.

**`akasha: determinism check failed for repeated hybrid runs` (رمز خروج 1)** — تشغيل الهجين المتكرر لم يعطِ كائنات متطابقة. هذا خلل يجب التحقيق فيه، لا حالة تشغيلية عادية.

**MCP لا يستجيب** — تأكد أن الخادم يقرأ JSON مفصولًا بأسطر جديدة على stdin، وأن كل رسالة تحمل `"jsonrpc":"2.0"` و`method`، وأن الطلبات المراد الرد عليها تحمل `id`. الطلبات الإشعارية لا تُنتج استجابة. تحقق من `isError` في نتائج الأدوات قبل تفسير `content`.

**`method not found` أو `unknown tool`** — الطرق المدعومة هي `initialize` و`ping` و`tools/list` و`tools/call` فقط، والأدوات هي `akasha_search` و`akasha_read` و`akasha_answer` فقط.

## التوثيق الإنجليزي

التوثيق المرجعي الكامل بالإنجليزية، وهو أيضًا جزء من مجموعة العرض التي يُفهرسها المشروع:

- [README.md](README.md) — النظرة العامة والتحقق.
- [docs/overview.md](corpus/docs/overview.md) — ما يفعله Akasha وما لا يفعله.
- [docs/chunking.md](corpus/docs/chunking.md) — التقطيع والإزاحات.
- [docs/bm25.md](corpus/docs/bm25.md) — تسجيل BM25 وIDF.
- [docs/dense.md](corpus/docs/dense.md) — التمثيل الكثيف القائم على التجزئة.
- [docs/fusion.md](corpus/docs/fusion.md) — دمج الرُّتب التبادلي.
- [docs/answers.md](corpus/docs/answers.md) — تجميع الإجابات الاستخراجية.
- [docs/citations.md](corpus/docs/citations.md) — التحقق من الاقتباسات.
- [docs/mcp.md](corpus/docs/mcp.md) — بروتوكول MCP والأدوات.
- [docs/operations.md](corpus/docs/operations.md) — التشغيل والفهرس.
- [docs/evaluation.md](corpus/docs/evaluation.md) — المنهجية والمقاييس.
- [docs/security.md](corpus/docs/security.md) — نموذج الأمان والحدود.
- [docs/limitations.md](corpus/docs/limitations.md) — القيود المعروفة.
- [docs/index-format.md](corpus/docs/index-format.md) — مخطط ملف الفهرس.
- [docs/glossary.md](corpus/docs/glossary.md) — المصطلحات.

## التوثيق العربي

نسخة عربية مطابقة للصفحة الإنجليزية الواحدة بواحدة، تحت `docs/ar/`، ومعزولة عن مجلد `corpus/` كي لا تغيّر مُعرّفات المقاطع ولا الإزاحات ولا خط أساس التقييم. ويحافظ `tests/test_docs_ar.py` على تطابق الشجرتين.

- [overview.md](docs/ar/overview.md) — ما يفعله Akasha وما لا يفعله.
- [chunking.md](docs/ar/chunking.md) — التقطيع والإزاحات والمُعرّفات الثابتة.
- [bm25.md](docs/ar/bm25.md) — تسجيل BM25 وIDF وكسر التعادل.
- [dense.md](docs/ar/dense.md) — التمثيل الكثيف القائم على التجزئة.
- [fusion.md](docs/ar/fusion.md) — دمج الرُّتب التبادلي.
- [answers.md](docs/ar/answers.md) — تجميع الإجابات الاستخراجية والرفض.
- [citations.md](docs/ar/citations.md) — التحقق من الاقتباسات.
- [mcp.md](docs/ar/mcp.md) — بروتوكول MCP والأدوات.
- [operations.md](docs/ar/operations.md) — التشغيل وواجهة سطر الأوامر والفهرس.
- [evaluation.md](docs/ar/evaluation.md) — المنهجية والمقاييس والإبطالات.
- [security.md](docs/ar/security.md) — نموذج الثقة وحدود الأمان.
- [index-format.md](docs/ar/index-format.md) — مخطط ملف الفهرس وقابلية إعادة الإنتاج.
- [limitations.md](docs/ar/limitations.md) — القيود المعروفة.
- [glossary.md](docs/ar/glossary.md) — المصطلحات.

## الترخيص

MIT. راجع [LICENSE](LICENSE).

</div>
