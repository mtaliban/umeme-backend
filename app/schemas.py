"""Miundo ya maombi (Pydantic v2)."""

from pydantic import BaseModel, ConfigDict, Field

# `client_id` ni hiari: simu inaweza kutuma ombi lile lile mara mbili (offline
# sync) — server haitoi kuandika mara ya pili. Herufi 32 kwa mwisho.
ClientId = Field(default=None, max_length=32)


class PinIn(BaseModel):
    pin: str


class PinChangeIn(BaseModel):
    old_pin: str
    new_pin: str


class DeviceIn(BaseModel):
    fcm_token: str
    platform: str = "android"


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    has_types: bool = False
    qty: int = 0
    buying: int = 0
    selling: int = 0


class ProductPatch(BaseModel):
    name: str


class VariantIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    qty: int = 0
    buying: int = 0
    selling: int = 0


class VariantPatch(BaseModel):
    model_config = ConfigDict(extra="allow")

    # `/variants/{id}` ya zamani inaendelea kutumia add_qty; sehemu 1.1
    # inatumia `qty` (idadi mpya kamili) kwenye `/stock/variants/{id}`.
    add_qty: int | None = None
    qty: int | None = None
    buying: int | None = None
    selling: int | None = None
    name: str | None = None


# ── Daily (PUT bulk — backward compat) ───────────────────────────────────────

class DailyLineIn(BaseModel):
    variant_id: str
    qty: int
    selling: int


class DailyIn(BaseModel):
    lines: list[DailyLineIn] = []
    expenses: list[dict] = []


# ── Daily (per-line API) ──────────────────────────────────────────────────────

class DailyLineAdd(BaseModel):
    model_config = ConfigDict(extra="allow")

    variant_id: str | None = None   # None = nje ya stock
    name: str | None = None         # lazima kama variant_id ni None
    qty: int | None = None          # lazima
    selling: int | None = None      # lazima
    buying: int | None = None       # lazima kama variant_id ni None
    client_id: str | None = ClientId


class DailyLineEdit(BaseModel):
    qty: int | None = None
    selling: int | None = None
    buying: int | None = None       # kwa nje ya stock peke yake


class DailyExpenseAdd(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str | None = None
    amount: int | None = None
    client_id: str | None = ClientId


class DailyExpenseEdit(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str | None = None
    amount: int | None = None


# ── Receipts ──────────────────────────────────────────────────────────────────

class CustomerIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = ""
    phone: str = ""
    # Nyumbani kwa mteja. `location` ni jina la zamani — linapokewa pia.
    address: str = ""
    location: str = ""


class ReceiptItemIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    variant_id: str | None = None   # None = nje ya stock
    name: str | None = None         # lazima kama variant_id ni None
    qty: int = 1
    price: int = 0
    discount: int = 0
    buying: int | None = None        # lazima kama variant_id ni None


class ReceiptIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    date: str | None = None          # None = leo; server inakataa siku ijayo
    customer: CustomerIn = Field(default_factory=CustomerIn)
    items: list[ReceiptItemIn] = Field(default_factory=list)
    client_id: str | None = ClientId


class ReceiptItemEdit(BaseModel):
    """Kubadilisha bidhaa moja iliyoandikwa kwenye risiti.

    Fields zote ni hiari: kila field uliyoituma ndiyo inabadilika, iliyobaki
    inabaki kama ilivyo. `qty` ikiongezeka stock inatolewa; ikipungua stock
    inarudishwa.
    """

    model_config = ConfigDict(extra="allow")

    qty: int | None = None
    price: int | None = None
    discount: int | None = None
    buying: int | None = None
    name: str | None = None


class ReceiptItemAdd(BaseModel):
    """Kuongeza bidhaa MPYA kwenye risiti iliyoandikwa (namba haibadiliki).

    `variant_id` ikiwa `None`, bidhaa iko nje ya stock — `name` inahitajika na
    `buying` ni hiari (0 kama haijatumwa).
    """

    model_config = ConfigDict(extra="allow")

    variant_id: str | None = None
    name: str | None = None
    qty: int = 1
    price: int = 0
    discount: int = 0
    buying: int | None = None


class ReceiptPatch(BaseModel):
    """Kuhariri taarifa ya risiti (mteja) au kuihamisha tarehe nyingine."""

    model_config = ConfigDict(extra="allow")

    customer: CustomerIn | None = None
    date: str | None = None
