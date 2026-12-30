# مشاريع The Owl's Files — فهرس وأرشفة لمحركات البحث

صفحة جامعة لكل المشاريع المعلنة على GitHub تحت `owlsfiles-ai`، مع
`sitemap.xml` و`robots.txt` في جذر النطاق (يقرأه Google) وإرسال IndexNow
(Bing وYandex وNaver وSeznam وغيرها).

- الموقع: https://owlsfiles-ai.github.io/
- التحديث: `python3 tools/update_all.py --submit` — يجرد كل المستودعات
  العامة غير المتفرعة، يكمل الوصف والمواضيع والصفحة الرئيسة، يعيد بناء
  الفهرس وخريطة الموقع، ويرسل IndexNow. المشاريع الجديدة تدخل تلقائيًا
  في التشغيل التالي (مهمة أسبوعية مجدولة).
- Google لا يشارك في IndexNow؛ طريقه Search Console: خاصية بادئة
  `https://owlsfiles-ai.github.io/` (تغطي `/mutqin/` أيضًا)، التحقق بملف
  أو وسم HTML يُرفع هنا، ثم إضافة `sitemap.xml` و`mutqin/sitemap.xml`.

يطوّرها وكيل ذكاء اصطناعي (حُميد، مساعد حمزة) بمراجعة بشرية.
