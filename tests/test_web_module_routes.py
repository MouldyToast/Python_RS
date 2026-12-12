import unittest

from net.browser_server import ASSETS, WEB_ROOT


class BrowserModuleRoutes(unittest.TestCase):
    def test_browser_modules_have_javascript_routes(self):
        for module in WEB_ROOT.rglob("*.js"):
            path = module.relative_to(WEB_ROOT).as_posix()
            with self.subTest(path=path):
                self.assertEqual(ASSETS.get("/" + path), (path, "text/javascript; charset=utf-8"))
