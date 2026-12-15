"""Traditional shipyard supplies, separate from packed boat emporium stock."""

from api.cache.inv_type import load_inv_capacity
from api.mechanics.shop_stock import ShopStock

INV_SHIPYARD_SHOP = 969
SHOP_NAME = "Seb's Shipyard Supplies"
# Supplemental: pinned TSPS server/data/definitions/shops.json, shop 1411.
# The InvType defines capacity, not these contents or rates.
SHOP_STOCK = (
    (4819, 1000),
    (4820, 1000),
    (1941, 2500),
    (31964, 500),
    (33074, 100),
)


def load_shipyard_shop(cache, obj_types):
    return ShopStock(INV_SHIPYARD_SHOP, load_inv_capacity(cache, INV_SHIPYARD_SHOP),
                     SHOP_STOCK, obj_types, sells_at=1300, buys_at=500)
