# منصة معك - دليل التشغيل

## طريقة تشغيل المشروع

### 1) فتح الطرفية داخل مجلد المشروع

```powershell
cd web_desgin
```

### 2) إنشاء بيئة افتراضية جديدة

```powershell
python -m venv .venv
```

### 3) تفعيل البيئة الافتراضية

```powershell
.venv\Scripts\Activate.ps1
```

إذا ظهر منع في PowerShell أثناء التفعيل، نفذ:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

### 4) تثبيت المتطلبات

```powershell
pip install -r requirements.txt
```

### 5) تشغيل التطبيق

```powershell
python app.py
```

### 6) فتح التطبيق في المتصفح

`http://127.0.0.1:5000`

---

## بيانات دخول الأدمن

- اسم المستخدم: `admin`
- كلمة المرور: `admin`

---

## أوامر macOS / Linux

```bash
cd web_desgin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
