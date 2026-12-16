"""Default ground item pickup."""
from api.invtx.inv_transaction_extensions import inv_add
from api.invtx.player_inv_changed_event import InvChangeInterceptor
from api.player.hook.ground_item_hooks import PlayerObjTakeValidator
from api.player_output.output import _msg, _synth_sound
from api.repo.obj.obj_repository import ObjRepository
from api.script_advanced.obj_script_event_extensions import on_default_op_obj3
from engine.game.inv import _get_inv, inv_send
from engine.game.obj_type_decoder import ObjTypeData
from engine.plugin.scripts.plugin_script import PluginScript

SYNTH_PICK2 = 2582
HUMAN_PICKUPTABLE = 832
MSG_TAKEN = "Too late - it's gone!"
MSG_INVSPACE = "You don't have enough inventory space to hold that item."


class ObjTakePlugin(PluginScript):
    def __init__(self, repo: ObjRepository, take_validator: PlayerObjTakeValidator,
                 obj_types: dict[int, ObjTypeData], interceptor: InvChangeInterceptor):
        self.interceptor = interceptor
        self.repo = repo
        self.take_validator = take_validator
        self.obj_types = obj_types

    def startup(self, context):
        on_default_op_obj3(context, self.trigger_take)

    def trigger_take(self, session, info, interaction, tick, **_):
        obj = info.get("ground_obj")
        if not self.repo.visible(session, obj):
            _msg(session, MSG_TAKEN)
            return
        obj_type = self.obj_types.get(obj.obj_id)
        if obj_type is None:
            return
        if interaction.action_state is not None:
            if tick < interaction.action_state:
                interaction.keep_alive()
                return
            session.player_info_state.set_sequence(HUMAN_PICKUPTABLE)
        else:
            denial = self.take_validator.validate(session, obj, obj_type)
            if denial is not None:
                _msg(session, denial)
                return
            if not self.transaction(session, obj, obj_type).success:
                _msg(session, MSG_INVSPACE)
                return
            session.player_info_state.set_sequence(-1)
            if (session.cur_x, session.cur_z) != (obj.x, obj.z):
                interaction.action_state = tick + 1
                interaction.keep_alive()
                return
        _synth_sound(session, SYNTH_PICK2)
        self.take_close(session, obj, obj_type)

    def take_close(self, player, obj, obj_type):
        # Space can change during the delay. No callbacks or I/O between
        # preparing the final transaction, removing the exact object and commit.
        take = self.transaction(player, obj, obj_type)
        if not take.success:
            _msg(player, MSG_INVSPACE)
            return
        if not self.repo.delete(obj):
            _msg(player, MSG_TAKEN)
            return
        take.commit_all()
        self.repo.send_removal(player, obj)
        inv_send(player, _get_inv(player))

    def transaction(self, player, obj, obj_type):
        return inv_add(player, _get_inv(player), obj_type, obj.count, interceptor=self.interceptor,
                       meta=obj.meta, auto_commit=False)
