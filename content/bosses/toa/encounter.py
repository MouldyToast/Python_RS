from content.bosses.toa.toa_scaling import EncounterStage


class Encounter:
    def __init__(self, manager, instance, state):
        self.manager = manager
        self.instance = instance
        self.region = instance.region
        self.raid = instance.toa_raid
        self.room = self.raid.room_states[self.raid.current_room]
        self.state = state

    def current(self):
        room = self.room
        return (self.manager.session_for_id(self.instance.id) is self.instance
                and self.instance.region is self.region
                and self.instance.toa_raid is self.raid
                and self.raid.current_room == room.room_key
                and self.raid.room_states.get(room.room_key) is room
                and self.raid.game_state.get(room.room_key) is self.state)

    def active(self):
        return self.current() and self.room.stage == EncounterStage.STARTED

    def bind(self, action, *args, cleanup=False):
        attempt = self.raid.team_deaths

        def run():
            if self.raid.team_deaths != attempt or not self.current():
                return
            if cleanup or self.room.stage == EncounterStage.STARTED:
                action(*args)

        return run

    def schedule(self, ticks, action, *args, cleanup=False):
        self.manager.schedule(ticks, self.bind(action, *args, cleanup=cleanup),
                              session=self.instance, region=self.region)
