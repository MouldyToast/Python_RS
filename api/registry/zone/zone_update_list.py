from net.zone_codecs import ZoneProt


class ZoneUpdateList:
    def __init__(self):
        self.prot_list: list[ZoneProt] = []

    def __len__(self):
        return len(self.prot_list)

    def __iter__(self):
        return iter(self.prot_list)

    def __iadd__(self, prot: ZoneProt):
        self.prot_list.append(prot)
        return self
