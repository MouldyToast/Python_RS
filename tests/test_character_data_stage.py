from collections.abc import Set
from dataclasses import dataclass
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from api.account.character.character_account_login_segment import CharacterAccountLoginSegment
from api.account.character.character_data import parse_save_dict
from api.account.character.character_data_stage import CharacterDataStage
from api.account.character.character_data_transformer import CharacterDataTransformer
from api.account.character.character_metadata_list import CharacterMetadataList
from engine.module.injector import Injector
from tests.test_central_account import account_record


@dataclass(frozen=True)
class SampleData(CharacterDataStage.Segment):
    value: int


@dataclass(frozen=True)
class SampleSave(CharacterDataStage.Save):
    values: tuple[int, ...]

    def save(self, connection, character_id):
        connection.write(character_id, self.values)


class SampleApplier(CharacterDataStage.Applier[SampleData]):
    def apply(self, player, data):
        player.values.append(data.value)


class SamplePipeline(CharacterDataStage.Pipeline):
    def __init__(self, applier: SampleApplier):
        self.applier = applier

    def append(self, connection, metadata):
        metadata.add(self.applier, SampleData(connection.read(metadata.character_id)))

    def capture(self, player):
        return SampleSave(tuple(player.values))


class CharacterDataStageTests(TestCase):
    def pipeline(self):
        graph = Injector()
        graph.bind(SampleApplier, SampleApplier)
        graph.new_set_binding(CharacterDataStage.Pipeline)
        graph.add_set_binding(CharacterDataStage.Pipeline, SamplePipeline)
        pipeline, = graph.get(Set[CharacterDataStage.Pipeline])
        self.assertIs(pipeline.applier, graph.get(SampleApplier))
        return pipeline

    def test_account_first_then_pipeline_in_order_with_detached_save(self):
        account = account_record()
        connection = Mock()
        connection.read.return_value = 12
        player = SimpleNamespace(values=[])
        login = CharacterAccountLoginSegment(account)
        first = Mock()
        first.apply.side_effect = lambda target, data: target.values.append(data.wrapped.account_id)
        transforms = []
        metadata = CharacterMetadataList(account, transforms)
        metadata.add(first, login)
        pipeline = self.pipeline()
        pipeline.append(connection, metadata)
        connection.read.assert_called_once_with(985)
        self.assertEqual(transforms[0], CharacterDataTransformer(first, login))
        self.assertEqual(metadata[-1].data, SampleData(12))
        self.assertEqual(len(metadata), 2)
        self.assertEqual(player.values, [])
        for transform in metadata:
            transform.apply(player)
        self.assertEqual(player.values, [73, 12])
        captured = pipeline.capture(player)
        player.values.clear()
        captured.save(connection, metadata.character_id)
        connection.write.assert_called_once_with(985, (73, 12))
        self.assertIsNot(pipeline.applier, self.pipeline().applier)
        self.assertFalse(CharacterMetadataList(account, []))

    def test_failure_stops_remaining_login_transforms(self):
        metadata = CharacterMetadataList(account_record(), [])
        failing, later = Mock(), Mock()
        failing.apply.side_effect = ValueError("bad segment")
        metadata.add(failing, SampleData(1))
        metadata.add(later, SampleData(2))
        with self.assertRaisesRegex(ValueError, "bad segment"):
            for transform in metadata:
                transform.apply(object())
        later.apply.assert_not_called()

    def test_legacy_json_uses_the_same_segment_marker(self):
        segments = parse_save_dict({"cur_x": 3222, "stats": [], "varps": {64480: 14}})
        self.assertEqual([type(s).__name__ for s in segments],
                         ["CharacterCoreData", "CharacterStatData", "CharacterVarpData"])
        self.assertTrue(all(isinstance(s, CharacterDataStage.Segment) for s in segments))
        self.assertEqual(segments[-1].varps, {64480: 14})
