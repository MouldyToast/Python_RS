import unittest
from types import SimpleNamespace

from api.social.social import SocialPersistence, _find_session_by_name, get_social, is_visible_to
from api.social.identity import SocialNames, clean_name


def player(name):
    return SimpleNamespace(username=name, fully_ready=True, logged_in=True)


class IdentityTests(unittest.TestCase):
    def test_injected_names(self):
        for name, expected in [(' À-B_ß ', 'a_b_b'), ('A#[]', 'a#[]'), ('îìíï', 'iii'),
                               ('Bob\xa0Jones', 'bob_jones'), ('!', None), ('a'*12, 'a'*12),
                               ('a'*13, None), ('a'*20, None), ('a'*11+'😀', None)]:
            self.assertEqual(clean_name(name), expected)

    def test_ambiguous_even_if_one_owner_offline(self):
        first, second = player('A-B'), player('A_B')
        self.assertIsNone(_find_session_by_name({1:first, 2:second}, 'a b'))
        names = SocialNames()
        names.register(first.username)
        get_social(first).names = names
        self.assertIs(_find_session_by_name({1:first}, 'A B'), first)
        names.register(second.username)
        self.assertIsNone(_find_session_by_name({1:first}, 'A-B'))
        self.assertFalse(is_visible_to(first, player('Viewer')))
        self.assertIsNone(_find_session_by_name({1:player('a'*20)}, 'a'*20))

    def test_legacy_contacts_survive_without_emitting_invalid_rows(self):
        actor = player('Owner')
        data = dict(friends=['Bób', 'Bob', '!', 'x'*13, None, {}, 'A\0B'], ignores=['Jo-N'])
        segment = SocialPersistence()
        segment.load(actor, data)
        state = get_social(actor)
        self.assertEqual(list(state.friends), ['Bób'])
        self.assertEqual(segment.save(actor), data)
        state.private_filter = 1
        self.assertTrue(is_visible_to(actor, player('bob')))
        self.assertFalse(is_visible_to(actor, player('jo n')))
        state.friends.remove('BOB')
        self.assertEqual(segment.save(actor)['friends'], data['friends'][2:])
        self.assertFalse(is_visible_to(actor, player('bob')))

    def test_saved_account_collisions_survive_restart(self):
        from tempfile import TemporaryDirectory
        from api.account.character.character_repository import CharacterRepository
        with TemporaryDirectory() as root:
            repository = CharacterRepository(root)
            for name in ('A-B', 'A B', 'Bób'):
                repository.save(name, {'username': name})
            names = SocialNames()
            for name in repository.saved_usernames():
                names.register(name)
            self.assertTrue(names.ambiguous('a_b'))
            self.assertFalse(names.ambiguous('bob'))
            self.assertEqual(repository.load('A_B'), {'username': 'A B'})
            self.assertEqual(repository.load('A-B'), {'username': 'A-B'})
