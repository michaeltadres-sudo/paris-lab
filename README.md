# PARIS Lab

مساحة مستقلة لـ:
1. **ERPNext Playground**: ERPNext أصلي 16.60.0 بدون أي كود من PARIS، وببيانات تجريبية فقط. الإعداد: `.devcontainer/playground`.
2. **PARIS Test Builds** (قالب غير مفعّل): يشغّل نسخة تجميعية واحدة من PARIS ERP، بشرط أن تكون حالتها VERIFIED أو APPROVED-TEST في الـLedger. الإعداد: `.devcontainer/test-build`، والملف `test-build/BUILD` قيمته `none`.

كل بيئة تعمل في Codespace منفصل، بجهاز وقاعدة بيانات مستقلين. لا توجد بيانات حقيقية ولا مفاتيح، ولا أي اتصال بالإنتاج أو Supabase أو paris-stores.
صفحة المتابعة (Development Monitor) منشورة على Claude، وليست جزءًا من هذا المستودع.
