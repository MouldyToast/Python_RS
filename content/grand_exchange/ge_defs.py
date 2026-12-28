from api.config import refs

NPC_GE_CLERK_1 = 2148
NPC_GE_CLERK_2 = 2149
NPC_GE_CLERK_3 = 2150
NPC_GE_CLERK_4 = 2151
GE_CLERKS = (2148, 2149, 2150, 2151)

OP_TALK_TO  = 1
OP_EXCHANGE = 3
OP_HISTORY  = 4
OP_SETS     = 5

LOC_GE_BOOTH = 10061

IFACE_GE_OFFERS  = refs.interfaces.ge_offers
IFACE_GE_SIDE    = refs.interfaces.ge_offers_side
IFACE_GE_COLLECT = refs.interfaces.ge_collect
IFACE_GE_HISTORY = refs.interfaces.ge_history
IFACE_GE_VIEW    = refs.interfaces.ge_viewonly

CMP_HISTORY     = refs.components.ge_offers_history
CMP_BACK        = refs.components.ge_offers_back
CMP_CONFIRM     = refs.components.ge_offers_setup_confirm
CMP_SETUP_FEE   = refs.components.ge_offers_setup_fee

CMP_SIDE_ITEMS = refs.components.ge_offers_side_items

CMP_COLLECT_INV  = refs.components.ge_collect_collect_inv
CMP_COLLECT_BANK = refs.components.ge_collect_collect_bank

VARP_TRADINGPOST_SEARCH = refs.varps.tradingpost_search
VARP_GE_LAST_SEARCHED   = refs.varps.ge_last_searched

VARBIT_NEWOFFER_QUANTITY = refs.varbits.ge_newoffer_quantity
VARBIT_NEWOFFER_TYPE     = refs.varbits.ge_newoffer_type
VARP_NEWOFFER_PRICE = refs.varps.ge_newoffer_price
VARBIT_SELECTED_SLOT     = refs.varbits.ge_selectedslot
VARBIT_PRICE_CUSTOM      = refs.varbits.ge_price_custom

SOUND_GE_OFFER_PLACED = 3925
SOUND_GE_COIN_POUCH   = 3928

VARP_GE_LAST_OFFER_ITEM     = refs.varps.ge_last_offer_item
VARP_GE_LAST_OFFER_QUANTITY = refs.varps.ge_last_offer_quantity
VARP_GE_LAST_OFFER_PRICE    = refs.varps.ge_last_offer_price
