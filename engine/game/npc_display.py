def show_hitmark(npc, hitmark, amount):
    npc.hitsplats.append((hitmark, min(amount, 0x7FFF), 0))


def show_headbar(npc, headbar, fill):
    if not 0 <= fill <= 255:
        raise ValueError("Headbar fill must fit an unsigned byte")
    npc.headbar = (headbar, fill)


def clear_combat_display(npc):
    npc.hitsplats = []
    npc.headbar = None
