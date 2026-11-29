# Maelekezo kwa mtengenezaji wa app — mauzo, risiti na home (tarehe)

Hati hii inaeleza jinsi ya kuunganisha kwenye **app** API zilizoongezwa kwenye backend ya UMMU AYMAN OUTFITS.

> **Muhimu:** Backend (FastAPI) iko tayari na iko live. Hakuna kazi ya backend iliyobaki. Kazi iliyobaki ni ya app: vitufe, date picker, na kuita API hizi.

---

## 0. Msingi

- **Base URL:** `http://13.60.24.131` (hakuna `/api` mwanzoni)
- **Kuingia:** `POST /auth/pin` na `{"pin": "1234"}` → `{"token": "...", "shop": {...}}`
- **Kila ombi lingine:** header `Authorization: Bearer <token>`
- **Tarehe:** `YYYY-MM-DD` (mfano `2026-11-20`)
- **Pesa:** integers za TZS (hakuna desimali, hakuna `TSh` ndani ya JSON)
- **Makosa:** kila kosa ni `{"detail": "<Kiswahili>"}` — onyesha `detail` kwa mtumiaji moja kwa moja

Nyongeza za karibuni (zote ziko live):

| Njia | Kazi |
|---|---|
| `GET /home?date=YYYY-MM-DD` | Home kuonyesha mauzo ya tarehe yoyote |
| `PATCH /receipts/{id}/items/{item_id}` | Ku-update bidhaa iliyoandikwa kwenye risiti |
| `DELETE /receipts/{id}/items/{item_id}` | Kufuta bidhaa moja kwenye risiti (stock inarudi) |
| `PATCH /receipts/{id}` | Kubadilisha mteja na/au tarehe ya risiti |
| `DELETE /receipts/{id}` | Kufuta risiti yote (stock inarudi) |

---

## 1. Ukurasa wa Home: kuswitch tarehe

Lengo: home page iwe na kitufe cha tarehe, kama ukurasa wa mauzo.

### Hatua

1. **Chombo cha tarehe (calendar):** `GET /daily/calendar` (mwezi wa sasa) au `GET /daily/calendar?month=2026-10`.
   Jibu: `{"month","label","today","days":["2026-11-20", ...],"has_prev","has_next"}`.
   `days` ni siku zenye data tu — ndizo zinazofaa kuonyeshwa kama alama kwenye kalenda.
2. **Mtumiaji abonyeze siku:** badilisha `GET /home` kuwa `GET /home?date=2026-11-20`.
3. **Onyesha jibu:** `summary`, `top`, `expenses` kama kawaida. Tarehe inayoonyeshwa ni `day` (au `date`, ni sawa), na `today` ni leo — tumia kwa kitufe cha "Leo".
4. **Kitufe "Leo":** `GET /home?date=<today>` au `GET /home` bila `date`.
5. **Siku isiyo na mauzo:** API inarudisha sifuri na orodha tupu (si kosa). Onyesha ujumbe "Hakuna mauzo tarehe hii", sio screen tupu.

### Mfano wa jibu

```json
{
  "day": "2026-11-20",
  "date": "2026-11-20",
  "today": "2026-11-29",
  "summary": {
    "sales": 185000,
    "capital": 150000,
    "expenses": 5000,
    "product_profit": 35000,
    "net": 30000
  },
  "top": [
    {
      "name": "Alfurqan Kanzu",
      "qty": 3,
      "selling": 61666,
      "sales": 185000,
      "capital": 150000,
      "profit": 35000,
      "out_of_stock": false
    }
  ],
  "expenses": [{ "name": "Usafiri", "amount": 5000 }]
}
```

**Kumbuka:** `summary` ni `null` tu kama duka halina data yoyote **na** hukutuma `date`. Ukitumia `?date=`, `summary` ipo kila wakati (inaweza kuwa sifuri zote).

---

## 2. Kuona mauzo ya tarehe za nyuma

Hakuna kizuizi cha tarehe kwa mauzo ya nyuma.

- Mauzo ya siku moja: `GET /receipts?date=2026-11-20`
- Orodha ya siku zote (historia): `GET /receipts/history?before=2026-11-20&limit=50`
- Kutafuta risiti: `GET /receipts/history?q=said` (jina) au `?q=0001` (namba)
- Ripoti: `GET /reports/day/2026-11-20`, `GET /reports/week?date=2026-11-20`, `GET /reports/month?date=2026-11-20`

Kila jibu lina `id` (ObjectId ya risiti) — hiyo ndiyo unayotumia kwenye njia zote za chini.

---

## 3. Risiti moja: ku-update na kufuta bidhaa

### 3.0 Kupata `item_id`

`GET /receipts/{receipt_id}` inarudisha:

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
  "shop": { "name": "UMMU AYMAN OUTFITS", "phone": "0621 340 044", "email": "...", "signature_name": "Ummu Ayman" }
}
```

`items[].id` ni kitambulisho cha bidhaa hiyo kwenye risiti. Kwa risiti za zamani ambazo hazina `id` halisi, API inarudisha namba ya nafasi (`"0"`, `"1"`, ...) — zote zinakubalika kwenye `{item_id}`.

### 3.1 Ku-update bidhaa (qty, bei, punguzo, jina)

```
PATCH /receipts/{receipt_id}/items/{item_id}
{"qty": 3, "price": 60000, "discount": 5000}
```

- Tuma fields unazotaka tu: `qty`, `price`, `discount`, `buying`, `name`. Zisizotumwa zinabaki kama zilivyo.
- Jibu ni **risiti kamili mpya** (muundo ule ule wa `GET /receipts/{id}`) — tumia jibu hilo moja kwa moja kwenye UI, usifanye `GET` tena.
- Stock inabadilika yenyewe: `qty` ikiongezeka stock inatolewa, ikipungua stock inarudishwa.
- Jumla (`gross`, `discount`, `paid`) na faida zinahesabiwa upya na server.

### 3.2 Kufuta bidhaa moja

```
DELETE /receipts/{receipt_id}/items/{item_id}
```

- Jibu: risiti iliyobaki (muundo ule ule), yenye jumla mpya.
- Stock ya bidhaa hiyo inarudi kwenye stock.
- Ukibakiza bidhaa moja tu, API inakataa kwa **400 "Bidhaa ya mwisho — futa risiti yote"**. Onyesha dialog: "Unataka kufuta risiti yote?" → tumia `DELETE /receipts/{id}`.

### 3.3 Kubadilisha mteja au tarehe ya risiti

```
PATCH /receipts/{receipt_id}
{"customer": {"name": "Amina Hassan", "phone": "0755 111 222", "address": "Mwanza"}}
```

Au kuihamisha tarehe (mfano risiti iliyowekwa siku isiyo sahihi):

```
PATCH /receipts/{receipt_id}
{"date": "2026-11-18"}
```

- Unaweza kuchanganya zote kwenye ombi moja.
- Tarehe ya siku ijayo inakataliwa (400 "Huwezi kuandika siku ijayo").
- Jibu: risiti kamili mpya.

### 3.4 Kufuta risiti yote

```
DELETE /receipts/{receipt_id}
```

- Jibu: `{"ok": true}`
- Risiti inawekwa `cancelled` (haiondolewi kwenye database kwa ajili ya hesabu), inatoweka kwenye `/home`, `/receipts`, `/receipts/history`, `/daily/{date}` na ripoti zote, na stock ya bidhaa zake inarudi.
- Kuirudia → 400 "Risiti imekwisha kufutwa".

---

## 4. Makosa: nini cha kuonyesha

| Status | `detail` | App ifanye nini |
|---|---|---|
| 401 | "Ingia tena" | Mpeleke mtumiaji kwenye screen ya PIN |
| 400 | "Risiti imekwisha kufutwa" | Fanya refresh ya orodha; risiti haipo tena |
| 400 | "Bidhaa ya mwisho — futa risiti yote" | Dialog ya kufuta risiti yote |
| 400 | "Huwezi kuandika siku ijayo" | Zuia tarehe za baadaye kwenye date picker |
| 404 | "Risiti haipo" / "Bidhaa haipo kwenye risiti" | Refresh; bidhaa/risiti imefutwa mahali pengine |
| 422 | "Jaza idadi", "Jaza bei", "Punguzo ni kubwa kuliko bei", "Tarehe si sahihi" | Onyesha `detail` chini ya field husika |

Kanuni: **kila wakati onyesha `detail` kama ilivyo** — tayari ni Kiswahili kilichoeleweka.

---

## 5. Nini backend inafanya (usirudie kwenye app)

Ili kuepuka hesabu mbili zinazogongana:

- Jumla za risiti (`gross`, `discount`, `paid`, `total_qty`), faida, capital, stock, movements na ripoti — **zote zinahesabiwa server-side**.
- Baada ya ku-edit au kufuta bidhaa, app haipaswi kuhesabu upya: isome jibu la API.
- Hakuna kizuizi cha tarehe kwa ku-edit/kufuta: risiti ya mwezi uliopita au ya mwaka jana inaweza kubadilishwa.
- Risiti iliyofutwa haionekani kwenye orodha yoyote, lakini ipo kwenye database kwa hesabu (usiionyeshe kama ilifutwa kabisa kwenye ripoti za zamani).

---

## 6. Mfano wa code (kama app ni Flutter/Dart)

Kanuni ni zile zile kwa lugha yoyote: `PATCH`/`DELETE` + header ya token + body ya JSON.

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

Future<Map<String, dynamic>> homeForDate(String token, String date) =>
    call('GET', '/home?date=$date', token);

Future<Map<String, dynamic>> editItem(
  String token,
  String receiptId,
  String itemId,
  Map<String, dynamic> changes,
) =>
    call('PATCH', '/receipts/$receiptId/items/$itemId', token, changes);

Future<Map<String, dynamic>> deleteItem(
  String token,
  String receiptId,
  String itemId,
) =>
    call('DELETE', '/receipts/$receiptId/items/$itemId', token);

Future<Map<String, dynamic>> patchReceipt(
  String token,
  String receiptId,
  Map<String, dynamic> changes,
) =>
    call('PATCH', '/receipts/$receiptId', token, changes);

Future<Map<String, dynamic>> deleteReceipt(String token, String receiptId) =>
    call('DELETE', '/receipts/$receiptId', token);
```

### Mfano wa kuita kwa `curl` (kujaribu kabla ya kuandika UI)

```bash
TOKEN=$(curl -s -X POST http://13.60.24.131/auth/pin \
  -H 'Content-Type: application/json' -d '{"pin":"1234"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# Home ya tarehe ya nyuma
curl -s "http://13.60.24.131/home?date=2026-11-20" -H "Authorization: Bearer $TOKEN"

# Badilisha bidhaa kwenye risiti
curl -s -X PATCH "http://13.60.24.131/receipts/<RECEIPT_ID>/items/<ITEM_ID>" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"qty":3,"price":60000}'

# Futa bidhaa moja
curl -s -X DELETE "http://13.60.24.131/receipts/<RECEIPT_ID>/items/<ITEM_ID>" \
  -H "Authorization: Bearer $TOKEN"

# Futa risiti yote
curl -s -X DELETE "http://13.60.24.131/receipts/<RECEIPT_ID>" -H "Authorization: Bearer $TOKEN"
```

---

## 7. Checklist ya mtengenezaji wa app

- [ ] Home ina kitufe cha tarehe + "Leo", inaita `/home?date=`
- [ ] Home inasoma `day`/`date`/`today` na inaonyesha "Hakuna mauzo tarehe hii" kwa siku tupu
- [ ] Kila bidhaa kwenye risiti ina kitufe cha **Hariri** na **Futa**
- [ ] Hariri inatuma `PATCH /receipts/{id}/items/{item_id}` na kuonyesha risiti mpya iliyorudishwa
- [ ] Futa bidhaa inatuma `DELETE .../items/{item_id}`; risiti inabaki na jumla mpya
- [ ] Kuna menu ya **"Futa risiti yote"** → `DELETE /receipts/{id}`
- [ ] Mteja/tarehe ya risiti inaweza kubadilishwa (`PATCH /receipts/{id}`)
- [ ] 401 → screen ya PIN; 400/404/422 → onyesha `detail`
- [ ] Jaribio la mwisho: risiti ya **leo** na risiti ya **tarehe ya nyuma** (edit + futa bidhaa + futa risiti)
