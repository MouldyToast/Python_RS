from engine.game.npc_activity import mark_update


def show_sequence(npc, sequence, delay=None):
    mark_update(npc)
    npc.anim_id = sequence
    if delay is not None:
        npc.anim_delay = delay


def face_entity(npc, index):
    mark_update(npc)
    npc.face_index = index


def say(npc, text):
    mark_update(npc)
    npc.say_text = text


def show_hitmark(npc, hitmark, amount):
    mark_update(npc)
    npc.hitsplats.append((hitmark, min(amount, 0x7FFF), 0))


def show_headbar(npc, headbar, fill):
    if not 0 <= fill <= 255:
        raise ValueError("Headbar fill must fit an unsigned byte")
    mark_update(npc)
    npc.headbar = (headbar, fill)


def clear_combat_display(npc):
    npc.hitsplats = []
    npc.headbar = None
