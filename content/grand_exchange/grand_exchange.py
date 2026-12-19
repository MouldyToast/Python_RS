import logging
from functools import partial

from api.config import refs
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_BANK, MAX_STACK_SIZE, get_inv, inv_send, _get_inv
from api.player_output.output import _send, _flush_varps, _synth_sound
from api.player_output.ui_api import (if_open_main_side_pair,
                                      if_open_main_modal, if_set_events,
                                      run_client_script, mes, count_dialog)
from api.player_output.interfaces import IfEvent
from api.script.script_dsl import (on_op_npc, on_op_loc, on_player_login,
                                   on_inventory_button, on_modal_button, on_command)
from net.player_codecs import stockmarket_slot
from api.player_output.dialogs import object_dialog
from api.grand_exchange import ge_price_manager as prices
from api.grand_exchange import ge_repository as repository
from api.grand_exchange import offer_transactions as transactions
from api.grand_exchange.ge_offer import GE_SLOTS, OBJ_COINS, STATUS_EMPTY, TYPE_BUY, TYPE_SELL
from api.grand_exchange.offer_matching import match_offer

from content.grand_exchange.ge_defs import (
    GE_CLERKS, OP_EXCHANGE, OP_HISTORY,
    IFACE_GE_OFFERS, IFACE_GE_SIDE, IFACE_GE_COLLECT, IFACE_GE_HISTORY,
    VARBIT_NEWOFFER_QUANTITY, VARBIT_NEWOFFER_TYPE,
    VARP_NEWOFFER_PRICE, VARBIT_SELECTED_SLOT,
    VARP_TRADINGPOST_SEARCH, VARP_GE_LAST_SEARCHED,
    VARP_GE_LAST_OFFER_ITEM, VARP_GE_LAST_OFFER_QUANTITY,
    VARP_GE_LAST_OFFER_PRICE,
    SOUND_GE_OFFER_PLACED, SOUND_GE_COIN_POUCH,
    CMP_CONFIRM, CMP_HISTORY, CMP_BACK, CMP_SIDE_ITEMS, CMP_COLLECT_BANK, CMP_COLLECT_INV,
    LOC_GE_BOOTH,
)

logger = logging.getLogger("rsprox.content.ge")


OFFERS = (IFACE_GE_OFFERS, IFACE_GE_SIDE)
PAYOUT_EVENTS = IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op10


def _send_stockmarket_slot(session, slot, status=STATUS_EMPTY,
                           obj=0, price=0, count=0,
                           completed_count=0, completed_gold=0):
    packet = stockmarket_slot(slot, status, obj, price, count,
                              completed_count, completed_gold)
    _send(session, *packet,
          f"UPDATE_STOCKMARKET_SLOT(slot={slot}, status={status})")


def _send_offer(session, offer):
    _send_stockmarket_slot(
        session, offer.slot, offer.status,
        offer.obj_id, offer.price, offer.quantity,
        offer.completed_count, offer.completed_gold)


def _send_exchange_state(session):
    username = session.username.lower()
    for slot in range(GE_SLOTS):
        offer = repository.offer_book.get((username, slot))
        if offer:
            _send_offer(session, offer)
        else:
            _send_stockmarket_slot(session, slot)
    for slot in range(GE_SLOTS):
        inv_send(session, repository.get_collection_inv(session, slot), force_full=True)


def _selected_slot(session):
    return session.varps.get_varbit(VARBIT_SELECTED_SLOT) - 1


def _at_index(session):
    return _selected_slot(session) == -1


def _setting_up(session):
    slot = _selected_slot(session)
    return 0 <= slot < GE_SLOTS and (session.username.lower(), slot) not in repository.offer_book


def _reset_setup(session, slot=-1, offer_type=TYPE_BUY):
    pv = session.varps
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)
    pv.set_varp(VARP_NEWOFFER_PRICE, 0)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)
    pv.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)
    pv.set_varbit(VARBIT_NEWOFFER_TYPE, offer_type)


def _search(session, obj_types):
    def select(obj_id):
        item = obj_types.get(obj_id)
        if not item or not item.stockmarket or item.certtemplate != -1 or not item.tradeable:
            return
        pv = session.varps
        pv.set_varp(VARP_GE_LAST_SEARCHED, obj_id)
        pv.set_varp(VARP_NEWOFFER_PRICE, prices.get_guide_price(obj_id, obj_types))
        pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 1)
        pv.set_varp(VARP_TRADINGPOST_SEARCH, obj_id)
        _flush_varps(session)

    object_dialog(session, "What would you like to buy?", select, market_only=True)


def _on_index_slot_click(session, slot, obj_types, op, sub):
    offer = repository.offer_book.get((session.username.lower(), slot))
    if offer is not None:
        if sub != 2:
            return
        if op == 2:
            _on_abort(session, slot)
        else:
            session.varps.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)
        return
    if sub not in (3, 4) or op != 1:
        return
    _reset_setup(session, slot, TYPE_BUY if sub == 3 else TYPE_SELL)
    _flush_varps(session)
    if sub == 3:
        _search(session, obj_types)


def _on_side_panel_click(session, obj_types, sub, op):
    pv = session.varps
    slot = _selected_slot(session)
    if _setting_up(session):
        if pv.get_varbit(VARBIT_NEWOFFER_TYPE) == TYPE_BUY:
            return False
    else:
        slot = repository.find_free_slot(session)
        if slot is None:
            mes(session, "All GE slots are in use.")
            return

    backpack = _get_inv(session)
    sell_id = backpack[sub][0]
    item = obj_types.get(sell_id)
    if item and item.certtemplate != -1:
        sell_id = item.certlink
        item = obj_types.get(sell_id)
    if not item or not item.stockmarket or sell_id == OBJ_COINS:
        mes(session, "This item can't be traded on the Grand Exchange.")
        return
    if not item.tradeable:
        mes(session, "This item is untradeable.")
        return
    quantity = transactions.count_sellable(backpack, sell_id, obj_types)
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, min(MAX_STACK_SIZE, quantity))
    pv.set_varp(VARP_TRADINGPOST_SEARCH, sell_id)
    pv.set_varp(VARP_NEWOFFER_PRICE, prices.get_guide_price(sell_id, obj_types))
    pv.set_varbit(VARBIT_NEWOFFER_TYPE, TYPE_SELL)
    pv.set_varbit(VARBIT_SELECTED_SLOT, slot + 1)
    _flush_varps(session)


def _on_collect_all(session, server, op, sub=0):
    to_bank = op == 2
    username = session.username.lower()
    any_collected = False

    if to_bank:
        target = get_inv(session, INV_BANK)
    else:
        target = _get_inv(session)

    for slot in range(GE_SLOTS):
        key = (username, slot)
        offer = repository.offer_book.get(key)
        if offer is None:
            continue

        collection = repository.get_collection_inv(session, slot)
        for i in range(collection.size):
            entry = collection[i]
            if entry is None:
                continue
            _, count = entry
            if count <= 0:
                continue

            added = transactions.collect_payout(collection, i, target, server, entry)
            if added > 0:
                any_collected = True

        inv_send(session, collection, force_full=True)

        if transactions.collection_empty(collection) and transactions.offer_finished(offer):
            _clear_finished_offer(session, username, slot, offer)

    if any_collected:
        if not to_bank:
            inv_send(session, target)
        repository.save_collection_state(session)
        repository.save_ge_data()


def _viewed_collection(session):
    slot = _selected_slot(session)
    if (session.username.lower(), slot) in repository.offer_book:
        return repository.get_collection_inv(session, slot)


def _collect_payout_slot(session, server, op, sub, slot=None):
    if slot is None:
        slot = _selected_slot(session)
    username = session.username.lower()
    key = (username, slot)
    offer = repository.offer_book.get(key)
    if offer is None:
        return

    collection = repository.get_collection_inv(session, slot)
    entry = collection[sub]
    if entry is None:
        return
    _, count = entry
    if count <= 0:
        return

    to_bank = op == 3
    if to_bank:
        target = get_inv(session, INV_BANK)
        full_msg = "Not enough space in your bank."
    else:
        target = _get_inv(session)
        full_msg = "Not enough space in your inventory."

    as_note = op == (1 if count > 1 else 2)

    added = transactions.collect_payout(
        collection, sub, target, server, entry, as_note=as_note,
    )
    if added <= 0:
        mes(session, full_msg)
        return
    if added < count:
        mes(session, full_msg)

    inv_send(session, collection, force_full=True)
    if not to_bank:
        inv_send(session, target)

    if transactions.collection_empty(collection) and transactions.offer_finished(offer):
        _clear_finished_offer(session, username, slot, offer)

    repository.save_collection_state(session)
    repository.save_ge_data()


def _clear_finished_offer(session, username, slot, offer):
    key = (username, slot)
    del repository.offer_book[key]
    _send_stockmarket_slot(session, slot)

    session.varps.set_varbit(VARBIT_SELECTED_SLOT, 0)
    _flush_varps(session)

    repository.record_offer_history(username, offer)

    logger.info(f"[{session.username}] GE slot {slot} cleared after collection")


def _match_offer(session, new_offer):
    any_filled = match_offer(
        new_offer, repository.offer_book,
        deposit_to_collection=repository.deposit_to_collection, notify_owner=_notify_owner,
    )
    if any_filled:
        collection = repository.get_collection_inv(session, new_offer.slot)
        inv_send(session, collection, force_full=True)
        _send_offer(session, new_offer)
        repository.save_collection_state(session)


def _notify_owner(offer):
    for s in repository.get_all_sessions().values():
        if getattr(s, 'username', '').lower() == offer.owner:
            _send_offer(s, offer)
            inv = repository.get_collection_inv(s, offer.slot)
            inv_send(s, inv, force_full=True)
            _synth_sound(s, SOUND_GE_COIN_POUCH, delay=0)
            logger.info(f"ge: notified {offer.owner} — slot {offer.slot} "
                        f"status {offer.status}")
            return
    logger.info(f"ge: {offer.owner} offline — skipped live notification")


def _on_confirm(session, server):
    pv = session.varps
    slot = _selected_slot(session)
    if not 0 <= slot < GE_SLOTS:
        mes(session, "Invalid slot.")
        return

    offer_type = pv.get_varbit(VARBIT_NEWOFFER_TYPE)
    quantity = pv.get_varbit(VARBIT_NEWOFFER_QUANTITY)
    price = pv.get_varp(VARP_NEWOFFER_PRICE)
    obj_id = pv.get_varp(VARP_TRADINGPOST_SEARCH)

    offer, backpack, error = transactions.create_offer(
        session, server, slot, offer_type, obj_id, quantity, price,
    )
    if error is not None:
        mes(session, error)
        return

    _match_offer(session, offer)

    pv.set_varp(VARP_GE_LAST_OFFER_ITEM, obj_id)
    pv.set_varp(VARP_GE_LAST_OFFER_QUANTITY, quantity)
    pv.set_varp(VARP_GE_LAST_OFFER_PRICE, price)

    pv.set_varp(VARP_NEWOFFER_PRICE, 0)
    pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, 0)
    pv.set_varbit(VARBIT_SELECTED_SLOT, 0)
    pv.set_varp(VARP_TRADINGPOST_SEARCH, -1)
    _flush_varps(session)

    _send_offer(session, offer)

    _synth_sound(session, SOUND_GE_OFFER_PLACED, delay=5)
    _synth_sound(session, SOUND_GE_COIN_POUCH, delay=0)

    inv_send(session, backpack)

    repository.save_ge_data()

    type_str = "Buy" if offer_type == TYPE_BUY else "Sell"
    logger.info(f"[{session.username}] GE {type_str}: slot={slot} "
                f"obj={obj_id} qty={quantity} price={price}")


def _on_setup_button(session, obj_types, sub, op):
    pv = session.varps
    is_sell = pv.get_varbit(VARBIT_NEWOFFER_TYPE) == TYPE_SELL
    if sub == 0:
        if not is_sell:
            _search(session, obj_types)
        return
    obj_id = pv.get_varp(VARP_TRADINGPOST_SEARCH)
    if obj_id <= 0:
        return

    def set_quantity(value):
        quantity = max(1, min(value, MAX_STACK_SIZE))
        if is_sell:
            available = min(MAX_STACK_SIZE, transactions.count_sellable(_get_inv(session), obj_id, obj_types))
            if sub == 6:
                quantity = available
            elif quantity > available:
                quantity = available
                if sub != 7:
                    mes(session, "You haven't got enough of that item.")
        pv.set_varbit(VARBIT_NEWOFFER_QUANTITY, quantity)
        _flush_varps(session)

    def set_price(value):
        pv.set_varp(VARP_NEWOFFER_PRICE, max(1, min(value, MAX_STACK_SIZE)))
        _flush_varps(session)

    if sub == 7:
        prompt = "How many do you wish to sell?" if is_sell else "How many do you wish to buy?"
        count_dialog(session, prompt, set_quantity)
    elif sub == 12:
        count_dialog(session, "Set a price for each item:", set_price)
    elif 1 <= sub <= 6:
        quantity = pv.get_varbit(VARBIT_NEWOFFER_QUANTITY)
        delta = (-1, 1, 1, 10, 100, 1000)[sub - 1]
        set_quantity(delta if quantity == 1 and delta > 1 else quantity + delta)
    elif sub == 11:
        set_price(prices.get_guide_price(obj_id, obj_types))
    elif sub in (8, 9, 10, 13):
        price = pv.get_varp(VARP_NEWOFFER_PRICE)
        change = 1 if sub in (8, 9) else max(1, price // 20)
        set_price(price - change if sub in (8, 10) else price + change)


def _on_abort(session, slot):
    offer, collection = transactions.cancel_offer(session, slot)
    if offer is None:
        mes(session, "No active offer in that slot.")
        return

    _send_offer(session, offer)
    inv_send(session, collection, force_full=True)

    repository.save_collection_state(session)
    repository.save_ge_data()

    type_str = "Buy" if offer.offer_type == TYPE_BUY else "Sell"
    logger.info(f"[{session.username}] GE ABORT {type_str}: slot={offer.slot} "
                f"obj={offer.obj_id} filled={offer.completed_count}/{offer.quantity}")


def _on_player_login(session=None, send=None, **_):
    username = session.username.lower()

    repository.restore_collection_state(session, username)

    if send is not None:
        for slot in range(GE_SLOTS):
            key = (username, slot)
            offer = repository.offer_book.get(key)
            if offer:
                packet = stockmarket_slot(
                    offer.slot, offer.status, offer.obj_id, offer.price,
                    offer.quantity, offer.completed_count, offer.completed_gold)
                send(*packet,
                     f"UPDATE_STOCKMARKET_SLOT(slot={slot})")


def _on_exchange(session, op=1, **_):
    _reset_setup(session)
    for varp_id in range(3204, 3220, 2):
        session.varps.set_varp(varp_id, -1)
    _flush_varps(session)
    if_open_main_side_pair(session, *OFFERS, transparency=-2, on_close=_reset_setup)
    _send_exchange_state(session)
    backpack = _get_inv(session)
    inv_send(session, backpack)
    for child in range(7, 7 + GE_SLOTS):
        if_set_events(session, (IFACE_GE_OFFERS, child), 2, 2, IfEvent.Op1 | IfEvent.Op2)
        if_set_events(session, (IFACE_GE_OFFERS, child), 3, 4, IfEvent.Op1)
    if_set_events(session, (IFACE_GE_OFFERS, 6), 0, 0, IfEvent.Op1 | IfEvent.Op2)
    if_set_events(session, (IFACE_GE_OFFERS, 23), 0, 0, IfEvent.Op1)
    if_set_events(session, (IFACE_GE_OFFERS, 24), 2, 3, PAYOUT_EVENTS)
    if_set_events(session, (IFACE_GE_OFFERS, 26), 0, 13, IfEvent.Op1)
    if_set_events(session, CMP_SIDE_ITEMS, 0, backpack.size - 1, IfEvent.Op1 | IfEvent.Op10)


def _on_history(session, op=1, **_):
    if_open_main_modal(session, IFACE_GE_HISTORY)

    username = session.username.lower()
    history = repository.history_data.get(username, [])

    run_client_script(session, refs.client_scripts.ge_history_init)

    for i, entry in enumerate(reversed(history)):
        run_client_script(session, refs.client_scripts.ge_history_addline,
                          i,
                          entry["obj_id"],
                          entry.get("type", 0),
                          entry.get("quantity", 0),
                          entry.get("price", 0))

    run_client_script(session, refs.client_scripts.ge_history_finish)

    if history:
        if_set_events(session, (IFACE_GE_HISTORY, 3), 0, len(history) * 6, IfEvent.Op1 | IfEvent.Op10)


def _on_collect_box(session, **_):
    _flush_varps(session)
    if_open_main_modal(session, IFACE_GE_COLLECT)
    _send_exchange_state(session)
    for slot in range(GE_SLOTS):
        if_set_events(session, (IFACE_GE_COLLECT, 5 + slot), 3, 4, PAYOUT_EVENTS)


class GrandExchangePlugin(PluginScript):
    def startup(self, bus, server):
        repository.load_ge_data()

        prices.load_prices()

        from content.grand_exchange.ge_initial_stock import seed_initial_stock
        obj_types = server.obj_types
        seed_initial_stock(repository.offer_book, obj_types)
        repository.save_ge_data()

        repository.sessions_ref = server._players
        for npc_id in GE_CLERKS:
            on_op_npc(bus, OP_EXCHANGE, npc_id, _on_exchange)
            on_op_npc(bus, OP_HISTORY, npc_id, _on_history)
        on_op_loc(bus, 1, LOC_GE_BOOTH, _on_exchange)
        on_op_loc(bus, 3, LOC_GE_BOOTH, _on_collect_box)

        button = partial(on_modal_button, bus, itemless=True)
        collect = partial(_collect_payout_slot, server=server)
        collect_all = partial(_on_collect_all, server=server)
        box = (IFACE_GE_COLLECT,)
        for slot in range(GE_SLOTS):
            button((IFACE_GE_OFFERS, 7 + slot), OFFERS,
                   partial(_on_index_slot_click, slot=slot, obj_types=obj_types),
                   dynamic=True, ops=(1, 2), guard=_at_index)
            on_inventory_button(bus, (IFACE_GE_COLLECT, 5 + slot), box,
                                partial(repository.get_collection_inv, slot=slot),
                                partial(collect, slot=slot), slot_offset=3, ops=(1, 2, 3))

        button(CMP_HISTORY, OFFERS, _on_history)
        button((IFACE_GE_HISTORY, 2), (IFACE_GE_HISTORY,), _on_exchange)
        button(CMP_BACK, OFFERS, lambda session, op: _reset_setup(session))
        button((IFACE_GE_OFFERS, 26), OFFERS, partial(_on_setup_button, obj_types=obj_types),
               dynamic=True, guard=_setting_up)
        button(CMP_CONFIRM, OFFERS, lambda session, op: _on_confirm(session, server), guard=_setting_up)
        on_inventory_button(bus, CMP_SIDE_ITEMS, OFFERS, _get_inv,
                            partial(_on_side_panel_click, obj_types=obj_types), ops=(1,))

        button((IFACE_GE_OFFERS, 23), OFFERS,
               lambda session, op, sub: _on_abort(session, _selected_slot(session)),
               dynamic=True, guard=_viewed_collection)
        on_inventory_button(bus, (IFACE_GE_OFFERS, 24), OFFERS, _viewed_collection,
                            collect, slot_offset=2, ops=(1, 2, 3))
        button((IFACE_GE_OFFERS, 6), OFFERS, collect_all, dynamic=True, ops=(1, 2), guard=_at_index)
        button(CMP_COLLECT_INV, box, lambda session, op: collect_all(session, op=1))
        button(CMP_COLLECT_BANK, box, lambda session, op: collect_all(session, op=2))

        on_player_login(bus, _on_player_login)

        def _cmd_abort(session, args=None, **_kw):
            if not args:
                mes(session, "Usage: ::ge_abort <slot 0-7>")
                return
            try:
                slot = int(args.strip())
            except ValueError:
                mes(session, "Usage: ::ge_abort <slot 0-7>")
                return
            if slot < 0 or slot >= GE_SLOTS:
                mes(session, "Slot must be 0-7.")
                return
            _on_abort(session, slot)

        on_command(bus, "ge_abort", _cmd_abort)
