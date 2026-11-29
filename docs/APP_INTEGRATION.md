# Maelekezo kwa mtengenezaji wa app — kuona tarehe ya nyuma, ku-update na kufuta mauzo

Hati hii inaeleza kila kazi kwa mpangilio: **mtumiaji afanye nini kwenye simu**, **API gani ipigwe**, **mfano wa ombi**, na **jibu**.

> **Muhimu:** Backend (FastAPI) iko tayari na iko live. Hakuna kazi ya backend iliyobaki. Kazi iliyobaki ni ya app: vitufe, date picker na kuita API.

---

## 0. Msingi (kila ombi linahitaji hii)

- **Base URL:** `http://13.60.24.131` (hakuna `/api` mwanzoni)
- **Kuingia:** `POST /auth/pin` na `{"pin": "1234"}` → `{"token": "...", "shop": {...}}`
- **Kila ombi lingine:** header `Authorization: Bearer <token>`
- **Tarehe:** `YYYY-MM-DD` (mfano `2026-11-20`)
- **Pesa:** integers za TZS (hakuna desimali, hakuna `TSh` ndani ya JSON)
- **Makosa:** `{"detail": "<Kiswahili>"}` — onyesha `detail` kwa mtumiaji kama ilivyo

```bash
TOKEN=$(curl -s -X POST http://13.60.24.131/auth/pin \
  -H 'Content-Type: application/json' -d '{"pin":"1234"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
```

---

# KAZI 1: Kuona mauzo ya tarehe fulani ya nyuma

### Mtumiaji afanye nini kwenye simu
1. Kwenye **Home**: abonyeze kitufe cha tarehe kilicho juu → date picker/fungua kalenda → achague tarehe (mfano `20 Nov 2026`).
2. Kwenye **Mauzo**: vivyo hivyo — kitufe cha tarehe kinabadilisha orodha ya siku hiyo.

### API
| Njia | Kazi |
|---|---|
| `GET /daily/calendar` au `GET /daily/calendar?month=2026-10` | Siku zenye data (kuonyesha alama kwenye kalenda) |
| `GET /home?date=2026-11-20` | Home ya tarehe hiyo (mauzo, faida, matumizi, bidhaa zinazouzwa) |
| `GET /receipts?date=2026-11-20` | Risiti (mauzo) zote za tarehe hiyo |
| `GET /receipts/history?before=2026-11-20` | Historia kwa siku (kurasa) |
| `GET /reports/day/2026-11-20` | Ripoti ya siku hiyo |

`/home` bila `date` = siku ya mwisho yenye data (tabia ya zamani haijabadilika).

### Mfano: Home ya tarehe ya nyuma

```http
GET /home?date=2026-11-20
Authorization: Bearer <TOKEN>
```

```json
{
  "day": "2026-11-20",
  "date": "2026-11-20",
  "today": "2026-11-29",
  "summary": { "sales": 185000, "capital": 150000, "expenses": 5000, "product_profit": 35000, "net": 30000 },
  "top": [
    { "name": "Alfurqan Kanzu", "qty": 3, "selling": 61666, "sales": 185000, "capital": 150000, "profit": 35000, "out_of_stock": false }
  ],
  "expenses": [{ "name": "Usafiri", "amount": 5000 }]
}
```

`day`/`date` = tarehe inayoonyeshwa; `today` = leo (tumia kwa kitufe "Leo"). Siku isiyo na mauzo inarudisha sifuri na `top`/`expenses` tupu — onyesha "Hakuna mauzo tarehe hii", sio screen tupu.

### Mfano: Mauzo (risiti) za tarehe hiyo

```http
GET /receipts?date=2026-11-20
Authorization: Bearer <TOKEN>
```

```json
{
  "date": "2026-11-20",
  "receipts": [
    {
      "id": "6b0c2a2890f1aeef457280df",
      "number": "0001",
      "date": "2026-11-20",
      "customer": "Said Hamad",
      "time": "14:32",
      "total_qty": 2,
      "gross": 130000,
      "discount": 10000,
      "paid": 120000,
      "location": "Mwanza",
      "shop": { "name": "UMMU AYMAN OUTFITS", "phone": "0621 340 044", "email": "", "signature_name": "Ummu Ayman" }
    }
  ],
  "count": 1,
  "total": 120000,
  "next_number": "0002"
}
```

`id` ya risiti ndiyo unayotumia kwa ku-update au kufuta (Kazi 2 na 3).

### Mfano: Historia kwa siku

```http
GET /receipts/history?before=2026-11-20&limit=50
```

```json
{
  "days": [
    {
      "date": "2026-11-20",
      "label": "ALHAMISI 20 NOV",
      "total": 120000,
      "receipts": [
        { "id": "6b0c2a2890f1aeef457280df", "number": "0001", "date": "2026-11-20", "customer": "Said Hamad", "time": "14:32", "total_qty": 2, "gross": 130000, "discount": 10000, "paid": 120000 }
      ]
    }
  ],
  "next_before": null
}
```

`label` inaweza kuwa "LEO · ...", "JANA · ..." au jina la siku. `next_before` ikiwa na tarehe, tumia kama `before` kupata ukurasa unaofuata. Kutafuta: `?q=said` (jina) au `?q=0001` (namba).

---

# KAZI 2: Ku-update mauzo

Kuna vitu vitatu vinavyoweza kubadilishwa: **bidhaa ndani ya risiti**, **mteja**, na **tarehe ya risiti**. Vyote vinarudisha **risiti kamili mpya** — tumia jibu hilo moja kwa moja kwenye UI, usifanye `GET` tena.

Kabla ya ku-update, app inahitaji `GET /receipts/{receipt_id}` kupata `items[].id`:

```json
{
  "id": "6b0c2a2890f1aeef457280df",
  "number": "0001",
  "date": "2026-11-20",
  "time": "14:32",
  "customer": { "name": "Said Hamad", "phone": "0712 445 900", "address": "Mwanza", "location": "Mwanza" },
  "items": [
    { "id": "6b0c2a2890f1aeef457280d1", "name": "Alfurqan Kanzu", "category": "Kanzu", "qty": 2, "price": 65000, "discount": 5000, "amount": 120000 }
  ],
  "total_qty": 2,
  "gross": 130000,
  "discount": 10000,
  "paid": 120000,
  "shop": { "name": "UMMU AYMAN OUTFITS", "phone": "0621 340 044", "email": "", "signature_name": "Ummu Ayman" }
}
```

`items[].id` ni kitambulisho cha bidhaa hiyo kwenye risiti. Kwa risiti za zamani, API inarudisha namba ya nafasi (`"0"`, `"1"`, ...) — zote zinakubalika.

## 2.1 Ku-update bidhaa (idadi, bei, punguzo, jina)

**Mtumiaji:** fungua risiti → bonyeza bidhaa → "Hariri" → badilisha idadi/bei/punguzo → "Hifadhi".

```http
PATCH /receipts/6b0c2a2890f1aeef457280df/items/6b0c2a2890f1aeef457280d1
Authorization: Bearer <TOKEN>
Content-Type: application/json

{"qty": 3, "price": 60000, "discount": 5000}
```

- Tuma fields unazotaka tu: `qty`, `price`, `discount`, `buying`, `name`. Zisizotumwa zinabaki kama zilivyo.
- **Jibu (200):** risiti kamili mpya yenye jumla mpya:

```json
{
  "id": "6b0c2a2890f1aeef457280df",
  "number": "0001",
  "date": "2026-11-20",
  "items": [
    { "id": "6b0c2a2890f1aeef457280d1", "name": "Alfurqan Kanzu", "category": "Kanzu", "qty": 3, "price": 60000, "discount": 5000, "amount": 165000 }
  ],
  "total_qty": 3,
  "gross": 180000,
  "discount": 15000,
  "paid": 165000
}
```

- Stock inabadilika yenyewe: idadi ikiongezeka stock inatolewa (kadri inavyopatikana), ikipungua stock inarudishwa.

## 2.2 Kubadilisha mteja

**Mtumiaji:** fungua risiti → "Hariri taarifa" → badilisha jina/simu/anwani → "Hifadhi".

```http
PATCH /receipts/6b0c2a2890f1aeef457280df
Authorization: Bearer <TOKEN>
Content-Type: application/json

{"customer": {"name": "Amina Hassan", "phone": "0755 111 222", "address": "Mwanza"}}
```

Jibu: risiti kamili mpya (200).

## 2.3 Kuihamisha risiti kwenda tarehe nyingine

**Mtumiaji:** fungua risiti → "Hariri tarehe" → achague tarehe ya nyuma → "Hifadhi".

```http
PATCH /receipts/6b0c2a2890f1aeef457280df
Authorization: Bearer <TOKEN>
Content-Type: application/json

{"date": "2026-11-18"}
```

- Unaweza kuchanganya mteja na tarehe kwenye ombi moja.
- Tarehe ya siku ijayo → **400 "Huwezi kuandika siku ijayo"** (zuia kwenye date picker).
- Jibu: risiti kamili mpya (200).

---

# KAZI 3: Kufuta mauzo

Kuna vitu viwili: **kufuta bidhaa moja** ndani ya risiti, na **kufuta mauzo/risiti yote**.

## 3.1 Kufuta bidhaa moja kwenye risiti

**Mtumiaji:** fungua risiti → swipe/bonyeza bidhaa → "Futa bidhaa" → thibitisha.

```http
DELETE /receipts/6b0c2a2890f1aeef457280df/items/6b0c2a2890f1aeef457280d1
Authorization: Bearer <TOKEN>
```

- **Jibu (200):** risiti iliyobaki, yenye jumla mpya:

```json
{
  "id": "6b0c2a2890f1aeef457280df",
  "number": "0001",
  "date": "2026-11-20",
  "items": [
    { "id": "6b0c2a2890f1aeef457280d2", "name": "Abaya", "category": "Abaya", "qty": 1, "price": 85000, "discount": 0, "amount": 85000 }
  ],
  "total_qty": 1,
  "gross": 85000,
  "discount": 0,
  "paid": 85000
}
```

- Stock ya bidhaa iliyofutwa inarudi kwenye stock.
- Ukibakiza bidhaa **moja tu**, API inakataa: **400 "Bidhaa ya mwisho — futa risiti yote"**. Onyesha dialog "Unataka kufuta mauzo yote?" → tumia 3.2.

## 3.2 Kufuta mauzo (risiti) yote

**Mtumiaji:** fungua risiti → menyu (⋮) → "Futa mauzo" → thibitisha.

```http
DELETE /receipts/6b0c2a2890f1aeef457280df
Authorization: Bearer <TOKEN>
```

**Jibu (200):**

```json
{"ok": true}
```

Kinachotokea:
- Risiti inawekwa `cancelled` (haiondolewi kwenye database kwa hesabu) na **inatoweka** kwenye `/receipts`, `/receipts/history`, `/home`, `/daily/{date}` na ripoti zote.
- Stock ya bidhaa zote za risiti hiyo inarudi.
- Kuirudia → **400 "Risiti imekwisha kufutwa"**.
- Njia ya zamani `POST /receipts/{id}/cancel` inafanya kitu kile kile.

---

# 4. Makosa: nini cha kuonyesha

| Status | `detail` | App ifanye nini |
|---|---|---|
| 401 | "Ingia tena" | Mpeleke mtumiaji kwenye screen ya PIN |
| 400 | "Risiti imekwisha kufutwa" | Refresh ya orodha; risiti haipo tena |
| 400 | "Bidhaa ya mwisho — futa risiti yote" | Dialog ya kufuta mauzo yote |
| 400 | "Huwezi kuandika siku ijayo" | Zuia tarehe za baadaye kwenye date picker |
| 404 | "Risiti haipo" / "Bidhaa haipo kwenye risiti" / "Haipo" | Refresh; kitu kimeshafutwa |
| 422 | "Jaza idadi", "Jaza bei", "Punguzo ni kubwa kuliko bei", "Tarehe si sahihi" | Onyesha `detail` chini ya field husika |

Kanuni: **onyesha `detail` kama ilivyo** — tayari ni Kiswahili kilichoeleweka.

---

# 5. Nini server inafanya (usirudie kwenye app)

- Jumla (`gross`, `discount`, `paid`, `total_qty`), faida, capital, stock, movements na ripoti — **zote zinahesabiwa server-side**.
- Baada ya ku-update au kufuta, app isome jibu la API; isihesabu upya mwenyewe.
- Hakuna kizuizi cha tarehe kwa ku-update/kufuta: risiti ya mwezi uliopita au ya mwaka jana inaweza kubadilishwa.

---

# 6. Mfano wa code (Flutter/Dart)

```dart
import 'dart:convert';
import 'package:http/http.dart' as http;

const base = 'http://13.60.24.131';

class ApiError implements Exception {
  final int status;
  final String detail;
  ApiError(this.status, this.detail);
}

Future<Map<String, dynamic>> call(
  String method,
  String path,
  String token, [
  Map<String, dynamic>? body,
]) async {
  final req = http.Request(method, Uri.parse('$base$path'));
  req.headers['Authorization'] = 'Bearer $token';
  if (body != null) {
    req.headers['Content-Type'] = 'application/json';
    req.body = jsonEncode(body);
  }
  final res = await http.Response.fromStream(await req.send());
  final data = jsonDecode(res.body) as Map<String, dynamic>;
  if (res.statusCode != 200) {
    throw ApiError(res.statusCode, (data['detail'] ?? 'Hitilafu').toString());
  }
  return data;
}

// KAZI 1: mauzo ya tarehe yoyote
Future<Map<String, dynamic>> homeForDate(String token, String date) =>
    call('GET', '/home?date=$date', token);

Future<Map<String, dynamic>> receiptsForDate(String token, String date) =>
    call('GET', '/receipts?date=$date', token);

// KAZI 2: ku-update
Future<Map<String, dynamic>> editItem(String token, String receiptId,
        String itemId, Map<String, dynamic> changes) =>
    call('PATCH', '/receipts/$receiptId/items/$itemId', token, changes);

Future<Map<String, dynamic>> patchReceipt(
        String token, String receiptId, Map<String, dynamic> changes) =>
    call('PATCH', '/receipts/$receiptId', token, changes);

// KAZI 3: kufuta
Future<Map<String, dynamic>> deleteItem(
        String token, String receiptId, String itemId) =>
    call('DELETE', '/receipts/$receiptId/items/$itemId', token);

Future<Map<String, dynamic>> deleteReceipt(String token, String receiptId) =>
    call('DELETE', '/receipts/$receiptId', token);
```

### curl za majaribio

```bash
# KAZI 1
curl -s "http://13.60.24.131/home?date=2026-11-20" -H "Authorization: Bearer $TOKEN"
curl -s "http://13.60.24.131/receipts?date=2026-11-20" -H "Authorization: Bearer $TOKEN"

# KAZI 2
curl -s -X PATCH "http://13.60.24.131/receipts/<RECEIPT_ID>/items/<ITEM_ID>" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"qty":3,"price":60000}'
curl -s -X PATCH "http://13.60.24.131/receipts/<RECEIPT_ID>" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"date":"2026-11-18"}'

# KAZI 3
curl -s -X DELETE "http://13.60.24.131/receipts/<RECEIPT_ID>/items/<ITEM_ID>" \
  -H "Authorization: Bearer $TOKEN"
curl -s -X DELETE "http://13.60.24.131/receipts/<RECEIPT_ID>" \
  -H "Authorization: Bearer $TOKEN"
```

---

# 7. Checklist ya mtengenezaji wa app

- [ ] Home ina kitufe cha tarehe + "Leo"; inaita `/home?date=`
- [ ] Ukurasa wa mauzo unaita `/receipts?date=`
- [ ] Home inasoma `day`/`date`/`today`; siku tupu inaonyesha "Hakuna mauzo tarehe hii"
- [ ] Kila bidhaa kwenye risiti ina **Hariri** na **Futa**
- [ ] Hariri inatuma `PATCH .../items/{item_id}` na kuonyesha risiti iliyorudishwa
- [ ] Kuna "Hariri taarifa" (mteja) na "Hariri tarehe" → `PATCH /receipts/{id}`
- [ ] Kuna "Futa mauzo" → `DELETE /receipts/{id}`, na orodha ina-refresh
- [ ] 401 → screen ya PIN; 400/404/422 → onyesha `detail`
- [ ] Jaribio: risiti ya leo **na** ya tarehe ya nyuma — edit bidhaa, futa bidhaa, futa mauzo yote
