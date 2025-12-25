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